# AccessPulse + TrustAI

A community-reported accessibility barrier dashboard powered by **TrustAI's FastAPI + Gemini backend**. It combines AccessPulse's interactive neighborhood map, live report feed, verification, and `localStorage` persistence with TrustAI's **EcoRoute** model routing and **Evidence Check** verification.

## Features

- **Neighborhood Accessibility Map & Feed:** View active and resolved barriers, submit new reports, verify fixes, and filter by status.
- **AI Route & Barrier Assistant (EcoRoute):** Ask route or accessibility questions grounded in your live AccessPulse reports. EcoRoute automatically routes simple queries to `gemini-3.5-flash-lite` and multi-step route planning to `gemini-3.5-flash`.
- **AI Evidence Check (TrustAI Guard):** Compare any community report or resolution claim against pasted transit agency alerts, 311 updates, or city notices (`SUPPORTED`, `CONTRADICTED`, or `NOT FOUND`) without inventing unverified facts.

## Run with TrustAI AI Backend (Recommended)

Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env`, add your `GEMINI_API_KEY`, then start the integrated server:

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000` for AccessPulse + TrustAI, and `http://127.0.0.1:8000/docs` for the FastAPI docs.

### Static-only fallback

If you only want the UI without AI features, you can still run `node server.mjs` (or open `index.html`). The AI cards will indicate that the FastAPI backend is required.

## API Endpoints

- `GET /health` — Server and Gemini configuration status
- `POST /api/route-assistant` — EcoRoute-powered accessible route & barrier Q&A
- `POST /api/verify-claim` — Evidence-based barrier claim verification
- `POST /api/ecoroute` — General TrustAI EcoRoute endpoint
- `POST /api/shopguard` — General TrustAI ShopGuard endpoint
