"""SignBank backend: Flask + SQLite. Serves the website AND the API from one address.

Run:  pip install -r requirements.txt
      python create_staff.py staff@example.com "Staff Name"
      python app.py            ->  http://localhost:5000
"""
import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import sqlite3
import ssl
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from functools import wraps
from urllib.parse import urlencode, urlsplit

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
MAX_RATE_LIMIT_KEYS = 4096                         # cap per-process rate-limit state in memory
RECOGNITION_PROVENANCE_TTL = 10 * 60                # signed recognition attestations are short-lived
PASSWORD_RESET_TTL = timedelta(minutes=30)
PASSWORD_RESET_MAX_ATTEMPTS = 3
PASSWORD_RESET_WINDOW = 60 * 60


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


def password_reset_configuration():
    """Return the configured public URL only when outbound reset email has a safe setup."""
    host = os.environ.get('SIGNBANK_SMTP_HOST', '').strip()
    sender = os.environ.get('SIGNBANK_SMTP_FROM', '').strip()
    public_url = os.environ.get('SIGNBANK_PUBLIC_URL', '').strip().rstrip('/')
    if not (host and sender and public_url):
        return None
    try:
        parsed = urlsplit(public_url)
        if not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
            return None
        local_hosts = ('localhost', '127.0.0.1', '::1')
        if parsed.scheme not in ('https', 'http'):
            return None
        if parsed.scheme != 'https' and parsed.hostname not in local_hosts:
            return None
    except ValueError:
        return None
    return public_url


def send_password_reset_email(recipient, reset_link):
    """Deliver the reset link over SMTP; never log or return the token."""
    host = os.environ['SIGNBANK_SMTP_HOST'].strip()
    sender = os.environ['SIGNBANK_SMTP_FROM'].strip()
    port = int(os.environ.get('SIGNBANK_SMTP_PORT', '587'))
    username = os.environ.get('SIGNBANK_SMTP_USERNAME', '')
    password = os.environ.get('SIGNBANK_SMTP_PASSWORD', '')
    use_starttls = os.environ.get('SIGNBANK_SMTP_STARTTLS', '1') != '0'
    if not use_starttls and host not in ('localhost', '127.0.0.1', '::1'):
        raise RuntimeError('SMTP transport must use TLS')
    if bool(username) != bool(password):
        raise RuntimeError('Both SMTP username and password are required')

    message = EmailMessage()
    message['Subject'] = 'Reset your SIGNBANK password'
    message['From'] = sender
    message['To'] = recipient
    message.set_content(
        'A password reset was requested for this SIGNBANK account. '
        'If you requested it, open the one-time link below within 30 minutes. '
        'If you did not request it, ignore this email.\n\n' + reset_link)
    with smtplib.SMTP(host, port, timeout=10) as smtp:
        smtp.ehlo()
        if use_starttls:
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
        if username:
            smtp.login(username, password)
        smtp.send_message(message)


