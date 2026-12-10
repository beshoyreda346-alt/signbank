"""Run:  python -m unittest test_backend -v"""
import base64
import multiprocessing
import os
import tempfile
import unittest
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import db
import lexicon
import recognizer
import app as app_module
from app import create_app
from auth_utils import hash_password

JPEG = 'data:image/jpeg;base64,' + base64.b64encode(b'\xff\xd8\xff\xe0' + b'0' * 100).decode()


def _process_provenance_submit(db_path, secret, email, password, proof, text, client_id, barrier, results):
    try:
        os.environ['SIGNBANK_PROVENANCE_SECRET'] = secret
        from app import create_app as worker_create_app
        app = worker_create_app(db_path)
        client = app.test_client()
        login = client.post('/api/auth/signin', json={'email': email, 'password': password})
        if login.status_code != 200:
            results.put(('error', f'worker sign-in failed: {login.status_code}'))
            barrier.abort()
            return
        barrier.wait(timeout=20)
        response = client.post('/api/requests', json={
            'clientRequestId': client_id, 'text': text, 'source': 'sign', 'confidence': 0.93,
            'wasEdited': False, 'recognitionProvenance': proof})
        results.put((response.status_code, response.json))
    except BaseException as exc:
        results.put(('error', repr(exc)))
        try:
            barrier.abort()
        except BaseException:
            pass


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, 't.db')
        self.app = create_app(self.path)
        conn = db.connect(self.path)
        conn.execute("INSERT INTO users (email, full_name, password_hash, role, created_at) VALUES (?,?,?,?,?)",
                     ('staff@x.com', 'Staff', hash_password('staffpass1'), 'staff', 'now'))
        conn.commit(); conn.close()
        self.c = self.app.test_client()          # customer browser
        self.s = self.app.test_client()          # staff browser

    def tearDown(self):
        self.tmp.cleanup()

    def signup(self, c=None, email='a@b.com'):
        return (c or self.c).post('/api/auth/signup', json={
            'fullName': 'Ali Test', 'email': email, 'phone': '01000000000', 'password': 'password1'})

    def staff_login(self):
        return self.s.post('/api/auth/signin', json={'email': 'staff@x.com', 'password': 'staffpass1'})

    def send(self, cid='client-id-0001', text='I want my balance.', **extra):
        d = {'clientRequestId': cid, 'text': text, 'source': 'typed', 'confidence': None, 'wasEdited': False}
        d.update(extra)
        return self.c.post('/api/requests', json=d)


