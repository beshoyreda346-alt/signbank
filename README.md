# SignBank (graduation project)

Website + Python backend. One server serves both, so no CORS problems.

## Run on your computer
    cd backend
    pip install -r requirements.txt
    python create_staff.py staff@example.com "Staff Name"     # asks for a password
    python app.py                                             # open http://localhost:5000

Tests: `cd backend && python -m unittest test_backend -v`; frontend vocabulary coverage: `node --test tests/frontend.test.js`

Without the backend (GitHub Pages / opening index.html), authentication and requests use local demo behavior. Sign recognition returns preset sample phrases; it does not analyze signs. With the backend but no configured `SIGNBANK_MODEL`, the mock recognizer also returns samples and ignores the submitted frames. The interface labels these modes explicitly.

## Who edits what
| File | Owner |
|---|---|
| index.html, styles.css, i18n.js, a11y.js, auth.js, reply_signs.js, dashboard.js, sign.js, staff.js, app.js | Frontend |
| api.js (the only file that calls the server) | Frontend + Backend |
| backend/app.py, db.py, auth_utils.py | Backend |
| backend/recognizer.py, lexicon.py, recognition.js | AI |

## Flow
customer signs -> frame -> POST /api/recognize -> text -> customer presses Yes -> POST /api/requests
-> staff desk (refresh every 5 s) -> POST /api/requests/ID/reply -> customer sees the reply.

## Real model
The browser captures 12 frames over about 6 seconds only when a signed-in user is using the live backend. The mock recognizer returns a preset sample and ignores those frames. The `ModelRecognizer` code path (YOLO via ultralytics) can process them when `SIGNBANK_MODEL` is configured, but it has NOT been validated with real weights or measured on signers. Do not treat it as a reliable translator. See DEPLOY.md for the prototype deployment configuration.

The backend attaches a 10-minute, HMAC-signed, single-use provenance token to recognition results. Requests with `source: "sign"` require a valid token bound to that authenticated customer and exact text; simulated results are rejected even if the client claims otherwise. A database uniqueness constraint prevents token replay across requests and workers when they share the same database. Typed or customer-edited requests remain accepted as typed input. Setting `SIGNBANK_BEHIND_PROXY=1` or `SIGNBANK_MODEL` (or setting `SIGNBANK_PROVENANCE_SECRET` explicitly) requires `SIGNBANK_PROVENANCE_SECRET` to be at least 32 non-whitespace characters at startup; local development without those flags uses a per-process ephemeral key. For multiple workers, configure the same random `SIGNBANK_PROVENANCE_SECRET` (at least 32 characters) and make every worker use the same database for nonce/replay state. If workers use the same secret but separate databases, replay protection is isolated per database and the same token may be consumed independently, so cross-worker replay protection is not guaranteed. If workers use different secrets, provenance tokens issued by one worker fail validation on another.

## Employee portals and password recovery

Customer and employee login portals use the same authentication endpoint, password hashes, and session cookie; the server checks the account role against the selected portal before creating a session. Customer self-registration remains customer-only. Staff accounts are provisioned by the existing environment/bootstrap or `create_staff.py` process.

Password recovery requires an outbound SMTP service and a trusted public application URL. Configure these values only in the host's secret/environment settings, never in source control:

- `SIGNBANK_SMTP_HOST` and optionally `SIGNBANK_SMTP_PORT` (defaults to 587)
- `SIGNBANK_SMTP_FROM`
- `SIGNBANK_SMTP_USERNAME` and `SIGNBANK_SMTP_PASSWORD` (set both or neither)
- `SIGNBANK_PUBLIC_URL` (must use HTTPS outside local development)
- `SIGNBANK_SMTP_STARTTLS` (defaults to enabled; disabling TLS is restricted to localhost)

Until the SMTP host, sender, and public URL are configured, the recovery UI reports that password recovery is unavailable. It does not claim that an email was sent. Reset tokens are stored as hashes, expire after 30 minutes, are single-use, and a successful reset revokes existing sessions. The emailed token is carried in the URL fragment, which is not sent in the page request or Referer header, then removed from the browser address bar before use. Automated tests replace the mail sender with a stub; no real email service is configured by this repository. For manual development, use a local SMTP sink bound to localhost or the test stub—never put real mail credentials in the repository. Reset requests execute token generation, hashing, and database cleanup transactions for both known and unknown accounts; however, because outbound SMTP delivery runs synchronously during the request without a background mail queue, network latency can still differ between matched and unmatched accounts when SMTP is active. The sign-in, reset-request, and invalid-token throttles are persisted atomically in SQLite (`rate_limit_events`, bounded to 4,096 active keys per scope) so workers sharing the same database enforce the same limits. Active rate-limit entries are never evicted to admit new subjects: if all 4,096 active keys in a scope are occupied before existing entries expire, new untracked subjects fail closed with HTTP 429 (`rate_limited`) until active entries expire or clear.

## Reply sign-language coverage demo (not a translator)

The customer reply screen has a coverage action that can identify a small set of existing banking vocabulary terms and list unmatched words. It deliberately produces no signed output: this repository has no licensed, verified Egyptian Sign Language clips or dictionary mappings. A matching text term is not evidence that its ESL sign is supported. The feature must remain labelled as a coverage demo until reviewed sign resources with documented provenance and reuse rights are added; do not describe it as full or partial sign-language translation.

The Arabic read-aloud feature uses the browser's Speech Synthesis voices. Voice availability varies by device; an Arabic voice must be available in the user's browser/device settings. The page reports when the browser lacks an appropriate voice rather than substituting an unverified voice.

## Still to do
- Evaluate and validate a real sign model before enabling it (setting `SIGNBANK_MODEL` alone does not establish accuracy).
- The document approval screen is a non-biometric UI simulation only; it does not verify identity or approve a document. A real approval flow would require a separately reviewed server-verified protocol and legal/bank approval.
- Deploy over HTTPS (the camera needs HTTPS) and use a production server (e.g. waitress), not `python app.py`.
- Never upload backend/data/ (the database), .env files or keys to the public repository.
