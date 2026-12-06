"""Run:  python -m unittest test_backend -v"""
import base64
import os
import tempfile
import unittest

import db
import lexicon
import recognizer
from app import create_app
from auth_utils import hash_password

JPEG = 'data:image/jpeg;base64,' + base64.b64encode(b'\xff\xd8\xff\xe0' + b'0' * 100).decode()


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
        d = {'clientRequestId': cid, 'text': text, 'source': 'sign', 'confidence': 0.9, 'wasEdited': False}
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


class RequestTests(Base):
    def test_requires_login_and_customer_role(self):
        self.assertEqual(self.send().status_code, 401)
        self.staff_login()
        r = self.s.post('/api/requests', json={'clientRequestId': 'client-id-0001', 'text': 'x', 'source': 'sign'})
        self.assertEqual(r.status_code, 403)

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
        bad = base64.b64encode(b'not a jpeg').decode()
        self.assertEqual(self.c.post('/api/recognize', json={'image': bad, 'lang': 'ar'}).status_code, 400)
        self.assertEqual(self.c.post('/api/recognize', json={'image': '!!!', 'lang': 'ar'}).status_code, 400)
        self.assertEqual(self.c.post('/api/recognize', json={'image': JPEG, 'lang': 'fr'}).status_code, 400)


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
        self.assertEqual(self.c.get('/').status_code, 200)
        self.assertEqual(self.c.get('/app.js').status_code, 200)
        for path in ['/backend/app.py', '/backend/data/signbank.db', '/../backend/app.py', '/.gitignore',
                     '/README.md', '/%2e%2e/backend/app.py', '/api/nothing']:
            self.assertEqual(self.c.get(path).status_code, 404, path)
        self.assertIn('Content-Security-Policy', self.c.get('/').headers)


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
