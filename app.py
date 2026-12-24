from pathlib import Path

import joblib
import pandas as pd
import torch
import torch.nn as nn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal
import math
import numpy as np
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles


BASE_DIR = Path(__file__).resolve().parent


class LoanApprovalANN(nn.Module):
    def __init__(self, in_features: int):
        super().__init__()
        self.model = nn.Sequential(
            nn.Linear(in_features, 128), nn.ReLU(),
            nn.Linear(128, 64), nn.ReLU(),
            nn.Linear(64, 64), nn.ReLU(),
            nn.Linear(64, 32), nn.ReLU(),
            nn.Linear(32, 16), nn.ReLU(),
            nn.Linear(16, 8), nn.ReLU(),
            nn.Linear(8, 4), nn.ReLU(),
            nn.Linear(4, 2),
        )

    def forward(self, x):
        return self.model(x)


class PriceANN(nn.Module):
    def __init__(self, in_features: int):
        super().__init__()
        self.model = nn.Sequential(
            nn.Linear(in_features, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(128, 64),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward(self, x):
        return self.model(x)


loan_scaler = joblib.load(BASE_DIR / "loan_x_scaler.pkl")
loan_encoders = joblib.load(BASE_DIR / "loan_encoders.pkl")
loan_feature_columns = joblib.load(BASE_DIR / "loan_feature_columns.pkl")
loan_metadata = joblib.load(BASE_DIR / "loan_model_metadata.pkl")
price_scaler = joblib.load(BASE_DIR / "price_x_scaler.pkl")
price_encoders = joblib.load(BASE_DIR / "price_encoders.pkl")
price_feature_columns = joblib.load(BASE_DIR / "price_feature_columns.pkl")
price_metadata = joblib.load(BASE_DIR / "price_model_metadata.pkl")

loan_model = LoanApprovalANN(len(loan_feature_columns))
loan_model.load_state_dict(
    torch.load(BASE_DIR / "loan_ann_model.pt", map_location="cpu", weights_only=True)
)
loan_model.eval()
price_model = PriceANN(len(price_feature_columns))
price_model.load_state_dict(
    torch.load(BASE_DIR / "price_ann_model.pt", map_location="cpu", weights_only=True)
)
price_model.eval()


# Fail fast if saved preprocessing does not describe the loaded network.
for prefix in ("loan", "price"):
    columns = globals()[prefix + "_feature_columns"]
    scaler = globals()[prefix + "_scaler"]
    metadata = globals()[prefix + "_metadata"]
    model = globals()[prefix + "_model"]
    if len(columns) != len(set(columns)) or metadata["feature_count"] != len(columns):
        raise RuntimeError(f"{prefix}: invalid feature manifest")
    if list(scaler.feature_names_in_) != list(columns):
        raise RuntimeError(f"{prefix}: scaler feature order mismatch")
    if not np.isfinite(scaler.mean_).all() or not np.isfinite(scaler.scale_).all() or (scaler.scale_ <= 0).any():
        raise RuntimeError(f"{prefix}: invalid scaler")
    if metadata["class_mapping"] != ["N", "Y"]:
        raise RuntimeError(f"{prefix}: unexpected class mapping")
    if any(not torch.isfinite(t).all() for t in model.state_dict().values()):
        raise RuntimeError(f"{prefix}: non-finite checkpoint")
    with torch.inference_mode():
        probe = model(torch.zeros((1, len(columns))))
    if not torch.isfinite(probe).all():
        raise RuntimeError(f"{prefix}: non-finite startup inference")

app = FastAPI(title="Loan Prediction API", version="2.1")
app.add_middleware(CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000",
                   "http://127.0.0.1:5500", "http://localhost:5500"],
    allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Do not echo financial inputs or non-JSON NaN/Infinity back to the client.
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]}
        for e in exc.errors()]})

