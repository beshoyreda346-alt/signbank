# Put SignBank online (Render, free) so it opens on a phone with HTTPS

1. Push this whole folder to your GitHub repository (do NOT upload backend/data or any .env file).
2. render.com -> sign in with GitHub -> New + -> Blueprint -> choose the repository -> Apply.
3. When asked for SIGNBANK_STAFF_PASSWORD, type a strong password (8+ characters). Change
   SIGNBANK_STAFF_EMAIL in render.yaml first if you want another staff email.
4. Wait for the build. Open the https://....onrender.com address it gives you.
5. Staff sign in with the email and password from step 3 and land on the staff desk.

Free-plan limits: the service sleeps after idle time (first open takes ~1 minute) and the database is
erased on every redeploy/restart, so customers must sign up again. The staff account is re-created
automatically. For a stable demo, open the site 5 minutes before presenting.

Real AI model: add requirements-ai.txt to the build, upload the weights somewhere private, and set
SIGNBANK_MODEL to its path. Test it on your own computer first (python app.py).