def create_app(db_path=None):
    app = Flask(__name__, static_folder=None)
    app.config['DB_PATH'] = db_path or os.environ.get('SIGNBANK_DB', DEFAULT_DB)
    behind_proxy = os.environ.get('SIGNBANK_BEHIND_PROXY') == '1'
    model_configured = bool(os.environ.get('SIGNBANK_MODEL', '').strip())
    configured_provenance_secret = os.environ.get('SIGNBANK_PROVENANCE_SECRET')
    if configured_provenance_secret is not None:
        configured_provenance_secret = configured_provenance_secret.strip()
    if ((configured_provenance_secret is not None or behind_proxy or model_configured)
            and (not configured_provenance_secret or len(configured_provenance_secret) < 32)):
        raise RuntimeError('SIGNBANK_PROVENANCE_SECRET must be at least 32 characters')
    app.config['RECOGNITION_PROVENANCE_SECRET'] = (
        configured_provenance_secret.encode() if configured_provenance_secret else secrets.token_bytes(32))
    app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
    if behind_proxy:                                       # real client IP + https from the host's proxy
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    db.init_db(app.config['DB_PATH'])
    bootstrap_staff(app.config['DB_PATH'])
    app.teardown_appcontext(db.close_db)
    recognizer = load_recognizer()

    # ---------- helpers ----------
    def is_https():
        return request.is_secure

    def check_rate_limit(scope, subject, limit, window, record_hit=False, clear_on_pass=False):
        now = time.time()
        with db.transaction() as conn:
            conn.execute('DELETE FROM rate_limit_events WHERE expires_at <= ?', (now,))
            count = conn.execute(
                'SELECT COUNT(*) FROM rate_limit_events WHERE scope = ? AND subject = ? AND expires_at > ?',
                (scope, subject, now)).fetchone()[0]
            if count >= limit:
                return False
            if count == 0:
                active_keys = conn.execute(
                    'SELECT COUNT(DISTINCT subject) FROM rate_limit_events WHERE scope = ? AND expires_at > ?',
                    (scope, now)).fetchone()[0]
                if active_keys >= MAX_RATE_LIMIT_KEYS:
                    return False
            if record_hit:
                conn.execute(
                    'INSERT INTO rate_limit_events (scope, subject, attempted_at, expires_at) VALUES (?,?,?,?)',
                    (scope, subject, now, now + window))
            elif clear_on_pass and count > 0:
                conn.execute('DELETE FROM rate_limit_events WHERE scope = ? AND subject = ?', (scope, subject))
        return True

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

    def issue_recognition_provenance(user_id, text, simulated, confidence):
        claims = {
            'uid': int(user_id), 'simulated': simulated, 'confidence': confidence,
            'iat': int(time.time()), 'nonce': secrets.token_urlsafe(12),
        }
        payload = json.dumps(claims, sort_keys=True, separators=(',', ':')).encode()
        encoded = base64.urlsafe_b64encode(payload).rstrip(b'=').decode()
        signed = (encoded + '.' + sha(text)).encode()
        signature = hmac.new(app.config['RECOGNITION_PROVENANCE_SECRET'], signed, hashlib.sha256).digest()
        return encoded + '.' + base64.urlsafe_b64encode(signature).rstrip(b'=').decode()

    def verify_recognition_provenance(token, user_id, text):
        if not isinstance(token, str) or len(token) > 2048 or token.count('.') != 1:
            return None
        encoded, signature_text = token.split('.', 1)
        try:
            payload = base64.b64decode(encoded + '=' * (-len(encoded) % 4), altchars=b'-_', validate=True)
            signature = base64.b64decode(signature_text + '=' * (-len(signature_text) % 4), altchars=b'-_', validate=True)
            claims = json.loads(payload)
        except (binascii.Error, ValueError, TypeError, json.JSONDecodeError):
            return None
        if not isinstance(claims, dict):
            return None
        signed = (encoded + '.' + sha(text)).encode()
        expected = hmac.new(app.config['RECOGNITION_PROVENANCE_SECRET'], signed, hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            return None
        issued_at = claims.get('iat')
        confidence = claims.get('confidence')
        if (type(claims.get('uid')) is not int or claims['uid'] != int(user_id)
                or not isinstance(claims.get('simulated'), bool)
                or not isinstance(claims.get('nonce'), str)
                or type(issued_at) is not int
                or issued_at > time.time() + 30
                or time.time() - issued_at > RECOGNITION_PROVENANCE_TTL
                or (confidence is not None and
                    (isinstance(confidence, bool) or not isinstance(confidence, (int, float))
                     or not 0 <= confidence <= 1))):
            return None
        return claims

    def consume_recognition_provenance(conn, claims):
        conn.execute('DELETE FROM recognition_provenance_uses WHERE expires_at <= ?', (now_iso(),))
        expires_at = datetime.fromtimestamp(
            claims['iat'] + RECOGNITION_PROVENANCE_TTL, timezone.utc).isoformat(timespec='seconds')
        try:
            conn.execute('INSERT INTO recognition_provenance_uses (nonce, expires_at) VALUES (?,?)',
                         (claims['nonce'], expires_at))
        except sqlite3.IntegrityError:
            raise ApiError(409, 'recognition_provenance_replayed')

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
        previous = request.cookies.get(COOKIE)
        if previous:
            db.execute('DELETE FROM sessions WHERE token_hash = ?', (sha(previous),))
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
        if request.method in ('POST', 'PUT', 'PATCH', 'DELETE') and request.path.startswith('/api/'):
            origin = request.headers.get('Origin')
            if origin is not None:
                try:
                    parsed_origin = urlsplit(origin.strip())
                    expected_origin = urlsplit(request.host_url)
                    origin_port = parsed_origin.port
                    expected_port = expected_origin.port
                except ValueError:
                    raise ApiError(403, 'forbidden', 'Cross-origin request blocked')
                if (parsed_origin.scheme.lower() not in ('http', 'https')
                        or not parsed_origin.netloc or not parsed_origin.hostname
                        or parsed_origin.path not in ('', '/')
                        or parsed_origin.query or parsed_origin.fragment
                        or parsed_origin.username or parsed_origin.password
                        or (parsed_origin.scheme.lower(), parsed_origin.netloc.lower(),
                            parsed_origin.hostname.lower(), origin_port)
                        != (expected_origin.scheme.lower(), expected_origin.netloc.lower(),
                            (expected_origin.hostname or '').lower(), expected_port)):
                    raise ApiError(403, 'forbidden', 'Cross-origin request blocked')
            if not request.is_json:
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
        portal = d.get('portal')
        if portal is not None and portal not in ('customer', 'staff'):
            raise ApiError(400, 'invalid_input')
        if not isinstance(email, str) or not isinstance(password, str) or len(password) > 128:
            raise ApiError(400, 'invalid_input')
        email = email.strip().lower()
        key = sha(f"{request.remote_addr or 'unknown'}\0{email}")
        if not check_rate_limit('signin', key, MAX_FAILS, FAIL_WINDOW):
            raise ApiError(429, 'rate_limited')
        row = db.query_one('SELECT * FROM users WHERE email = ?', (email,))
        ok = verify_password(password, row['password_hash'] if row else DUMMY_HASH)
        if not (row and ok):
            if not check_rate_limit('signin', key, MAX_FAILS, FAIL_WINDOW, record_hit=True):
                raise ApiError(429, 'rate_limited')
            raise ApiError(401, 'invalid_credentials')
        if portal and row['role'] != portal:
            if not check_rate_limit('signin', key, MAX_FAILS, FAIL_WINDOW, record_hit=True):
                raise ApiError(429, 'rate_limited')
            raise ApiError(403, 'wrong_login_portal')
        if not check_rate_limit('signin', key, MAX_FAILS, FAIL_WINDOW, clear_on_pass=True):
            raise ApiError(429, 'rate_limited')
        return start_session(row['id'], {'user': user_json(row)})

    @app.post('/api/auth/signout')
    def signout():
        token = request.cookies.get(COOKIE)
        if token:
            db.execute('DELETE FROM sessions WHERE token_hash = ?', (sha(token),))
        resp = app.response_class(status=204)
        resp.delete_cookie(COOKIE)
        return resp

    @app.post('/api/auth/password-reset/request')
    def request_password_reset():
        d = body()
        email = text_field(d, 'email', 5, 254).lower()
        if not EMAIL_RE.match(email):
            raise ApiError(400, 'invalid_input')
        public_url = password_reset_configuration()
        if public_url is None:
            raise ApiError(503, 'password_recovery_unavailable')

        ip_key = sha(request.remote_addr or 'unknown')
        if not check_rate_limit(
                'reset_request', ip_key, PASSWORD_RESET_MAX_ATTEMPTS, PASSWORD_RESET_WINDOW, record_hit=True):
            raise ApiError(429, 'rate_limited')

        token = secrets.token_urlsafe(32)
        token_hash = sha(token)
        expires_at = now_iso(PASSWORD_RESET_TTL)
        reset_link = public_url + '/#' + urlencode({'reset': token})
        with db.transaction() as conn:
            conn.execute('DELETE FROM password_reset_tokens WHERE expires_at <= ?', (now_iso(),))
            user = conn.execute('SELECT id FROM users WHERE email = ?', (email,)).fetchone()
            if user:
                conn.execute('DELETE FROM password_reset_tokens WHERE user_id = ?', (user['id'],))
                conn.execute('INSERT INTO password_reset_tokens (token_hash,user_id,expires_at) VALUES (?,?,?)',
                             (token_hash, user['id'], expires_at))
            else:
                conn.execute('DELETE FROM password_reset_tokens WHERE user_id IS NULL')
                conn.execute('DELETE FROM password_reset_tokens WHERE token_hash = ?', (token_hash,))
        if user:
            try:
                send_password_reset_email(email, reset_link)
            except Exception:
                # Keep the response identical for known and unknown accounts; the UI never claims success.
                with db.transaction() as conn:
                    conn.execute('DELETE FROM password_reset_tokens WHERE token_hash = ?', (token_hash,))
                app.logger.warning('Password reset email delivery failed')

        return jsonify({'code': 'password_reset_requested',
                        'message': 'For privacy, this page does not confirm account matching. '
                                   'If delivery succeeds for an eligible account, check its inbox.'})

    @app.post('/api/auth/password-reset/confirm')
    def confirm_password_reset():
        d = body()
        token = text_field(d, 'token', 20, 256)
        password = d.get('password')
        if not isinstance(password, str) or not 8 <= len(password) <= 128:
            raise ApiError(400, 'invalid_input')
        ip_key = sha(request.remote_addr or 'unknown')
        if not check_rate_limit(
                'reset_confirm', ip_key, PASSWORD_RESET_MAX_ATTEMPTS, PASSWORD_RESET_WINDOW, record_hit=True):
            raise ApiError(429, 'rate_limited')
        token_hash = sha(token)
        password_hash = hash_password(password)
        expired_or_missing = False
        with db.transaction() as conn:
            now_stamp = now_iso()
            conn.execute('DELETE FROM password_reset_tokens WHERE expires_at <= ?', (now_stamp,))
            reset = conn.execute('SELECT user_id, expires_at FROM password_reset_tokens WHERE token_hash = ?',
                                 (token_hash,)).fetchone()
            if not reset or reset['expires_at'] <= now_stamp:
                expired_or_missing = True
            else:
                conn.execute('UPDATE users SET password_hash = ? WHERE id = ?', (password_hash, reset['user_id']))
                conn.execute('DELETE FROM password_reset_tokens WHERE user_id = ?', (reset['user_id'],))
                conn.execute('DELETE FROM sessions WHERE user_id = ?', (reset['user_id'],))
        if expired_or_missing:
            raise ApiError(400, 'invalid_or_expired_reset_token')
        return jsonify({'ok': True})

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
        client_confidence = d.get('confidence')
        if source not in ('sign', 'typed'):
            raise ApiError(400, 'invalid_input')
        if client_confidence is not None and (isinstance(client_confidence, bool)
                or not isinstance(client_confidence, (int, float)) or not 0 <= client_confidence <= 1):
            raise ApiError(400, 'invalid_input')
        edited = d.get('wasEdited', False)
        if not isinstance(edited, bool):
            raise ApiError(400, 'invalid_input')
        uid = current_user()['id']
        with db.transaction() as conn:
            existing = conn.execute(
                'SELECT * FROM requests WHERE user_id = ? AND client_request_id = ?', (uid, client_id)).fetchone()
            if existing:
                return jsonify({'requestId': 'REQ-%04d' % existing['id'], 'receivedAt': existing['created_at'],
                                'status': existing['status']}), 200
            if source == 'sign':
                provenance = verify_recognition_provenance(d.get('recognitionProvenance'), uid, text)
                if provenance is None:
                    raise ApiError(400, 'recognition_provenance_required')
                if provenance['simulated']:
                    raise ApiError(409, 'simulated_recognition')
                if edited:
                    raise ApiError(400, 'edited_sign_text',
                                   'Edited recognition text must be submitted as typed input')
                consume_recognition_provenance(conn, provenance)
                conf = provenance['confidence']
            else:
                # Client confidence is never authoritative; typed/edited submissions have no model score.
                conf = None
            cur = conn.execute(
                """INSERT INTO requests (user_id, client_request_id, text, source, confidence, was_edited, created_at)
                   VALUES (?,?,?,?,?,?,?)""", (uid, client_id, text, source, conf, int(edited), now_iso()))
            created = conn.execute('SELECT * FROM requests WHERE id = ?', (cur.lastrowid,)).fetchone()
            response = {'requestId': 'REQ-%04d' % created['id'], 'receivedAt': created['created_at'],
                        'status': created['status']}
        return jsonify(response), 201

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
    @login_required('customer')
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
        prediction = recognizer.predict_frames(jpegs, lang)
        if not isinstance(prediction, dict) or not isinstance(prediction.get('text'), str):
            raise ApiError(500, 'recognition_failed')
        text = prediction['text'].strip()
        simulated = prediction.get('simulated') is not False  # fail closed if a recognizer omits provenance
        confidence = prediction.get('confidence')
        if (confidence is not None and (isinstance(confidence, bool)
                or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1)):
            confidence = None
        prediction.update({'text': text, 'simulated': simulated, 'confidence': confidence})
        prediction['recognitionProvenance'] = issue_recognition_provenance(
            current_user()['id'], text, simulated, confidence)
        return jsonify(prediction)   # frames are never stored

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