class AuthTests(Base):
    def test_signup_sets_httponly_cookie_and_role_customer(self):
        r = self.signup()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.json['user']['role'], 'customer')
        self.assertIn('HttpOnly', r.headers['Set-Cookie'])
        self.assertIn('SameSite=Lax', r.headers['Set-Cookie'])
        self.assertEqual(self.c.get('/api/auth/me').status_code, 200)

    def test_password_is_hashed_not_stored(self):
        self.signup()
        row = db.connect(self.path).execute('SELECT password_hash FROM users WHERE email=?', ('a@b.com',)).fetchone()
        self.assertTrue(row[0].startswith('scrypt$'))
        self.assertNotIn('password1', row[0])

    def test_duplicate_email_and_bad_input(self):
        self.signup()
        self.assertEqual(self.signup(self.app.test_client()).status_code, 409)
        r = self.c.post('/api/auth/signup', json={'fullName': 'A', 'email': 'bad', 'phone': '1', 'password': 'x'})
        self.assertEqual((r.status_code, r.json['code']), (400, 'invalid_input'))

    def test_signin_wrong_password_and_rate_limit(self):
        self.signup()
        other = self.app.test_client()
        for _ in range(5):
            r = other.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'wrongpass1'})
            self.assertEqual(r.json['code'], 'invalid_credentials')
        r = other.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'})
        self.assertEqual(r.status_code, 429)

    def test_signout_kills_session(self):
        self.signup()
        self.c.post('/api/auth/signout', json={})
        self.assertEqual(self.c.get('/api/auth/me').status_code, 401)

    def test_non_json_post_rejected(self):
        r = self.c.post('/api/auth/signin', data='email=a', content_type='application/x-www-form-urlencoded')
        self.assertEqual(r.status_code, 415)

    def test_same_origin_accepted_and_cross_origin_rejected_for_state_changing_api(self):
        same_origin = self.c.post(
            '/api/auth/signup',
            headers={'Origin': 'http://localhost'},
            json={'fullName': 'Ali Test', 'email': 'a@b.com', 'phone': '01000000000', 'password': 'password1'})
        self.assertEqual(same_origin.status_code, 201)

        for bad_origin in (
            'https://evil.example',
            'http://localhost:9999',
            'null',
            'http://[::1',
            'http://[2001:db8::1',
            'http://::1]',
            'http://[::1]extra',
            'http://[]',
            'http://localhost:abc',
            'http://localhost:99999',
            'http://localhost:-1',
            'http://localhost:',
            'ftp://localhost',
            'javascript://localhost',
            'http://',
            '://localhost',
            'http:///path',
        ):
            blocked = self.c.post(
                '/api/requests',
                headers={'Origin': bad_origin},
                json={'clientRequestId': 'csrf-blocked-0001', 'text': 'Blocked', 'source': 'typed'})
            self.assertEqual((blocked.status_code, blocked.json['code']), (403, 'forbidden'), bad_origin)

        allowed_post = self.c.post(
            '/api/requests',
            headers={'Origin': 'http://localhost'},
            json={'clientRequestId': 'csrf-allowed-0001', 'text': 'Allowed', 'source': 'typed'})
        self.assertEqual(allowed_post.status_code, 201)

        allowed_ipv6 = self.c.post(
            '/api/auth/signin',
            base_url='http://[::1]:5000',
            headers={'Origin': 'http://[::1]:5000'},
            json={'email': 'a@b.com', 'password': 'password1'})
        self.assertEqual(allowed_ipv6.status_code, 200)

        no_origin = self.c.post(
            '/api/requests',
            json={'clientRequestId': 'csrf-no-origin-01', 'text': 'Allowed without Origin', 'source': 'typed'})
        self.assertEqual(no_origin.status_code, 201)

    def test_signin_rotates_and_revokes_previous_session_cookie_only(self):
        first = self.signup()
        first_token = first.headers['Set-Cookie'].split('sb_session=', 1)[1].split(';', 1)[0]
        other_browser = self.app.test_client()
        other_login = other_browser.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'})
        other_token = other_login.headers['Set-Cookie'].split('sb_session=', 1)[1].split(';', 1)[0]

        relogin = self.c.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'})
        self.assertEqual(relogin.status_code, 200)
        rotated_token = relogin.headers['Set-Cookie'].split('sb_session=', 1)[1].split(';', 1)[0]
        self.assertNotEqual(first_token, rotated_token)

        conn = db.connect(self.path)
        hashes = {row['token_hash'] for row in conn.execute('SELECT token_hash FROM sessions').fetchall()}
        conn.close()
        self.assertNotIn(app_module.sha(first_token), hashes)
        self.assertIn(app_module.sha(rotated_token), hashes)
        self.assertIn(app_module.sha(other_token), hashes)

    def test_forwarded_proto_trusted_only_behind_configured_proxy(self):
        untrusted = self.c.post(
            '/api/auth/signup',
            headers={'X-Forwarded-Proto': 'https'},
            json={'fullName': 'Ali Test', 'email': 'a@b.com', 'phone': '01000000000', 'password': 'password1'})
        self.assertEqual(untrusted.status_code, 201)
        self.assertNotIn('Secure', untrusted.headers['Set-Cookie'])

        secret = 'proxy-configured-provenance-secret-012345'
        with tempfile.TemporaryDirectory() as d, patch.dict(
                os.environ, {'SIGNBANK_BEHIND_PROXY': '1', 'SIGNBANK_PROVENANCE_SECRET': secret}, clear=False):
            proxied_client = create_app(os.path.join(d, 'proxy.db')).test_client()
            trusted = proxied_client.post(
                '/api/auth/signup',
                headers={'X-Forwarded-Proto': 'https'},
                json={'fullName': 'Ali Test', 'email': 'p@b.com', 'phone': '01000000000', 'password': 'password1'})
        self.assertEqual(trusted.status_code, 201)
        self.assertIn('Secure', trusted.headers['Set-Cookie'])

    def test_rate_limit_store_prunes_and_bounds_keys(self):
        base_time = 20_000.0
        with patch.object(app_module, 'MAX_RATE_LIMIT_KEYS', 3), patch('app.time.time', return_value=base_time):
            for idx in range(3):
                r = self.c.post('/api/auth/signin', json={'email': f'u{idx}@b.com', 'password': 'wrongpass1'})
                self.assertEqual(r.status_code, 401)
            for idx in range(3, 5):
                r = self.c.post('/api/auth/signin', json={'email': f'u{idx}@b.com', 'password': 'wrongpass1'})
                self.assertEqual((r.status_code, r.json['code']), (429, 'rate_limited'))
            for _ in range(4):
                r = self.c.post('/api/auth/signin', json={'email': 'u2@b.com', 'password': 'wrongpass1'})
                self.assertEqual(r.status_code, 401)
            limited = self.c.post('/api/auth/signin', json={'email': 'u2@b.com', 'password': 'wrongpass1'})
            self.assertEqual(limited.status_code, 429)

            conn = db.connect(self.path)
            distinct_subjects = conn.execute(
                "SELECT COUNT(DISTINCT subject) FROM rate_limit_events WHERE scope = 'signin'").fetchone()[0]
            conn.close()
            self.assertEqual(distinct_subjects, 3)

        with patch.object(app_module, 'MAX_RATE_LIMIT_KEYS', 3), patch(
                'app.time.time', return_value=base_time + app_module.FAIL_WINDOW + 1):
            recovered = self.c.post('/api/auth/signin', json={'email': 'u3@b.com', 'password': 'wrongpass1'})
            self.assertEqual(recovered.status_code, 401)

    def test_capacity_exhaustion_cannot_evict_active_rate_limit_protection(self):
        self.signup()
        with patch.object(app_module, 'MAX_RATE_LIMIT_KEYS', 3):
            # Lock out a@b.com completely (5 failures).
            for _ in range(5):
                r = self.c.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'wrongpass1'})
                self.assertEqual(r.status_code, 401)
            self.assertEqual(
                self.c.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'}).status_code,
                429)

            # Fill the remaining 2 subject slots with partial failures.
            for _ in range(2):
                self.assertEqual(
                    self.c.post('/api/auth/signin', json={'email': 'u1@b.com', 'password': 'wrongpass1'}).status_code,
                    401)
            self.assertEqual(
                self.c.post('/api/auth/signin', json={'email': 'u2@b.com', 'password': 'wrongpass1'}).status_code,
                401)

            # Attacker floods with new subjects attempting to evict a@b.com or u1@b.com.
            for idx in range(3, 10):
                flood = self.c.post('/api/auth/signin', json={'email': f'u{idx}@b.com', 'password': 'wrongpass1'})
                self.assertEqual((flood.status_code, flood.json['code']), (429, 'rate_limited'))

            # Active lockout on a@b.com must remain intact.
            still_locked = self.c.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'})
            self.assertEqual((still_locked.status_code, still_locked.json['code']), (429, 'rate_limited'))

            # Partial failure count on u1@b.com (2 prior failures) must also remain intact.
            for _ in range(3):
                self.assertEqual(
                    self.c.post('/api/auth/signin', json={'email': 'u1@b.com', 'password': 'wrongpass1'}).status_code,
                    401)
            u1_locked = self.c.post('/api/auth/signin', json={'email': 'u1@b.com', 'password': 'wrongpass1'})
            self.assertEqual((u1_locked.status_code, u1_locked.json['code']), (429, 'rate_limited'))

    def test_shared_rate_limits_across_independent_app_instances_and_expiration(self):
        self.signup()
        first_client = create_app(self.path).test_client()
        second_client = create_app(self.path).test_client()

        base_time = 10_000.0
        with patch('app.time.time', return_value=base_time):
            for _ in range(3):
                r = first_client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'wrongpass1'})
                self.assertEqual(r.status_code, 401)
            for _ in range(2):
                r = second_client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'wrongpass1'})
                self.assertEqual(r.status_code, 401)
            blocked_first = first_client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'})
            blocked_second = second_client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'})
            self.assertEqual((blocked_first.status_code, blocked_first.json['code']), (429, 'rate_limited'))
            self.assertEqual((blocked_second.status_code, blocked_second.json['code']), (429, 'rate_limited'))

        with patch('app.time.time', return_value=base_time + app_module.FAIL_WINDOW + 1):
            recovered = first_client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'})
            self.assertEqual(recovered.status_code, 200)
        conn = db.connect(self.path)
        active = conn.execute("SELECT COUNT(*) FROM rate_limit_events WHERE scope = 'signin'").fetchone()[0]
        conn.close()
        self.assertEqual(active, 0)

    def test_concurrent_rate_limit_updates_are_atomic(self):
        self.signup()
        barrier = Barrier(8)

        def attempt_signin(_idx):
            client = create_app(self.path).test_client()
            barrier.wait(timeout=10)
            resp = client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'wrongpass1'})
            return resp.status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(attempt_signin, range(8)))
        self.assertEqual(statuses.count(401), 5)
        self.assertEqual(statuses.count(429), 3)

    def test_signin_final_check_and_clear_are_atomic_against_concurrent_lockout(self):
        self.signup()
        first_client = create_app(self.path).test_client()
        second_client = create_app(self.path).test_client()

        # Record 4 failures (one short of MAX_FAILS = 5).
        for _ in range(4):
            r = first_client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'wrongpass1'})
            self.assertEqual((r.status_code, r.json['code']), (401, 'invalid_credentials'))

        valid_entered_verify = Event()
        fifth_failure_recorded = Event()
        real_verify = app_module.verify_password

        def synchronized_verify(password, stored_hash):
            result = real_verify(password, stored_hash)
            if password == 'password1':
                valid_entered_verify.set()
                self.assertTrue(fifth_failure_recorded.wait(timeout=10))
            return result

        with patch('app.verify_password', side_effect=synchronized_verify):
            with ThreadPoolExecutor(max_workers=1) as pool:
                valid_future = pool.submit(
                    first_client.post,
                    '/api/auth/signin',
                    json={'email': 'a@b.com', 'password': 'password1'})
                self.assertTrue(valid_entered_verify.wait(timeout=10))
                fifth_fail = second_client.post(
                    '/api/auth/signin',
                    json={'email': 'a@b.com', 'password': 'wrongpass1'})
                self.assertEqual((fifth_fail.status_code, fifth_fail.json['code']), (401, 'invalid_credentials'))
                fifth_failure_recorded.set()
                valid_resp = valid_future.result(timeout=10)

        self.assertEqual((valid_resp.status_code, valid_resp.json['code']), (429, 'rate_limited'))
        self.assertNotIn('Set-Cookie', valid_resp.headers)
        conn = db.connect(self.path)
        active = conn.execute("SELECT COUNT(*) FROM rate_limit_events WHERE scope = 'signin'").fetchone()[0]
        conn.close()
        self.assertEqual(active, 5)
        still_locked = second_client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'})
        self.assertEqual((still_locked.status_code, still_locked.json['code']), (429, 'rate_limited'))

        # Also verify that when beneath MAX_FAILS, the post-verify eligibility check and clear
        # execute inside a single BEGIN IMMEDIATE transaction (no gap between check and delete).
        conn = db.connect(self.path)
        conn.execute("DELETE FROM rate_limit_events WHERE scope = 'signin'")
        conn.commit()
        conn.close()
        for _ in range(4):
            r = first_client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'wrongpass1'})
            self.assertEqual(r.status_code, 401)

        post_verify_phase = False
        post_verify_transactions = 0
        real_transaction = db.transaction

        def counting_verify(password, stored_hash):
            nonlocal post_verify_phase
            res = real_verify(password, stored_hash)
            post_verify_phase = True
            return res

        def counting_transaction():
            nonlocal post_verify_transactions
            if post_verify_phase:
                post_verify_transactions += 1
            return real_transaction()

        with patch('app.verify_password', side_effect=counting_verify), \
                patch('app.db.transaction', side_effect=counting_transaction):
            ok_resp = first_client.post('/api/auth/signin', json={'email': 'a@b.com', 'password': 'password1'})
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(post_verify_transactions, 1)
        conn = db.connect(self.path)
        remaining = conn.execute("SELECT COUNT(*) FROM rate_limit_events WHERE scope = 'signin'").fetchone()[0]
        conn.close()
        self.assertEqual(remaining, 0)


