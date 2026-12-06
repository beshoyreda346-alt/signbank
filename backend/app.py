"""SignBank backend: Flask + SQLite. Serves the website AND the API from one address.

Run:  pip install -r requirements.txt
      python create_staff.py staff@example.com "Staff Name"
      python app.py            ->  http://localhost:5000
"""
import base64
import binascii
import hashlib
import os
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import Flask, abort, g, jsonify, request, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

import db
from auth_utils import DUMMY_HASH, hash_password, verify_password
from recognizer import load_recognizer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                       # the website files live one level up
DEFAULT_DB = os.path.join(HERE, 'data', 'signbank.db')
COOKIE = 'sb_session'
SESSION_HOURS = 8
EMAIL_RE = re.compile(r'^[^@\s]{1,64}@[^@\s]{1,185}\.[^@\s]{2,}$')
PHONE_RE = re.compile(r'^\+?[0-9 ]{8,15}$')
CLIENT_ID_RE = re.compile(r'^[A-Za-z0-9._-]{8,64}$')
STATIC_RE = re.compile(r'^[A-Za-z0-9_-]+\.(html|js|css)$')
MAX_FRAME_BYTES = 1_500_000
MAX_FRAMES = 16
MAX_TOTAL_BYTES = 5_000_000
MAX_FAILS, FAIL_WINDOW = 5, 15 * 60                # sign-in rate limit


class ApiError(Exception):
    def __init__(self, status, code, message=''):
        super().__init__(message or code)
        self.status, self.code, self.message = status, code, message or code


def now_iso(offset=None):
    t = datetime.now(timezone.utc) + (offset or timedelta())
    return t.isoformat(timespec='seconds')


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def bootstrap_staff(path):
    """Hosts without a shell: create the staff account from environment variables at start-up."""
    email, password = os.environ.get('SIGNBANK_STAFF_EMAIL'), os.environ.get('SIGNBANK_STAFF_PASSWORD')
    if not (email and password and len(password) >= 8):
        return
    conn = db.connect(path)
    conn.execute(
        """INSERT INTO users (email, full_name, password_hash, role, created_at) VALUES (?,?,?, 'staff', ?)
           ON CONFLICT(email) DO UPDATE SET password_hash=excluded.password_hash, role='staff'""",
        (email.strip().lower(), os.environ.get('SIGNBANK_STAFF_NAME', 'Staff'), hash_password(password), now_iso()))
    conn.commit()
    conn.close()


