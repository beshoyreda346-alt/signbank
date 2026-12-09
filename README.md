# SignBank (graduation project)

Website + Python backend. One server serves both, so no CORS problems.

## Run on your computer
    cd backend
    pip install -r requirements.txt
    python create_staff.py staff@example.com "Staff Name"     # asks for a password
    python app.py                                             # open http://localhost:5000

Tests: `cd backend && python -m unittest test_backend -v`

Without the backend (GitHub Pages / opening index.html), authentication and requests use local demo behavior. Sign recognition returns preset sample phrases; it does not analyze signs. With the backend but no configured `SIGNBANK_MODEL`, the mock recognizer also returns samples and ignores the submitted frames. The interface labels these modes explicitly.

## Who edits what
| File | Owner |
|---|---|
| index.html, styles.css, i18n.js, a11y.js, auth.js, dashboard.js, sign.js, staff.js, app.js | Frontend |
| api.js (the only file that calls the server) | Frontend + Backend |
| backend/app.py, db.py, auth_utils.py | Backend |
| backend/recognizer.py, lexicon.py, recognition.js | AI |

## Flow
customer signs -> frame -> POST /api/recognize -> text -> customer presses Yes -> POST /api/requests
-> staff desk (refresh every 5 s) -> POST /api/requests/ID/reply -> customer sees the reply.

## Real model
The browser captures 12 frames over about 6 seconds only when a signed-in user is using the live backend. The mock recognizer returns a preset sample and ignores those frames. The `ModelRecognizer` code path (YOLO via ultralytics) can process them when `SIGNBANK_MODEL` is configured, but it has NOT been validated with real weights or measured on signers. Do not treat it as a reliable translator. See DEPLOY.md for the prototype deployment configuration.

## Still to do
- Evaluate and validate a real sign model before enabling it (setting `SIGNBANK_MODEL` alone does not establish accuracy).
- The document approval screen is a non-biometric UI simulation only; it does not verify identity or approve a document. A real approval flow would require a separately reviewed server-verified protocol and legal/bank approval.
- Deploy over HTTPS (the camera needs HTTPS) and use a production server (e.g. waitress), not `python app.py`.
- Never upload backend/data/ (the database), .env files or keys to the public repository.