class PortalLoginTests(Base):
    def test_portal_role_is_checked_before_a_session_is_created(self):
        self.signup()
        wrong_customer_portal = self.app.test_client()
        response = wrong_customer_portal.post('/api/auth/signin', json={
            'email': 'a@b.com', 'password': 'password1', 'portal': 'staff'})
        self.assertEqual((response.status_code, response.json['code']), (403, 'wrong_login_portal'))
        self.assertEqual(wrong_customer_portal.get('/api/auth/me').status_code, 401)

        wrong_staff_portal = self.app.test_client()
        response = wrong_staff_portal.post('/api/auth/signin', json={
            'email': 'staff@x.com', 'password': 'staffpass1', 'portal': 'customer'})
        self.assertEqual((response.status_code, response.json['code']), (403, 'wrong_login_portal'))
        self.assertEqual(wrong_staff_portal.get('/api/auth/me').status_code, 401)

        customer = self.app.test_client()
        staff = self.app.test_client()
        self.assertEqual(customer.post('/api/auth/signin', json={
            'email': 'a@b.com', 'password': 'password1', 'portal': 'customer'}).status_code, 200)
        self.assertEqual(staff.post('/api/auth/signin', json={
            'email': 'staff@x.com', 'password': 'staffpass1', 'portal': 'staff'}).status_code, 200)
        self.assertEqual(customer.get('/api/requests').status_code, 403)
        self.assertEqual(staff.get('/api/requests/mine').status_code, 403)
        self.assertEqual(staff.post('/api/requests', json={
            'clientRequestId': 'staff-request-0001', 'text': 'No customer access.', 'source': 'typed'}).status_code, 403)
        self.assertEqual(staff.post('/api/recognize', json={'image': JPEG, 'lang': 'ar'}).status_code, 403)

    def test_invalid_portal_is_rejected(self):
        response = self.c.post('/api/auth/signin', json={
            'email': 'staff@x.com', 'password': 'staffpass1', 'portal': 'admin'})
        self.assertEqual((response.status_code, response.json['code']), (400, 'invalid_input'))


