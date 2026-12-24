"""Lalwani admin add-on. Original model API, frontend, weights and CSV are untouched."""
import os, json, sqlite3, time, secrets, hashlib, math, re, logging
from pathlib import Path
from contextlib import contextmanager
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('LALWANI_DB_PATH', str(ROOT / 'applications.db')))
STATUSES = ('Incomplete', 'Approved', 'Rejected', 'Approval pending amount', 'API Error')
FIELDS = {
    1: {'name','email','phone','dob','gender','education','marital','employment','experience'},
    2: {'income','loanCount','credit','savings','property','Dependents','CoapplicantIncome','Existing_EMIs','Past_Default','Credit_History_Length','Late_Payments','Debt_to_Income_Ratio','Num_Bank_Accounts','Primary_Bank','Total_Bank_Balance','Has_FD','FD_Amount','FD_Bank','Property_Area','Credit_Utilization_Ratio'},
    3: {'purpose','amount','tenureMonths','demoConsent'},
}

@contextmanager
def connection():
    c = sqlite3.connect(DB, timeout=15)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()

def initialize():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with connection() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('CREATE TABLE IF NOT EXISTS applications (id TEXT PRIMARY KEY, updated REAL, step INTEGER, status TEXT, data TEXT, result TEXT)')
        columns = {r['name'] for r in c.execute('PRAGMA table_info(applications)')}
        if 'created' not in columns:
            c.execute('ALTER TABLE applications ADD COLUMN created REAL')
            c.execute('UPDATE applications SET created=updated')
        if 'revision' not in columns:
            c.execute('ALTER TABLE applications ADD COLUMN revision INTEGER NOT NULL DEFAULT 0')
        c.execute('CREATE INDEX IF NOT EXISTS applications_updated ON applications(updated DESC)')
        c.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, application_id TEXT NOT NULL, at REAL NOT NULL, kind TEXT NOT NULL, step INTEGER, status TEXT)')
        c.execute('CREATE INDEX IF NOT EXISTS events_application ON events(application_id, id)')

def read_record(key):
    with connection() as c:
        row = c.execute('SELECT * FROM applications WHERE id=?', (key,)).fetchone()
        return dict(row) if row else None

def save_step(key, step, fields):
    now = time.time()
    with connection() as c:
        c.execute('BEGIN IMMEDIATE')
        old = c.execute('SELECT * FROM applications WHERE id=?', (key,)).fetchone()
        if step > 1 and (not old or old['step'] < step - 1):
            raise ValueError('Complete the previous step first.')
        data = json.loads(old['data']) if old else {}
        # A retry of the exact same step must not erase an existing decision.
        same = old and all(data.get(k) == v for k, v in fields.items()) and old['step'] >= step
        if same:
            return old['revision']
        data.update(fields)
        revision = (old['revision'] if old else 0) + 1
        c.execute('INSERT INTO applications(id,updated,step,status,data,result,created,revision) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET updated=excluded.updated, step=excluded.step, status=excluded.status, data=excluded.data, result=excluded.result, revision=excluded.revision',
                  (key, now, max(step, old['step'] if old else 0), 'Incomplete', json.dumps(data), '{}', old['created'] if old else now, revision))
        c.execute('INSERT INTO events(application_id,at,kind,step,status) VALUES(?,?,?,?,?)', (key, now, 'step_saved', step, 'Incomplete'))
        return revision

def save_decision(key, revision, status, result):
    with connection() as c:
        c.execute('BEGIN IMMEDIATE')
        changed = c.execute('UPDATE applications SET updated=?,status=?,result=? WHERE id=? AND revision=?',
                            (time.time(), status, json.dumps(result, allow_nan=False), key, revision)).rowcount
        if changed:
            c.execute('INSERT INTO events(application_id,at,kind,step,status) VALUES(?,?,?,?,?)', (key, time.time(), 'decision', 3, status))
        return bool(changed)