def create_app(db_path=None):
    app = Flask(__name__, static_folder=None)
    app.config['DB_PATH'] = db_path or os.environ.get('SIGNBANK_DB', DEFAULT_DB)
    app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
    if os.environ.get('SIGNBANK_BEHIND_PROXY') == '1':     # real client IP + https from the host's proxy
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    db.init_db(app.config['DB_PATH'])
    bootstrap_staff(app.config['DB_PATH'])
    app.teardown_appcontext(db.close_db)
    recognizer = load_recognizer()
    fails = {}                                     # (ip, email) -> [timestamps]; single-process only

    # ---------- helpers ----------
    def is_https():
        return request.is_secure or request.headers.get('X-Forwarded-Proto') == 'https'

    def body():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ApiError(400, 'invalid_input')
        return data

    def text_field(data, key, lo, hi):
        value = data.get(key)
        if not isinstance(value, str) or not lo <= len(value.strip()) <= hi:
            raise ApiError(400, 'invalid_input', f'{key} must be {lo}-{hi} characters')
        return value.strip()

    def current_user():
        if not hasattr(g, 'user'):
            g.user = None
            token = request.cookies.get(COOKIE)
            if token:
                g.user = db.query_one(
                    """SELECT u.id, u.email, u.full_name, u.role FROM sessions s
                       JOIN users u ON u.id = s.user_id
                       WHERE s.token_hash = ? AND s.expires_at > ?""", (sha(token), now_iso()))
        return g.user

    def login_required(role=None):
        def wrap(fn):
            @wraps(fn)
            def inner(*a, **kw):
                user = current_user()
                if not user:
                    raise ApiError(401, 'unauthorized')
                if role and user['role'] != role:
                    raise ApiError(403, 'forbidden')
                return fn(*a, **kw)
            return inner
        return wrap

    def user_json(u):
        return {'id': u['id'], 'fullName': u['full_name'], 'email': u['email'], 'role': u['role']}

    def start_session(user_id, payload, status=200):
        token = secrets.token_urlsafe(32)          # random value; only its hash is stored
        db.execute('DELETE FROM sessions WHERE expires_at < ?', (now_iso(),))
        db.execute('INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?,?,?)',
                   (sha(token), user_id, now_iso(timedelta(hours=SESSION_HOURS))))
        resp = jsonify(payload)
        resp.status_code = status
        resp.set_cookie(COOKIE, token, max_age=SESSION_HOURS * 3600, httponly=True,
                        samesite='Lax', secure=is_https())
        return resp

    def item_json(r, with_customer=False):
        out = {'id': r['id'], 'ref': 'REQ-%04d' % r['id'], 'text': r['text'], 'source': r['source'],
               'confidence': r['confidence'], 'wasEdited': bool(r['was_edited']), 'status': r['status'],
               'replyText': r['reply_text'], 'repliedAt': r['replied_at'], 'createdAt': r['created_at']}
        if with_customer:
            out['customerName'] = r['full_name']
        return out

    # ---------- security headers / checks ----------
    @app.before_request
    def require_json_for_posts():
        # A cross-site <form> cannot send JSON, which blocks CSRF together with SameSite cookies
        if request.method == 'POST' and request.path.startswith('/api/') and not request.is_json:
            raise ApiError(415, 'invalid_input', 'JSON required')

    @app.after_request
    def headers(resp):
        resp.headers['X-Content-Type-Options'] = 'nosniff'
        resp.headers['Referrer-Policy'] = 'no-referrer'
        resp.headers['Content-Security-Policy'] = (
            "default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
            "font-src https://fonts.gstatic.com; img-src 'self' data:; media-src 'self' blob:; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        resp.headers['Cache-Control'] = 'no-store' if request.path.startswith('/api/') else 'no-cache'
        return resp

    @app.errorhandler(ApiError)
    def api_error(e):
        return jsonify({'code': e.code, 'message': e.message}), e.status

    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(413)
    def http_error(e):
        code = {404: 'not_found', 405: 'invalid_input', 413: 'invalid_input'}[e.code]
        if request.path.startswith('/api/'):
            return jsonify({'code': code, 'message': e.name}), e.code
        return e.name, e.code

    # ---------- auth ----------
    @app.get('/api/health')
    def health():
        return jsonify({'ok': True})

    @app.post('/api/auth/signup')
    def signup():
        d = body()
        name = text_field(d, 'fullName', 2, 80)
        email = text_field(d, 'email', 5, 254).lower()
        phone = text_field(d, 'phone', 8, 20)
        password = d.get('password')
        if not EMAIL_RE.match(email) or not PHONE_RE.match(phone):
            raise ApiError(400, 'invalid_input')
        if not isinstance(password, str) or not 8 <= len(password) <= 128:
            raise ApiError(400, 'invalid_input')
        if db.query_one('SELECT 1 FROM users WHERE email = ?', (email,)):
            raise ApiError(409, 'email_taken')
        cur = db.execute(
            "INSERT INTO users (email, full_name, phone, password_hash, role, created_at) VALUES (?,?,?,?, 'customer', ?)",
            (email, name, phone, hash_password(password), now_iso()))
        user = db.query_one('SELECT id, email, full_name, role FROM users WHERE id = ?', (cur.lastrowid,))
        return start_session(user['id'], {'user': user_json(user)}, 201)

    @app.post('/api/auth/signin')
    def signin():
        d = body()
        email, password = d.get('email'), d.get('password')
        if not isinstance(email, str) or not isinstance(password, str) or len(password) > 128:
            raise ApiError(400, 'invalid_input')
        email = email.strip().lower()
        key = (request.remote_addr, email)
        recent = [t for t in fails.get(key, []) if time.time() - t < FAIL_WINDOW]
        if len(recent) >= MAX_FAILS:
            raise ApiError(429, 'rate_limited')
        row = db.query_one('SELECT * FROM users WHERE email = ?', (email,))
        ok = verify_password(password, row['password_hash'] if row else DUMMY_HASH)
        if not (row and ok):
            fails[key] = recent + [time.time()]
            raise ApiError(401, 'invalid_credentials')
        fails.pop(key, None)
        return start_session(row['id'], {'user': user_json(row)})

    @app.post('/api/auth/signout')
    def signout():
        token = request.cookies.get(COOKIE)
        if token:
            db.execute('DELETE FROM sessions WHERE token_hash = ?', (sha(token),))
        resp = app.response_class(status=204)
        resp.delete_cookie(COOKIE)
        return resp

    @app.get('/api/auth/me')
    @login_required()
    def me():
        return jsonify({'user': user_json(current_user())})

    # ---------- requests ----------
    @app.post('/api/requests')
    @login_required('customer')
    def create_request():
        d = body()
        client_id = d.get('clientRequestId')
        if not isinstance(client_id, str) or not CLIENT_ID_RE.match(client_id):
            raise ApiError(400, 'invalid_input')
        text = text_field(d, 'text', 1, 500)
        source = d.get('source')
        conf = d.get('confidence')
        if source not in ('sign', 'typed'):
            raise ApiError(400, 'invalid_input')
        if conf is not None and (isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1):
            raise ApiError(400, 'invalid_input')
        edited = d.get('wasEdited', False)
        if not isinstance(edited, bool):
            raise ApiError(400, 'invalid_input')
        uid = current_user()['id']
        existing = db.query_one('SELECT * FROM requests WHERE user_id = ? AND client_request_id = ?', (uid, client_id))
        status = 200
        if not existing:                            # same clientRequestId twice => same request, no duplicate
            cur = db.execute(
                """INSERT INTO requests (user_id, client_request_id, text, source, confidence, was_edited, created_at)
                   VALUES (?,?,?,?,?,?,?)""", (uid, client_id, text, source, conf, int(edited), now_iso()))
            existing = db.query_one('SELECT * FROM requests WHERE id = ?', (cur.lastrowid,))
            status = 201
        return jsonify({'requestId': 'REQ-%04d' % existing['id'], 'receivedAt': existing['created_at'],
                        'status': existing['status']}), status

    @app.get('/api/requests/mine')
    @login_required('customer')
    def my_requests():
        rows = db.query_all('SELECT * FROM requests WHERE user_id = ? ORDER BY id DESC LIMIT 50',
                            (current_user()['id'],))
        return jsonify({'items': [item_json(r) for r in rows]})

    @app.get('/api/requests')
    @login_required('staff')
    def staff_requests():
        status = request.args.get('status')
        sql = """SELECT r.*, u.full_name FROM requests r JOIN users u ON u.id = r.user_id"""
        args = ()
        if status in ('new', 'answered'):
            sql += ' WHERE r.status = ?'
            args = (status,)
        rows = db.query_all(sql + ' ORDER BY r.id DESC LIMIT 100', args)
        return jsonify({'items': [item_json(r, True) for r in rows]})

    @app.post('/api/requests/<int:rid>/reply')
    @login_required('staff')
    def reply(rid):
        text = text_field(body(), 'text', 1, 1000)
        cur = db.execute(
            """UPDATE requests SET reply_text = ?, status = 'answered', replied_at = ?, replied_by = ?
               WHERE id = ? AND status = 'new'""", (text, now_iso(), current_user()['id'], rid))
        if cur.rowcount == 0:                       # atomic: two staff cannot both answer
            if not db.query_one('SELECT 1 FROM requests WHERE id = ?', (rid,)):
                raise ApiError(404, 'not_found')
            raise ApiError(409, 'already_answered')
        return jsonify({'ok': True})

    # ---------- AI ----------
    def decode_jpeg(value):
        if not isinstance(value, str):
            raise ApiError(400, 'invalid_input')
        try:
            raw = base64.b64decode(re.sub(r'^data:image/jpeg;base64,', '', value), validate=True)
        except (binascii.Error, ValueError):
            raise ApiError(400, 'invalid_input')
        if not raw.startswith(b'\xff\xd8\xff') or len(raw) > MAX_FRAME_BYTES:
            raise ApiError(400, 'invalid_input', 'JPEG up to 1.5 MB expected')
        return raw

    @app.post('/api/recognize')
    @login_required()
    def recognize():
        d = body()
        lang = d.get('lang')
        frames = d.get('frames')
        if frames is None and 'image' in d:             # one image is accepted too
            frames = [d['image']]
        if lang not in ('ar', 'en') or not isinstance(frames, list) or not 1 <= len(frames) <= MAX_FRAMES:
            raise ApiError(400, 'invalid_input')
        jpegs = [decode_jpeg(f) for f in frames]
        if sum(len(j) for j in jpegs) > MAX_TOTAL_BYTES:
            raise ApiError(400, 'invalid_input')
        return jsonify(recognizer.predict_frames(jpegs, lang))   # frames are never stored

    # ---------- website files (whitelist only: never expose backend/ or the database) ----------
    @app.get('/')
    def index():
        return send_from_directory(ROOT, 'index.html')

    @app.get('/<path:name>')
    def site_file(name):
        if not STATIC_RE.match(name):
            abort(404)
        return send_from_directory(ROOT, name)

    return app


if __name__ == '__main__':
    create_app().run(host=os.environ.get('HOST', '127.0.0.1'), port=int(os.environ.get('PORT', 5000)))