class PasswordRecoveryTests(Base):
    MAIL_ENV = {
        'SIGNBANK_SMTP_HOST': 'mail.test.invalid',
        'SIGNBANK_SMTP_FROM': 'no-reply@signbank.test',
        'SIGNBANK_PUBLIC_URL': 'https://signbank.test',
    }

    def request_reset(self, email):
        return self.c.post('/api/auth/password-reset/request', json={'email': email})

    def test_recovery_is_disabled_without_mail_configuration_and_does_not_claim_success(self):
        self.signup()
        with patch.dict(os.environ, {
            'SIGNBANK_SMTP_HOST': '', 'SIGNBANK_SMTP_FROM': '', 'SIGNBANK_PUBLIC_URL': ''}, clear=False):
            known = self.request_reset('a@b.com')
            unknown = self.request_reset('nobody@b.com')
        for response in (known, unknown):
            self.assertEqual((response.status_code, response.json['code']),
                             (503, 'password_recovery_unavailable'))
            self.assertNotIn('success', response.get_data(as_text=True).lower())

    def test_request_response_does_not_enumerate_and_token_is_hashed_single_use(self):
        self.signup()
        mailed = []
        with patch.dict(os.environ, self.MAIL_ENV, clear=False), patch(
                'app.send_password_reset_email', side_effect=lambda email, link: mailed.append((email, link))):
            known = self.request_reset('a@b.com')
            unknown = self.request_reset('nobody@b.com')
        self.assertEqual(known.status_code, 200)
        self.assertEqual(known.json, unknown.json)
        self.assertEqual(len(mailed), 1)
        raw_token = parse_qs(urlsplit(mailed[0][1]).fragment)['reset'][0]
        row = db.connect(self.path).execute(
            'SELECT token_hash, expires_at FROM password_reset_tokens').fetchone()
        self.assertIsNotNone(row)
        self.assertNotEqual(row['token_hash'], raw_token)
        self.assertEqual(row['token_hash'], app_module.sha(raw_token))
        self.assertNotIn(raw_token, known.get_data(as_text=True))
        ttl_seconds = (datetime.fromisoformat(row['expires_at']) - datetime.now(timezone.utc)).total_seconds()
        self.assertGreater(ttl_seconds, 29 * 60)
        self.assertLessEqual(ttl_seconds, 30 * 60)

        reset = self.c.post('/api/auth/password-reset/confirm', json={
            'token': raw_token, 'password': 'new-password-2'})
        self.assertEqual(reset.status_code, 200)
        self.assertEqual(self.c.get('/api/auth/me').status_code, 401)  # reset revokes old sessions
        reused = self.c.post('/api/auth/password-reset/confirm', json={
            'token': raw_token, 'password': 'new-password-3'})
        self.assertEqual((reused.status_code, reused.json['code']), (400, 'invalid_or_expired_reset_token'))
        self.assertEqual(self.c.post('/api/auth/signin', json={
            'email': 'a@b.com', 'password': 'password1'}).status_code, 401)
        self.assertEqual(self.c.post('/api/auth/signin', json={
            'email': 'a@b.com', 'password': 'new-password-2'}).status_code, 200)

    def test_expired_reset_token_is_rejected(self):
        self.signup()
        mailed = []
        with patch.dict(os.environ, self.MAIL_ENV, clear=False), patch(
                'app.send_password_reset_email', side_effect=lambda email, link: mailed.append(link)):
            self.request_reset('a@b.com')
        raw_token = parse_qs(urlsplit(mailed[0]).fragment)['reset'][0]
        conn = db.connect(self.path)
        conn.execute('UPDATE password_reset_tokens SET expires_at = ?', ('2000-01-01T00:00:00+00:00',))
        conn.commit(); conn.close()
        response = self.c.post('/api/auth/password-reset/confirm', json={
            'token': raw_token, 'password': 'new-password-2'})
        self.assertEqual((response.status_code, response.json['code']), (400, 'invalid_or_expired_reset_token'))
        conn = db.connect(self.path)
        remaining = conn.execute('SELECT COUNT(*) FROM password_reset_tokens').fetchone()[0]
        conn.close()
        self.assertEqual(remaining, 0)

    def test_mail_failure_does_not_leave_a_token_or_claim_success(self):
        self.signup()
        attempted_links = []

        def failing_mailer(_email, link):
            attempted_links.append(link)
            raise RuntimeError(f'mail offline for {link}')

        with patch.dict(os.environ, self.MAIL_ENV, clear=False), patch(
                'app.send_password_reset_email', side_effect=failing_mailer), self.assertLogs(
                self.app.logger, level='WARNING') as captured_logs:
            response = self.request_reset('a@b.com')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('success', response.get_data(as_text=True).lower())
        self.assertEqual(len(attempted_links), 1)
        raw_token = parse_qs(urlsplit(attempted_links[0]).fragment)['reset'][0]
        self.assertNotIn(raw_token, response.get_data(as_text=True))
        for log_line in captured_logs.output:
            self.assertNotIn(raw_token, log_line)
            self.assertNotIn(app_module.sha(raw_token), log_line)
            self.assertNotIn('a@b.com', log_line)
        count = db.connect(self.path).execute('SELECT COUNT(*) FROM password_reset_tokens').fetchone()[0]
        self.assertEqual(count, 0)

    def test_smtp_sender_uses_starttls_and_sends_the_reset_link(self):
        class FakeSMTP:
            def __init__(self):
                self.started_tls = False
                self.logged_in = False
                self.message = None
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def ehlo(self): pass
            def starttls(self, context=None): self.started_tls = context is not None
            def login(self, _username, _password): self.logged_in = True
            def send_message(self, message): self.message = message

        smtp = FakeSMTP()
        env = {**self.MAIL_ENV, 'SIGNBANK_SMTP_PORT': '587',
               'SIGNBANK_SMTP_USERNAME': 'mailer', 'SIGNBANK_SMTP_PASSWORD': 'mail-secret'}
        with patch.dict(os.environ, env, clear=False), patch('app.smtplib.SMTP', return_value=smtp):
            app_module.send_password_reset_email('person@example.test', 'https://signbank.test/?reset=opaque-token')
        self.assertTrue(smtp.started_tls)
        self.assertTrue(smtp.logged_in)
        self.assertEqual(smtp.message['To'], 'person@example.test')
        self.assertIn('opaque-token', smtp.message.get_content())

    def test_public_reset_url_requires_https_outside_local_development(self):
        with patch.dict(os.environ, {**self.MAIL_ENV, 'SIGNBANK_PUBLIC_URL': 'http://example.test'}, clear=False):
            self.assertIsNone(app_module.password_reset_configuration())
        with patch.dict(os.environ, {**self.MAIL_ENV, 'SIGNBANK_PUBLIC_URL': 'http://localhost:5000'}, clear=False):
            self.assertEqual(app_module.password_reset_configuration(), 'http://localhost:5000')
        with patch.dict(os.environ, {**self.MAIL_ENV, 'SIGNBANK_PUBLIC_URL': 'ftp://localhost'}, clear=False):
            self.assertIsNone(app_module.password_reset_configuration())

    def test_invalid_reset_token_guesses_are_rate_limited(self):
        with patch.object(app_module, 'MAX_RATE_LIMIT_KEYS', 2):
            for attempt in range(3):
                response = self.c.post(
                    '/api/auth/password-reset/confirm',
                    environ_base={'REMOTE_ADDR': '203.0.113.10'},
                    json={'token': 'x' * 43, 'password': f'valid-password-{attempt}'})
                self.assertEqual((response.status_code, response.json['code']),
                                 (400, 'invalid_or_expired_reset_token'))
            limited = self.c.post(
                '/api/auth/password-reset/confirm',
                environ_base={'REMOTE_ADDR': '203.0.113.10'},
                json={'token': 'y' * 43, 'password': 'valid-password-3'})
            self.assertEqual((limited.status_code, limited.json['code']), (429, 'rate_limited'))

            # Second IP consumes the second key slot; third IP is rejected without evicting the first IP.
            second_ip = self.c.post(
                '/api/auth/password-reset/confirm',
                environ_base={'REMOTE_ADDR': '203.0.113.11'},
                json={'token': 'x' * 43, 'password': 'valid-password-4'})
            self.assertEqual((second_ip.status_code, second_ip.json['code']),
                             (400, 'invalid_or_expired_reset_token'))
            third_ip = self.c.post(
                '/api/auth/password-reset/confirm',
                environ_base={'REMOTE_ADDR': '203.0.113.12'},
                json={'token': 'x' * 43, 'password': 'valid-password-5'})
            self.assertEqual((third_ip.status_code, third_ip.json['code']), (429, 'rate_limited'))
            still_limited = self.c.post(
                '/api/auth/password-reset/confirm',
                environ_base={'REMOTE_ADDR': '203.0.113.10'},
                json={'token': 'z' * 43, 'password': 'valid-password-6'})
            self.assertEqual((still_limited.status_code, still_limited.json['code']), (429, 'rate_limited'))

    def test_unknown_account_reset_executes_token_generation_and_db_cleanup_without_creating_token(self):
        self.signup()
        conn = db.connect(self.path)
        user_id = conn.execute('SELECT id FROM users WHERE email = ?', ('a@b.com',)).fetchone()['id']
        conn.execute('INSERT INTO password_reset_tokens (token_hash, user_id, expires_at) VALUES (?,?,?)',
                     (app_module.sha('expired-seed-token'), user_id, '2000-01-01T00:00:00+00:00'))
        conn.commit()
        conn.close()

        mailed = []
        with patch.dict(os.environ, self.MAIL_ENV, clear=False), \
                patch('app.send_password_reset_email', side_effect=lambda email, link: mailed.append((email, link))), \
                patch('app.secrets.token_urlsafe', wraps=app_module.secrets.token_urlsafe) as token_spy:
            unknown = self.request_reset('nobody@b.com')
            known = self.request_reset('a@b.com')

        self.assertEqual((unknown.status_code, known.status_code), (200, 200))
        self.assertEqual(unknown.json, known.json)
        self.assertGreaterEqual(token_spy.call_count, 2)  # generated for both unknown and known requests
        self.assertEqual(len(mailed), 1)
        self.assertEqual(mailed[0][0], 'a@b.com')

        conn = db.connect(self.path)
        rows = conn.execute('SELECT token_hash, user_id FROM password_reset_tokens').fetchall()
        conn.close()
        self.assertEqual(len(rows), 1)  # expired seed token was pruned during the unknown-account transaction
        self.assertNotEqual(rows[0]['token_hash'], app_module.sha('expired-seed-token'))

    def test_reset_rate_limits_are_shared_across_instances_and_atomic_under_concurrency(self):
        first_client = create_app(self.path).test_client()
        second_client = create_app(self.path).test_client()
        barrier = Barrier(6)

        with patch.dict(os.environ, self.MAIL_ENV, clear=False), \
                patch('app.send_password_reset_email', return_value=None):
            def request_from_worker(idx):
                client = first_client if idx % 2 == 0 else second_client
                barrier.wait(timeout=10)
                resp = client.post('/api/auth/password-reset/request', json={'email': f'u{idx}@b.com'})
                return resp.status_code

            with ThreadPoolExecutor(max_workers=6) as pool:
                statuses = list(pool.map(request_from_worker, range(6)))
            self.assertEqual(statuses.count(200), 3)
            self.assertEqual(statuses.count(429), 3)