def public_row(row):
    data = json.loads(row['data'])
    result = json.loads(row['result'])
    return {'id': row['id'], 'created': row['created'], 'updated': row['updated'], 'step': row['step'], 'status': row['status'],
            'inactive': row['status'] == 'Incomplete' and time.time() - row['updated'] >= 1800,
            'name': data.get('name', 'Unnamed applicant'), 'phone': data.get('phone', ''), 'email': data.get('email', ''),
            'purpose': data.get('purpose', ''), 'amount': data.get('amount'), 'approved_amount': result.get('predicted_approved_amount')}

def listing(query):
    q = query.get('q', [''])[0][:150].strip().lower()
    status = query.get('status', [''])[0]
    if status and status not in STATUSES and status != 'Inactive':
        raise ValueError('Unknown status filter.')
    page = max(1, int(query.get('page', ['1'])[0]))
    size = 12
    clauses, params = [], []
    if q:
        escaped = q.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        clauses.append("(lower(data) LIKE ? ESCAPE '\\' OR id LIKE ? ESCAPE '\\')")
        params.extend(['%' + escaped + '%'] * 2)
    if status == 'Inactive':
        clauses.append('status=? AND updated<?'); params.extend(['Incomplete', time.time() - 1800])
    elif status:
        clauses.append('status=?'); params.append(status)
    where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
    with connection() as c:
        total = c.execute('SELECT count(*) FROM applications' + where, params).fetchone()[0]
        pages = max(1, math.ceil(total / size)); page = min(page, pages)
        rows = c.execute('SELECT * FROM applications' + where + ' ORDER BY updated DESC,id LIMIT ? OFFSET ?', params + [size, (page - 1) * size]).fetchall()
        counts = dict(c.execute('SELECT status,count(*) FROM applications GROUP BY status').fetchall())
        inactive = c.execute('SELECT count(*) FROM applications WHERE status=? AND updated<?', ('Incomplete', time.time() - 1800)).fetchone()[0]
        attention = c.execute('SELECT * FROM applications WHERE status=? ORDER BY updated ASC LIMIT 4', ('Incomplete',)).fetchall()
        start = int(time.time() // 86400) * 86400 - 6 * 86400
        days = [0] * 7
        for r in c.execute('SELECT cast((created-?)/86400 as integer) day,count(*) n FROM applications WHERE created>=? GROUP BY day', (start, start)):
            if 0 <= r['day'] < 7: days[r['day']] = r['n']
    return {'rows': [public_row(r) for r in rows], 'total': total, 'page': page, 'pages': pages, 'page_size': size,
            'counts': {s: counts.get(s, 0) for s in STATUSES}, 'inactive_count': inactive,
            'attention': [public_row(r) for r in attention], 'activity': {'start': start, 'days': days}, 'server_time': time.time()}

class Addon:
    def __init__(self, original, password):
        if len(password) < 12: raise ValueError('Admin password must have at least 12 characters.')
        self.original, self.password = original, password
        self.sessions, self.attempts = {}, {}
        initialize()

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http': return await self.original(scope, receive, send)
        path, method = scope['path'], scope['method']
        headers = dict(scope['headers'])
        async def respond(code, data, kind='application/json', extra=()):
            body = data.encode() if isinstance(data, str) else json.dumps(data, allow_nan=False).encode()
            hs = [(b'content-type', kind.encode()), (b'cache-control', b'no-store'), (b'x-content-type-options', b'nosniff'), (b'x-frame-options', b'DENY'), (b'referrer-policy', b'same-origin')]
            if path.startswith('/admin'):
                hs.append((b'content-security-policy', b"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"))
            await send({'type': 'http.response.start', 'status': code, 'headers': hs + list(extra)})
            await send({'type': 'http.response.body', 'body': body})
        async def body_json():
            raw = b''
            while True:
                event = await receive()
                if event['type'] == 'http.disconnect': raise ValueError('Request disconnected.')
                raw += event.get('body', b'')
                if len(raw) > 32768: raise ValueError('Request too large.')
                if not event.get('more_body'): break
            value = json.loads(raw)
            if not isinstance(value, dict): raise ValueError('Expected an object.')
            return value
        def same_origin():
            origin = headers.get(b'origin')
            return not origin or urlsplit(origin.decode(errors='ignore')).netloc == headers.get(b'host', b'').decode()
        def session_id():
            try:
                cookie = SimpleCookie(); cookie.load(headers.get(b'cookie', b'').decode())
                return cookie['lalwani_admin'].value if 'lalwani_admin' in cookie else ''
            except Exception: return ''
        sid = session_id(); now = time.time()
        authenticated = self.sessions.get(hashlib.sha256(sid.encode()).hexdigest(), 0) > now
        if path in ('/admin','/admin/'):
            return await respond(200, (ROOT/'admin_ui/index.html').read_text(), 'text/html; charset=utf-8')
        assets = {'/admin/assets/style.css': ('style.css', 'text/css'), '/admin/assets/app.js': ('app.js', 'application/javascript')}
        if path in assets:
            name, kind = assets[path]; return await respond(200, (ROOT/'admin_ui'/name).read_text(), kind)
        if path == '/admin/api/login':
            if method != 'POST' or not same_origin(): return await respond(403, {'error': 'Request not allowed.'})
            ip = (scope.get('client') or ('unknown', 0))[0]
            self.attempts = {k:v for k,v in self.attempts.items() if v[1] > now}
            self.sessions = {k:v for k,v in self.sessions.items() if v > now}
            tries, until = self.attempts.get(ip, (0, now + 300))
            if tries >= 5: return await respond(429, {'error': 'Too many attempts. Try again in five minutes.'})
            try:
                data = await body_json()
                valid = secrets.compare_digest(str(data.get('password','')).encode(), self.password.encode()) and data.get('username') == 'admin'
            except (ValueError, TypeError): valid = False
            if not valid:
                if len(self.attempts) < 10000: self.attempts[ip] = (tries+1, until)
                return await respond(401, {'error': 'Incorrect username or password.'})
            self.attempts.pop(ip, None)
            token = secrets.token_urlsafe(32); self.sessions[hashlib.sha256(token.encode()).hexdigest()] = now + 28800
            cookie = f'lalwani_admin={token}; Path=/admin; HttpOnly; SameSite=Strict; Max-Age=28800' + ('; Secure' if scope.get('scheme') == 'https' else '')
            return await respond(200, {'ok': True}, extra=[(b'set-cookie', cookie.encode())])
        if path.startswith('/admin/api/'):
            if not authenticated: return await respond(401, {'error': 'Please sign in.'})
            if path == '/admin/api/logout' and method == 'POST':
                if not same_origin(): return await respond(403, {'error': 'Request not allowed.'})
                self.sessions.pop(hashlib.sha256(sid.encode()).hexdigest(), None)
                return await respond(200, {'ok': True}, extra=[(b'set-cookie', b'lalwani_admin=; Path=/admin; HttpOnly; SameSite=Strict; Max-Age=0')])
            if method != 'GET': return await respond(405, {'error': 'Method not allowed.'})
            if path == '/admin/api/session': return await respond(200, {'username': 'admin'})
            try:
                if path == '/admin/api/applications':
                    return await respond(200, listing(parse_qs(scope.get('query_string', b'').decode())))
                if path.startswith('/admin/api/applications/'):
                    key = path.rsplit('/', 1)[-1]; record = read_record(key)
                    if not record: return await respond(404, {'error': 'Application not found.'})
                    with connection() as c: events = [dict(r) for r in c.execute('SELECT at,kind,step,status FROM events WHERE application_id=? ORDER BY id', (key,))]
                    return await respond(200, {**public_row(record), 'data': json.loads(record['data']), 'result': json.loads(record['result']), 'events': events})
            except (ValueError, UnicodeError): return await respond(400, {'error': 'Invalid filter or page.'})
            except sqlite3.Error:
                logging.exception('Admin database read failed'); return await respond(503, {'error': 'Database temporarily unavailable. Please retry.'})
            return await respond(404, {'error': 'Not found.'})
        if path == '/addon.js': return await respond(200, (ROOT/'admin_bridge.js').read_text(), 'application/javascript')
        token = headers.get(b'x-application-key', b'').decode(errors='ignore')
        key = hashlib.sha256(token.encode()).hexdigest() if re.fullmatch('[0-9a-f]{64}', token) else None
        if path == '/addon/save':
            if method != 'POST' or not key or not same_origin(): return await respond(400, {'error': 'Invalid save request.'})
            try:
                data = await body_json(); step, fields = data.get('step'), data.get('fields')
                if type(step) is not int or step not in FIELDS or not isinstance(fields, dict) or set(fields) != FIELDS[step]: raise ValueError('Complete every field in this step.')
                if any(type(v) not in (str,int,float) or len(str(v)) > 1500 or (isinstance(v,float) and not math.isfinite(v)) for v in fields.values()): raise ValueError('Invalid field values.')
                if step == 1 and (not str(fields['name']).strip() or not re.fullmatch('[0-9]{10}', str(fields['phone']))): raise ValueError('Enter a name and a 10-digit phone number.')
                revision = save_step(key, step, fields)
                return await respond(200, {'saved': True, 'revision': revision})
            except (ValueError, TypeError) as exc: return await respond(400, {'error': str(exc)})
            except sqlite3.Error:
                logging.exception('Step save failed'); return await respond(503, {'error': 'Could not save. Please retry.'})
        messages = []
        async def collect(event): messages.append(event)
        if path in ('/predict','/predict-approval') and key and method == 'POST':
            record = None
            try:
                record = read_record(key)
                if not record or record['step'] < 3: return await respond(409, {'detail': 'Save all form steps before prediction.'})
                await self.original(scope, receive, collect)
                start = next(m for m in messages if m['type'] == 'http.response.start')
                result = json.loads(b''.join(m.get('body', b'') for m in messages))
                status = ('Approved' if path == '/predict' else 'Approval pending amount') if result.get('approved') is True else 'Rejected' if result.get('approved') is False else 'API Error'
                if start['status'] != 200: status = 'API Error'
                if not save_decision(key, record['revision'], status, result): return await respond(409, {'detail': 'Profile changed during evaluation. Please submit again.'})
            except Exception:
                logging.exception('Prediction tracking failed')
                try:
                    if record: save_decision(key, record['revision'], 'API Error', {'detail': 'Evaluation or decision saving failed. Retry submission.'})
                except Exception: pass
                return await respond(503, {'detail': 'Could not complete and save the decision. Please retry.'})
            for message in messages: await send(message)
            return
        if path.startswith('/frontend/') and (path.endswith('.html') or path == '/frontend/'):
            # A cached 304 used to skip bridge injection; always serve the injected HTML fresh.
            copied = dict(scope); copied['headers'] = [(k,v) for k,v in scope['headers'] if k.lower() not in (b'if-none-match', b'if-modified-since')]
            await self.original(copied, receive, collect)
            start = next(m for m in messages if m['type'] == 'http.response.start')
            raw = b''.join(m.get('body', b'') for m in messages)
            if start['status'] == 200:
                raw = raw.replace(b'<head>', b'<head><script>window.LALWANI_API_BASE=location.origin;</script><script src="/addon.js" defer></script>', 1)
                start['headers'] = [(k,v) for k,v in start['headers'] if k.lower() not in (b'content-length',b'etag',b'last-modified',b'cache-control')] + [(b'cache-control',b'no-store')]
            await send(start); await send({'type':'http.response.body','body':raw}); return
        return await self.original(scope, receive, send)

if __name__ == '__main__':
    import getpass
    password = os.environ.get('LALWANI_ADMIN_PASSWORD') or getpass.getpass('Admin password (12+ characters): ')
    if len(password) < 12: raise SystemExit('Use at least 12 characters.')
    from app import app
    import uvicorn
    uvicorn.run(Addon(app, password), host='0.0.0.0', port=int(os.environ.get('PORT','8000')))
