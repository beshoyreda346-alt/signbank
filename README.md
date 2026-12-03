# SignBank (graduation project frontend)

Plain HTML, CSS and JavaScript. No build step.

## Run
Put all files in one folder. Then either open `index.html`, or (better for camera permission) run:

    python -m http.server 5500

and open http://localhost:5500. On a real domain the camera needs HTTPS.

## Files
| File | Owner | Purpose |
|---|---|---|
| index.html, styles.css | Frontend | Screens and design |
| auth.js, dashboard.js, app.js | Frontend | UI behaviour |
| api.js | Backend | Auth and request endpoints (contract in the top comment) |
| recognition.js | AI | `Recognizer.recognize(video, signal)` returns `{ text, confidence }` |

## Demo mode
Login, translation and sending are all simulated. The "Sent to representative" list is on the customer page only; a separate staff screen is not built.

## Suggested demo
1. Sign in with any email and an 8+ character password.
2. Start signing, then Yes.
3. Start signing, then No, Edit text, Review text, Yes.
4. Toggle High contrast and Larger text.