# Supported numerical envelope = observed bounds in the supplied training CSV.
# These are model-support limits, not a lender's eligibility rules.
Bank = Literal["Axis", "BOB", "HDFC", "ICICI", "SBI"]
class LoanApplication(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    Age: int = Field(ge=21, le=64)
    Gender: Literal["Male", "Female"]
    Married: Literal["No", "Yes"]
    Dependents: int = Field(ge=0, le=3)
    Education: Literal["Graduate", "Not Graduate"]
    Self_Employed: Literal["No", "Yes"]
    ApplicantIncome: float = Field(ge=8000, le=499762)
    CoapplicantIncome: float = Field(ge=0, le=714400)
    Work_Experience: int = Field(ge=0, le=46)
    LoanAmount: float = Field(ge=50000, le=19297500)
    Loan_Amount_Term: int = Field(ge=12, le=360, description="Months")
    Loan_Purpose: Literal["Business", "Car", "Education", "Home", "Personal"]
    Credit_Score: int = Field(ge=365, le=888)
    Existing_Loans: int = Field(ge=0, le=10)
    Existing_EMIs: int = Field(ge=0, le=5, description="Original dataset-coded integer, NOT rupees. Business meaning awaits confirmation.")
    Past_Default: int = Field(ge=0, le=1)
    Credit_History_Length: int = Field(ge=0, le=44)
    Late_Payments: int = Field(ge=0, le=5)
    Debt_to_Income_Ratio: float = Field(ge=0, le=.65, description="Verified value using the dataset definition; do not infer from Existing_EMIs.")
    Savings_Balance: float = Field(ge=0, le=4792029)
    Num_Bank_Accounts: int = Field(ge=0, le=5)
    Primary_Bank: Bank | Literal["No_Bank_Account"]
    Total_Bank_Balance: float = Field(ge=0, le=7813448)
    Has_FD: Literal["No", "Yes"]
    FD_Amount: float = Field(ge=0, le=8179256)
    FD_Bank: Bank | Literal["No_FD"]
    Property_Area: Literal["Rural", "Semiurban", "Urban"]
    Property_Value: float = Field(ge=0, le=34896000)
    Credit_Utilization_Ratio: float = Field(ge=.01, le=.95)

    @model_validator(mode="before")
    @classmethod
    def reject_booleans(cls, values):
        if isinstance(values, dict) and any(isinstance(v, bool) for v in values.values()):
            raise ValueError("Use numeric values or documented category strings, not booleans")
        return values

    @model_validator(mode="after")
    def derived_range(self):
        ratio = self.LoanAmount / (self.ApplicantIncome + self.CoapplicantIncome)
        if not 0.3168 <= ratio <= 312.0241:
            raise ValueError("Derived loan-to-income ratio is outside the training range")
        return self


def _application_row(applicant):
    values = applicant.model_dump()
    values["Loan_to_Income_Ratio"] = applicant.LoanAmount / (applicant.ApplicantIncome + applicant.CoapplicantIncome)
    return pd.DataFrame([values])


def _prepare_features(row_df, encoders, multi_cat_cols, feature_columns, scaler):
    row_df = row_df.copy()
    for column, encoder in encoders.items():
        if column in row_df:
            if not row_df[column].isin(encoder.classes_).all():
                raise HTTPException(422, f"Unsupported category for {column}")
            row_df[column] = encoder.transform(row_df[column])
    for column in multi_cat_cols:
        allowed = [c[len(column)+1:] for c in feature_columns if c.startswith(column + "_")]
        if not row_df[column].isin(allowed).all():
            raise HTTPException(422, f"Unsupported category for {column}")
    numeric = [c for c in feature_columns if not any(c.startswith(k + "_") for k in multi_cat_cols)]
    if any(c not in row_df for c in numeric):
        raise HTTPException(422, "Required model inputs are missing")
    row_df = pd.get_dummies(row_df, columns=multi_cat_cols, dtype=int).reindex(columns=feature_columns, fill_value=0)
    scaled = scaler.transform(row_df)
    if not np.isfinite(scaled).all():
        raise HTTPException(422, "Inputs cannot be represented by this model")
    return torch.tensor(scaled, dtype=torch.float32)


def _features(applicant, prefix):
    return _prepare_features(_application_row(applicant), globals()[prefix + "_encoders"],
        globals()[prefix + "_metadata"]["multi_cat_cols"], globals()[prefix + "_feature_columns"],
        globals()[prefix + "_scaler"])


def _approval(applicant):
    with torch.inference_mode():
        probabilities = torch.softmax(loan_model(_features(applicant, "loan")), dim=1)[0]
    if not torch.isfinite(probabilities).all():
        raise HTTPException(503, "Approval model produced an invalid result")
    probability = float(probabilities[1])
    return {"approved": probability >= .5, "approval_probability": probability}


def _rounded_amount(requested, ratio):
    return min(requested, max(0.0, round(requested * ratio / 100.0) * 100.0))


@app.get("/")
def root():
    return {"message": "Loan prediction API is running", "frontend": "/frontend/index.html"}


@app.get("/health")
def health():
    return {"status": "ok", "loan_model": loan_metadata["model_type"],
        "price_model": price_metadata["model_type"], "input_contract": "complete_profile_required",
        "frontend_ready": True, "usage": "manual_profile_demo",
        "pending": "EMI code and DTI business definitions require confirmation before real-world use"}


@app.post("/predict-approval")
def predict_approval(applicant: LoanApplication):
    return _approval(applicant)


@app.post("/predict")
def predict_amount(applicant: LoanApplication):
    approval = _approval(applicant)
    if not approval["approved"]:
        return {**approval, "predicted_approved_amount": 0.0, "predicted_approval_ratio": 0.0}
    with torch.inference_mode():
        ratio = float(price_model(_features(applicant, "price")).item())
    if not math.isfinite(ratio):
        raise HTTPException(503, "Amount model produced an invalid result")
    ratio = min(price_metadata["ratio_max"], max(price_metadata["ratio_min"], ratio))
    return {**approval, "predicted_approved_amount": _rounded_amount(applicant.LoanAmount, ratio),
        "predicted_approval_ratio": ratio}

app.mount("/frontend", StaticFiles(directory=BASE_DIR / "frontend", html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
