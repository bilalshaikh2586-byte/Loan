(() => {
'use strict';
const nativeFetch=window.fetch.bind(window);
let token, storageOK=true;
function newKey(){const b=new Uint8Array(32);crypto.getRandomValues(b);token=Array.from(b,x=>x.toString(16).padStart(2,'0')).join('');sessionStorage.setItem('lalwani-admin-key',token);}
try {token=sessionStorage.getItem('lalwani-admin-key');if(!/^[a-f0-9]{64}$/.test(token||'')||(document.body?.dataset.page==='apply'&&!sessionStorage.getItem('lalwani-standard-draft')))newKey();}catch{storageOK=false;}
window.fetch=(url,opts={})=>{const u=new URL(url,location.href);if(u.origin===location.origin&&['/predict','/predict-approval'].includes(u.pathname))opts={...opts,headers:{...opts.headers,'X-Application-Key':token}};return nativeFetch(url,opts);};
let replay=false,busy=false;
document.addEventListener('click',e=>{if(e.target.closest('#start-again')){try{newKey();}catch{storageOK=false;}}},true);
document.addEventListener('submit',async e=>{
 const form=e.target;if(form.id!=='application-form'||replay)return;
 e.preventDefault();e.stopImmediatePropagation();if(busy||form.dataset.busy||!form.reportValidity())return;
 const error=document.getElementById('form-error');
 if(!storageOK){if(error)error.textContent='Enable browser session storage before submitting your application.';return;}
 const step=form.querySelector('#name')?1:form.querySelector('#income')?2:3;
 const fields=Object.fromEntries(new FormData(form));busy=true;
 // Freeze this step while saving so edits cannot differ from the saved snapshot.
 const controls=[...form.querySelectorAll('input,select,button')];controls.forEach(el=>el.disabled=true);
 const outside=document.getElementById('save-exit');if(outside)outside.disabled=true;
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),15000);
 try{
  const r=await nativeFetch('/addon/save',{method:'POST',headers:{'Content-Type':'application/json','X-Application-Key':token},body:JSON.stringify({step,fields}),signal:controller.signal});
  if(!r.ok)throw Error('Your details could not be saved. Check the fields and connection, then try again.');
  controls.forEach(el=>el.disabled=false);if(outside)outside.disabled=false;
  replay=true;try{form.requestSubmit();}finally{replay=false;}
 }catch(err){if(error)error.textContent=err.name==='AbortError'?'Saving timed out. Your step has not advanced. Please retry.':err.message;}
 finally{clearTimeout(timer);busy=false;if(!form.dataset.busy){controls.forEach(el=>el.disabled=false);if(outside)outside.disabled=false;}}
},true);
})();