class RequestTests(Base):
    def test_requires_login_and_customer_role(self):
        self.assertEqual(self.send().status_code, 401)
        self.staff_login()
        r = self.s.post('/api/requests', json={'clientRequestId': 'client-id-0001', 'text': 'x', 'source': 'sign'})
        self.assertEqual(r.status_code, 403)

    def test_sign_submission_cannot_claim_real_model_without_server_provenance(self):
        self.signup()
        payload = {'clientRequestId': 'direct-sign-0001', 'text': 'I want my balance.',
                   'source': 'sign', 'confidence': 0.99, 'wasEdited': False,
                   'simulated': False}  # a client flag is not proof
        response = self.c.post('/api/requests', json=payload)
        self.assertEqual((response.status_code, response.json['code']), (400, 'recognition_provenance_required'))

    def test_backend_rejects_signed_mock_recognition_even_if_client_claims_it_is_real(self):
        self.signup()
        recognized = self.c.post('/api/recognize', json={'frames': [JPEG] * 12, 'lang': 'en'})
        self.assertEqual(recognized.status_code, 200)
        self.assertTrue(recognized.json['simulated'])
        payload = {'clientRequestId': 'mock-sign-00001', 'text': recognized.json['text'],
                   'source': 'sign', 'confidence': 0.99, 'wasEdited': True,
                   'simulated': False, 'recognitionProvenance': recognized.json['recognitionProvenance']}
        response = self.c.post('/api/requests', json=payload)
        self.assertEqual((response.status_code, response.json['code']), (409, 'simulated_recognition'))

    def test_typed_and_customer_edited_text_remain_submittable(self):
        self.signup()
        self.assertEqual(self.send(cid='typed-request-01', text='Typed request.').status_code, 201)
        edited = self.send(cid='edited-request-01', text='Corrected request.', wasEdited=True, confidence=0.9)
        self.assertEqual(edited.status_code, 201)
        items = self.c.get('/api/requests/mine').json['items']
        corrected = next(item for item in items if item['text'] == 'Corrected request.')
        self.assertTrue(corrected['wasEdited'])
        self.assertIsNone(corrected['confidence'])  # typed confidence cannot be client-forged

    def test_send_is_idempotent(self):
        self.signup()
        first, second = self.send(), self.send()
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(first.json['requestId'], second.json['requestId'])
        self.assertEqual(len(self.c.get('/api/requests/mine').json['items']), 1)

    def test_validation(self):
        self.signup()
        for bad in [{'text': ''}, {'text': 'x' * 501}, {'source': 'voice'}, {'confidence': 2},
                    {'confidence': True}, {'wasEdited': 'yes'}, {'cid': 'short'}]:
            payload = dict(clientRequestId='client-id-0002', text='ok', source='sign', confidence=0.5, wasEdited=False)
            payload.update(bad)
            if 'cid' in bad:
                payload['clientRequestId'] = payload.pop('cid')
            r = self.c.post('/api/requests', json=payload)
            self.assertEqual(r.status_code, 400, bad)

    def test_sql_injection_text_is_stored_as_plain_text(self):
        self.signup()
        evil = "x'); DROP TABLE users;--"
        self.assertEqual(self.send(text=evil).status_code, 201)
        self.assertEqual(self.c.get('/api/requests/mine').json['items'][0]['text'], evil)
        self.assertEqual(self.c.get('/api/auth/me').status_code, 200)

    def test_customers_cannot_see_each_others_requests_or_staff_list(self):
        self.signup()
        self.send()
        other = self.app.test_client()
        self.signup(other, 'c@d.com')
        self.assertEqual(other.get('/api/requests/mine').json['items'], [])
        self.assertEqual(other.get('/api/requests').status_code, 403)


