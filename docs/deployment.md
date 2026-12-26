# AskQL Deployment Guide (Render + Netlify)

This guide deploys the **FastAPI backend** (`Dockerfile` using `requirements-api.txt` + `render.yaml`) on Render and the **React + Vite frontend** (`frontend/` + `netlify.toml`) on Netlify.

> **Note:** `requirements-api.txt` keeps the API Docker image slim (excluding legacy Streamlit/Plotly dependencies in `requirements.txt`). The hosted demo uses its own dedicated `GEMINI_API_KEY` configured in Render.

---

## 1. Deploy the Backend on Render (Blueprint)

1. Push your repository to GitHub/GitLab.
2. In the Render dashboard, click **New + -> Blueprint** and connect the repository.
3. Render reads `render.yaml` and creates the `askql-api` Docker web service (`plan: free`, `healthCheckPath: /api/health`).
4. Set the environment variables in Render:
   - `GEMINI_API_KEY` — paste your Google Gemini API key (`sync: false` in `render.yaml`, so Render prompts for it).
   - `ASKQL_MODEL` — `gemini-3.8-flash` (pre-filled from `render.yaml`).
   - `ASKQL_ALLOWED_ORIGINS` — leave as placeholder for now; you will update it with your Netlify URL in Step 3.
   - `ASKQL_DAILY_CALL_CAP` — `100`
   - `ASKQL_TRUST_PROXY` — `1`
   - `ASKQL_MAX_ATTEMPTS` — `1`
5. Wait for the deploy to finish and copy the Render service URL (for example, `https://askql-api.onrender.com`).

---

## 2. Deploy the Frontend on Netlify

1. In the Netlify dashboard, click **Add new site -> Import an existing project** and select the repository.
2. Netlify reads `netlify.toml` automatically:
   - **Base directory:** `frontend`
   - **Build command:** `npm run build`
   - **Publish directory:** `dist`
   - **Node version:** read from `frontend/.nvmrc` (`24.15.0`)
   - **SPA redirect:** `/* -> /index.html` (`200`)
3. Under **Site configuration -> Environment variables**, add:
   - `VITE_API_BASE_URL` = your Render service URL from Step 1 (no trailing slash, e.g. `https://askql-api.onrender.com`).
4. Click **Deploy site** and copy your Netlify site URL (for example, `https://askql-app.netlify.app`).

---

## 3. Connect CORS on Render

1. Go back to your `askql-api` service in Render -> **Environment**.
2. Set `ASKQL_ALLOWED_ORIGINS` to your exact Netlify URL (e.g. `https://askql-app.netlify.app`, no trailing slash). If testing multiple origins, separate them with commas.
3. Save changes and trigger a manual redeploy (or let Render auto-redeploy).

---

## 4. Smoke-Test Checklist

Run through these checks after both services are live:

- [ ] **Health:** `GET https://<render-url>/api/health` returns `{"status":"ok"}`. On cold start, the frontend shows `"Waking up the server, this can take about a minute"` until healthy.
- [ ] **Sample session:** Select a bundled sample (`Smart Bus Fleet (Demo)`) and confirm schema + sample rows load.
- [ ] **Upload:** Upload a small `.csv` or `.xlsx` file and confirm its table and columns appear.
- [ ] **Ask:** Submit a natural-language question and verify SQL, explanation, confidence badge, table, and chart render.
- [ ] **Theme persistence:** Switch theme preset / accent / density in the header menu, reload the page, and confirm the theme persists.
- [ ] **Session expiry:** Restart the Render service (or wait >30 minutes idle) and ask a question:
  - Bundled sample: silently recreates the session and answers the question.
  - Uploaded file: shows the `"Session expired"` card with `"Back to data choice"`.

---

## 5. Rotating the Demo API Key

1. Create a new key in Google AI Studio.
2. In Render -> `askql-api` -> **Environment**, update `GEMINI_API_KEY` to the new key and save (Render restarts the container automatically).
3. Revoke/delete the old key in Google AI Studio once the new deploy is healthy.

---

## 6. Known Limits (Free Tier)

- **Cold starts / sleep:** Render free web services spin down after ~15 minutes of inactivity; the first request can take ~30–60 seconds while the container wakes up.
- **Ephemeral in-memory sessions:** All uploaded CSV/XLSX sessions live in memory inside the container and are lost on restart or idle sleep.
- **Daily call cap:** `ASKQL_DAILY_CALL_CAP=100` caps total Gemini model calls per UTC day across all users (`429` `"demo quota reached, try again tomorrow"` when exceeded).
