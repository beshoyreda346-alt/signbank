# SignBank (graduation project)

Website + Python backend. One server serves both, so no CORS problems.

## Run on your computer
    cd backend
    pip install -r requirements.txt
    python create_staff.py staff@example.com "Staff Name"     # asks for a password
    python app.py                                             # open http://localhost:5000

Tests: `cd backend && python -m unittest test_backend -v`

Without the backend (GitHub Pages / opening index.html) the site falls back to a local simulation.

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
`backend/recognizer.py`: ~12 frames -> one sign per frame -> `stabilize` (ignores flicker) -> `lexicon` -> sentence.
`ModelRecognizer` (YOLO via ultralytics) is written but NOT tested with real weights yet.
Put it online: see DEPLOY.md.

## Still to do
- Real sign model in backend/recognizer.py (set SIGNBANK_MODEL).
- Fingerprint: WebAuthn verified by the server (api.js approveDocument is still simulated).
- Deploy over HTTPS (the camera needs HTTPS) and use a production server (e.g. waitress), not `python app.py`.
- Never upload backend/data/ (the database), .env files or keys to the public repository.