class StaffFlowTests(Base):
    def test_full_flow_staff_replies_customer_sees_it(self):
        self.signup()
        self.send()
        self.staff_login()
        items = self.s.get('/api/requests?status=new').json['items']
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['customerName'], 'Ali Test')
        self.assertNotIn('email', items[0])
        rid = items[0]['id']
        self.assertEqual(self.s.post(f'/api/requests/{rid}/reply', json={'text': 'Your balance is ready.'}).status_code, 200)
        self.assertEqual(self.s.post(f'/api/requests/{rid}/reply', json={'text': 'again'}).status_code, 409)
        mine = self.c.get('/api/requests/mine').json['items'][0]
        self.assertEqual((mine['status'], mine['replyText']), ('answered', 'Your balance is ready.'))
        self.assertEqual(self.s.get('/api/requests?status=new').json['items'], [])
        self.assertEqual(self.s.post('/api/requests/999/reply', json={'text': 'x'}).status_code, 404)

    def test_customer_cannot_reply(self):
        self.signup()
        self.send()
        r = self.c.post('/api/requests/1/reply', json={'text': 'hacked'})
        self.assertEqual(r.status_code, 403)


class RecognizeTests(Base):
    def test_needs_login_and_valid_jpeg(self):
        self.assertEqual(self.c.post('/api/recognize', json={'image': JPEG, 'lang': 'ar'}).status_code, 401)
        self.signup()
        r = self.c.post('/api/recognize', json={'image': JPEG, 'lang': 'ar'})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json['simulated'])
        self.assertIn('text', r.json)
        self.assertIsInstance(r.json['recognitionProvenance'], str)
        bad = base64.b64encode(b'not a jpeg').decode()
        self.assertEqual(self.c.post('/api/recognize', json={'image': bad, 'lang': 'ar'}).status_code, 400)
        self.assertEqual(self.c.post('/api/recognize', json={'image': '!!!', 'lang': 'ar'}).status_code, 400)
        self.assertEqual(self.c.post('/api/recognize', json={'image': JPEG, 'lang': 'fr'}).status_code, 400)


class ProvenanceRecognizer:
    """A deterministic non-simulated recognizer for API provenance contract tests."""
    def predict_frames(self, _jpegs, _lang):
        return {'text': 'I want to check my balance.', 'confidence': 0.93, 'simulated': False}


class RealProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, 'provenance.db')
        with patch('app.load_recognizer', return_value=ProvenanceRecognizer()):
            self.app = create_app(self.path)
        self.c = self.app.test_client()
        self.c.post('/api/auth/signup', json={
            'fullName': 'Ali Test', 'email': 'model@b.com', 'phone': '01000000000', 'password': 'password1'})

    def tearDown(self):
        self.tmp.cleanup()

    def test_signed_real_model_provenance_is_bound_to_user_text_and_confidence(self):
        recognized = self.c.post('/api/recognize', json={'frames': [JPEG] * 12, 'lang': 'en'})
        self.assertEqual(recognized.status_code, 200)
        self.assertFalse(recognized.json['simulated'])
        proof = recognized.json['recognitionProvenance']
        self.assertIsInstance(proof, str)

        encoded, signature = proof.split('.', 1)
        tampered_signature = ('A' if signature[0] != 'A' else 'B') + signature[1:]
        tampered = self.c.post('/api/requests', json={
            'clientRequestId': 'tampered-token-01', 'text': recognized.json['text'], 'source': 'sign',
            'confidence': 0.93, 'wasEdited': False, 'recognitionProvenance': encoded + '.' + tampered_signature})
        self.assertEqual((tampered.status_code, tampered.json['code']),
                         (400, 'recognition_provenance_required'))

        changed_text = self.c.post('/api/requests', json={
            'clientRequestId': 'changed-text-001', 'text': 'Different request.', 'source': 'sign',
            'confidence': 0.99, 'wasEdited': False, 'recognitionProvenance': proof})
        self.assertEqual((changed_text.status_code, changed_text.json['code']),
                         (400, 'recognition_provenance_required'))

        other = self.app.test_client()
        other.post('/api/auth/signup', json={
            'fullName': 'Other Customer', 'email': 'other@b.com', 'phone': '01000000001', 'password': 'password1'})
        cross_user = other.post('/api/requests', json={
            'clientRequestId': 'cross-user-req-01', 'text': recognized.json['text'], 'source': 'sign',
            'confidence': 0.93, 'wasEdited': False, 'recognitionProvenance': proof})
        self.assertEqual((cross_user.status_code, cross_user.json['code']),
                         (400, 'recognition_provenance_required'))

        accepted = self.c.post('/api/requests', json={
            'clientRequestId': 'real-model-req-01', 'text': recognized.json['text'], 'source': 'sign',
            'confidence': 0.01, 'wasEdited': False, 'recognitionProvenance': proof})
        self.assertEqual(accepted.status_code, 201)
        stored = self.c.get('/api/requests/mine').json['items'][0]
        self.assertEqual(stored['confidence'], 0.93)  # stored from the server-signed claim, not the client
        same_key_retry = self.c.post('/api/requests', json={
            'clientRequestId': 'real-model-req-01', 'text': recognized.json['text'], 'source': 'sign',
            'confidence': 0.93, 'wasEdited': False, 'recognitionProvenance': proof})
        self.assertEqual(same_key_retry.status_code, 200)
        self.assertEqual(same_key_retry.json['requestId'], accepted.json['requestId'])
        replay = self.c.post('/api/requests', json={
            'clientRequestId': 'real-model-replay-1', 'text': recognized.json['text'], 'source': 'sign',
            'confidence': 0.93, 'wasEdited': False, 'recognitionProvenance': proof})
        self.assertEqual((replay.status_code, replay.json['code']), (409, 'recognition_provenance_replayed'))

    def test_two_os_processes_share_provenance_and_one_request_wins(self):
        if 'fork' not in multiprocessing.get_all_start_methods():
            self.skipTest('OS does not provide fork-based multiprocessing in this test environment')
        existing = self.c.post('/api/requests', json={
            'clientRequestId': 'pre-process-request-1', 'text': 'Existing request remains.',
            'source': 'typed', 'confidence': None, 'wasEdited': False})
        self.assertEqual(existing.status_code, 201)

        secret = 'two-os-processes-shared-provenance-secret'
        with patch.dict(os.environ, {'SIGNBANK_PROVENANCE_SECRET': secret}), \
                patch('app.load_recognizer', return_value=ProvenanceRecognizer()):
            issuer_app = create_app(self.path)
        issuer = issuer_app.test_client()
        self.assertEqual(issuer.post('/api/auth/signin', json={
            'email': 'model@b.com', 'password': 'password1'}).status_code, 200)
        recognized = issuer.post('/api/recognize', json={'frames': [JPEG] * 12, 'lang': 'en'})
        self.assertEqual(recognized.status_code, 200)
        self.assertFalse(recognized.json['simulated'])
        proof = recognized.json['recognitionProvenance']

        context = multiprocessing.get_context('fork')
        barrier, results = context.Barrier(2), context.Queue()
        processes = [context.Process(
            target=_process_provenance_submit,
            args=(self.path, secret, 'model@b.com', 'password1', proof,
                  recognized.json['text'], client_id, barrier, results))
            for client_id in ('os-process-request-01', 'os-process-request-02')]
        try:
            for process in processes:
                process.start()
            outcomes = [results.get(timeout=30) for _ in processes]
            for process in processes:
                process.join(timeout=30)
                self.assertEqual(process.exitcode, 0)
        finally:
            for process in processes:
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=5)

        self.assertTrue(all(status != 'error' for status, _ in outcomes), outcomes)
        self.assertEqual(sorted(status for status, _ in outcomes), [201, 409])
        loser = next(body for status, body in outcomes if status == 409)
        self.assertEqual(loser['code'], 'recognition_provenance_replayed')

        conn = db.connect(self.path)
        requests = conn.execute('SELECT text FROM requests ORDER BY id').fetchall()
        conn.close()
        texts = [row['text'] for row in requests]
        self.assertEqual(texts.count(recognized.json['text']), 1)
        self.assertIn('Existing request remains.', texts)
        self.assertEqual(len(texts), 2)

    def test_nonce_and_request_rollback_together_when_request_insert_fails(self):
        recognized = self.c.post('/api/recognize', json={'frames': [JPEG] * 12, 'lang': 'en'})
        payload = {'clientRequestId': 'atomic-failure-req-1', 'text': recognized.json['text'],
                   'source': 'sign', 'confidence': 0.93, 'wasEdited': False,
                   'recognitionProvenance': recognized.json['recognitionProvenance']}
        conn = db.connect(self.path)
        conn.execute("""CREATE TRIGGER force_request_insert_failure BEFORE INSERT ON requests
                        BEGIN SELECT RAISE(ABORT, 'forced request insert failure'); END""")
        conn.commit()
        conn.close()

        with self.assertLogs('app', level='ERROR'):
            failed = self.c.post('/api/requests', json=payload)
        self.assertEqual(failed.status_code, 500)
        conn = db.connect(self.path)
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM recognition_provenance_uses').fetchone()[0], 0)
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM requests').fetchone()[0], 0)
        conn.execute('DROP TRIGGER force_request_insert_failure')
        conn.commit()
        conn.close()

        retry = self.c.post('/api/requests', json=payload)
        self.assertEqual(retry.status_code, 201)  # failed request did not burn its provenance nonce

    def test_concurrent_same_token_creates_at_most_one_request(self):
        recognized = self.c.post('/api/recognize', json={'frames': [JPEG] * 12, 'lang': 'en'})
        proof = recognized.json['recognitionProvenance']
        barrier = Barrier(2)

        def submit(client_id):
            client = self.app.test_client()
            signed_in = client.post('/api/auth/signin', json={
                'email': 'model@b.com', 'password': 'password1'})
            if signed_in.status_code != 200:
                return signed_in.status_code, signed_in.json
            barrier.wait(timeout=10)
            response = client.post('/api/requests', json={
                'clientRequestId': client_id, 'text': recognized.json['text'], 'source': 'sign',
                'confidence': 0.93, 'wasEdited': False, 'recognitionProvenance': proof})
            return response.status_code, response.json

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(submit, ('concurrent-sign-001', 'concurrent-sign-002')))
        self.assertEqual(sorted(status for status, _ in results), [201, 409])
        self.assertEqual(len(self.c.get('/api/requests/mine').json['items']), 1)

    def test_token_expiration_uses_server_clock(self):
        issued_at = 1_700_000_000
        with patch('app.time.time', return_value=issued_at):
            recognized = self.c.post('/api/recognize', json={'frames': [JPEG] * 12, 'lang': 'en'})
        proof = recognized.json['recognitionProvenance']
        with patch('app.time.time', return_value=issued_at + 601):
            expired = self.c.post('/api/requests', json={
                'clientRequestId': 'expired-model-req-1', 'text': recognized.json['text'], 'source': 'sign',
                'confidence': 0.93, 'wasEdited': False, 'recognitionProvenance': proof})
        self.assertEqual((expired.status_code, expired.json['code']), (400, 'recognition_provenance_required'))

    def test_same_secret_and_shared_database_support_multiple_workers(self):
        secret = 'shared-worker-test-secret-012345'
        with patch.dict(os.environ, {'SIGNBANK_PROVENANCE_SECRET': secret}), \
                patch('app.load_recognizer', return_value=ProvenanceRecognizer()):
            first_app = create_app(self.path)
            second_app = create_app(self.path)
        first = first_app.test_client()
        first.post('/api/auth/signup', json={
            'fullName': 'Worker Customer', 'email': 'worker@b.com', 'phone': '01000000002', 'password': 'password1'})
        recognized = first.post('/api/recognize', json={'frames': [JPEG] * 12, 'lang': 'en'})
        self.assertEqual(recognized.status_code, 200)
        second = second_app.test_client()
        second.post('/api/auth/signin', json={'email': 'worker@b.com', 'password': 'password1'})
        payload = {'clientRequestId': 'multi-worker-req-01', 'text': recognized.json['text'],
                   'source': 'sign', 'confidence': 0.01, 'wasEdited': False,
                   'recognitionProvenance': recognized.json['recognitionProvenance']}
        accepted = second.post('/api/requests', json=payload)
        self.assertEqual(accepted.status_code, 201)
        replay = first.post('/api/requests', json={**payload, 'clientRequestId': 'multi-worker-replay-1'})
        self.assertEqual((replay.status_code, replay.json['code']), (409, 'recognition_provenance_replayed'))


class SecretConfigTests(unittest.TestCase):
    def test_weak_secret_fails_startup_without_echoing_secret(self):
        secret = 'short-secret'
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {'SIGNBANK_PROVENANCE_SECRET': secret}):
            db_path = os.path.join(d, 'secret.db')
            with self.assertRaisesRegex(RuntimeError, 'at least 32 characters') as raised:
                create_app(db_path)
            self.assertFalse(os.path.exists(db_path))  # fail before opening/creating application data
        self.assertNotIn(secret, str(raised.exception))

    def test_proxy_or_model_or_blank_secret_requires_strong_provenance_secret(self):
        for env in (
            {'SIGNBANK_PROVENANCE_SECRET': '   '},
            {'SIGNBANK_BEHIND_PROXY': '1'},
            {'SIGNBANK_MODEL': 'weights.pt'},
        ):
            with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, env, clear=False):
                if 'SIGNBANK_PROVENANCE_SECRET' not in env:
                    os.environ.pop('SIGNBANK_PROVENANCE_SECRET', None)
                db_path = os.path.join(d, 'required.db')
                with self.assertRaisesRegex(RuntimeError, 'at least 32 characters'):
                    create_app(db_path)
                self.assertFalse(os.path.exists(db_path))

    def test_configured_secret_is_not_returned_to_client_or_logged(self):
        secret = 'api-secret-test-value-' + 'x' * 20
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {'SIGNBANK_PROVENANCE_SECRET': secret}):
            app = create_app(os.path.join(d, 'secret.db'))
            client = app.test_client()
            with self.assertNoLogs('app', level='DEBUG'):
                health = client.get('/api/health').get_data(as_text=True).strip()
                self.assertNotIn(secret, health)
                self.assertEqual(health, '{"ok":true}')
                client.post('/api/auth/signup', json={
                    'fullName': 'Secret Test', 'email': 'secret@b.com', 'phone': '01000000003', 'password': 'password1'})
                recognition = client.post('/api/recognize', json={'frames': [JPEG] * 12, 'lang': 'en'})
                self.assertEqual(recognition.status_code, 200)
                self.assertNotIn(secret, recognition.get_data(as_text=True))


class ProvenanceSchemaMigrationTests(unittest.TestCase):
    def test_existing_requests_survive_nonce_table_initialization(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'existing.db')
            client = create_app(path).test_client()
            client.post('/api/auth/signup', json={
                'fullName': 'Existing Customer', 'email': 'existing@b.com',
                'phone': '01000000004', 'password': 'password1'})
            created = client.post('/api/requests', json={
                'clientRequestId': 'existing-request-01', 'text': 'Existing customer request.',
                'source': 'typed', 'confidence': None, 'wasEdited': False})
            self.assertEqual(created.status_code, 201)

            conn = db.connect(path)
            conn.execute('DROP TABLE recognition_provenance_uses')
            conn.commit()
            conn.close()

            create_app(path)  # normal startup schema initialization recreates the new table
            conn = db.connect(path)
            table = conn.execute("""SELECT 1 FROM sqlite_master
                                    WHERE type='table' AND name='recognition_provenance_uses'""").fetchone()
            rows = conn.execute('SELECT text FROM requests').fetchall()
            conn.close()
            self.assertIsNotNone(table)
            self.assertEqual([row['text'] for row in rows], ['Existing customer request.'])


class MultiFrameTests(Base):
    def test_burst_of_frames_and_limits(self):
        self.signup()
        ok = self.c.post('/api/recognize', json={'frames': [JPEG] * 12, 'lang': 'en'})
        self.assertEqual(ok.status_code, 200)
        self.assertIn('balance', ok.json['text'])
        for bad in [[], [JPEG] * 17, 'nope', [JPEG, 'x']]:
            self.assertEqual(self.c.post('/api/recognize', json={'frames': bad, 'lang': 'ar'}).status_code, 400)


class BootstrapTests(unittest.TestCase):
    def test_staff_from_environment(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ.update(SIGNBANK_STAFF_EMAIL='Boss@X.com', SIGNBANK_STAFF_PASSWORD='bosspass99')
            try:
                c = create_app(os.path.join(d, 'b.db')).test_client()
            finally:
                del os.environ['SIGNBANK_STAFF_EMAIL'], os.environ['SIGNBANK_STAFF_PASSWORD']
            r = c.post('/api/auth/signin', json={'email': 'boss@x.com', 'password': 'bosspass99'})
            self.assertEqual(r.json['user']['role'], 'staff')


class FakeModel(recognizer.ModelRecognizer):
    """Feeds scripted detections so the pipeline can be tested without a real model."""
    def __init__(self, script):
        super().__init__('unused.pt')
        self.script = iter(script)

    def _detect(self, jpeg):
        return next(self.script)


class StabilizerTests(unittest.TestCase):
    def test_flicker_ignored_and_runs_accepted(self):
        labels = ['ر', 'ر', None, 'ص', 'ص', 'ص', 'ي', 'د', 'د']
        self.assertEqual(recognizer.stabilize(labels, 2), ['ر', 'ص', 'د'])      # single 'ي' is a flicker

    def test_nothing_seen(self):
        self.assertEqual(recognizer.stabilize([None] * 5, 2), [])

    def test_full_pipeline_letters_to_sentence(self):
        script = [('ر', .9), ('ر', .9), ('ص', .8), ('ص', .8), ('ي', .9), ('ي', .9), ('د', .7), ('د', .7)]
        out = FakeModel(script).predict_frames([b''] * 8, 'ar')
        self.assertFalse(out['simulated'])
        self.assertIn('رصيد', out['text'])
        self.assertGreater(out['confidence'], 0.7)

    def test_no_detection_returns_empty_text(self):
        out = FakeModel([None] * 6).predict_frames([b''] * 6, 'ar')
        self.assertEqual((out['text'], out['confidence']), ('', 0.0))

    def test_english_template(self):
        self.assertIn('balance', lexicon.letters_to_text(list('رصيد'), 'en')[0])


class StaticTests(Base):
    def test_site_files_served_but_not_backend_or_database(self):
        for path in ['/', '/app.js', '/reply_signs.js']:
            with self.c.get(path) as resp:
                self.assertEqual(resp.status_code, 200, path)
                if path == '/':
                    self.assertIn('Content-Security-Policy', resp.headers)
        for path in ['/backend/app.py', '/backend/data/signbank.db', '/../backend/app.py', '/.gitignore',
                     '/README.md', '/%2e%2e/backend/app.py', '/api/nothing']:
            with self.c.get(path) as resp:
                self.assertEqual(resp.status_code, 404, path)


class LexiconTests(unittest.TestCase):
    def test_letters_to_word(self):
        text, conf, ok = lexicon.letters_to_text(list('رصيد'))
        self.assertTrue(ok); self.assertEqual(conf, 1.0); self.assertIn('رصيد', text)

    def test_tolerates_one_missing_letter(self):
        self.assertTrue(lexicon.letters_to_text(list('رصد'))[2])

    def test_hamza_and_alef_variants(self):
        self.assertTrue(lexicon.letters_to_text(list('إيقاف'))[2])

    def test_unknown_word_is_not_invented(self):
        text, conf, ok = lexicon.letters_to_text(list('زززز'))
        self.assertFalse(ok); self.assertEqual(conf, 0.0)

    def test_empty(self):
        self.assertEqual(lexicon.letters_to_text([]), ('', 0.0, False))


if __name__ == '__main__':
    unittest.main()
