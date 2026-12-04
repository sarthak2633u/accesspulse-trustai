# AccessPulse + TrustAI

**A More Accessible. A More Trustworthy World.**

AccessPulse + TrustAI is an AI-powered community accessibility, inclusive mobility, and digital trust platform built with **FastAPI**, **Leaflet (OpenStreetMap)**, **SQLite**, **Server-Sent Events (SSE)**, and **Google Gemini**.

---

## Live Deployment

**Open the live app:** [AccessPulse + TrustAI](https://accesspulse-trustai.onrender.com/)

- **Entry page:** `/` — AccessPulse community map and accessibility tools
- **TrustAI dashboard:** `/trustai`
- **Health check:** `/health`

The service is hosted on Render from the repository's root `render.yaml` Blueprint. It builds with `pip install -r requirements.txt` and starts with `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Updates to the connected `main` branch can be deployed through the Render Blueprint.

To enable Gemini-powered features, set `GEMINI_API_KEY` in the Render service's environment settings. Keep the key in Render's environment settings; never add it to the repository. Until configured, the site and non-AI features remain available, while AI requests are unavailable.

The service currently uses Render's free instance, which may sleep when idle and take a while to respond to the first request. Scan history and report-changing API routes are currently public, so do not submit private or sensitive information until those routes are protected.

---

## Core Modules

- **AccessPulse Community & Live Map (`/`)**
  - Interactive **OpenStreetMap + Leaflet** street map with category filter pills (`All`, `Ramps`, `Elevators`, `Work`, `Tactile`).
  - **GPS Relocation (`◎ My location`)** to center the map on your current position and submit barrier reports with real coordinates.
  - **Severity Levels** (`Critical`, `High`, `Medium`, `Low`), live **Severity Distribution**, and dynamic **Neighborhood Accessibility Scores**.
  - **Real-Time Sync** across connected clients via Server-Sent Events (`/api/events`) backed by `data/reports.json`.
- **India Tourist & Highway Safety (`/#india-tourist`)**
  - Corridor-aware travel, weather/monsoon detour, and accessibility planner (English & Hindi) powered by **EcoRoute**.
  - Quick-access Indian emergency, highway, and railway helplines (`112`, `1363`, `1073`, `139`, `108`, `1091`).
- **TrustAI Fraud & Claim Verification (`/trustai`)**
  - **Scam Scanner:** Explainable risk scoring (`Low`, `Medium`, `High`) for suspicious **Text / SMS**, **SSRF-safe URLs** (blocks `localhost`, private IPs, and metadata endpoints without external fetching), and **Emails** (`SPF`/`DKIM`/`DMARC` header checks).
  - **Scan Dashboard & History:** Persistent SQLite storage (`data/trustai.db`) with risk distribution analytics and filterable scan history.
  - **EcoRoute & ShopGuard:** Complexity-based Gemini model routing (`gemini-3.5-flash-lite` / `gemini-3.5-flash` with automatic fallback) and evidence-only product/barrier claim verification.
- **Unified Authentication**
  - Shared JWT (`HS256`) + `scrypt`-hashed user accounts across AccessPulse and TrustAI.

---

## Quick Start

### 1. Clone & install dependencies

Python 3.10+ recommended.

```bash
git clone https://github.com/sarthak2633u/accesspulse-trustai.git
cd accesspulse-trustai
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and add your Gemini API key (from [Google AI Studio](https://aistudio.google.com/apikey)):

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_FAST_MODEL=gemini-3.5-flash-lite
GEMINI_STRONG_MODEL=gemini-3.5-flash
```

### 3. Run the server

```bash
uvicorn app.main:app --reload
```

Open:
- **AccessPulse (Map, Reports, India Tourist, AI Tools):** http://127.0.0.1:8000
- **TrustAI (Fraud & Scam Detection Dashboard):** http://127.0.0.1:8000/trustai
- **Interactive API Docs (Swagger):** http://127.0.0.1:8000/docs

*(Optional static-only fallback without backend AI/auth: `node server.mjs`)*

---

## Project Structure

```text
accesspulse-trustai/
├── app/
│   ├── main.py                 # FastAPI app, routes, SSE stream, static serving
│   └── services/
│       ├── auth.py             # SQLite users, scrypt hashing, HS256 JWT auth
│       ├── ecoroute.py         # Complexity-based Gemini routing & India Tourist
│       ├── fraud.py            # Text, SSRF-safe URL, and Email scam analysis
│       ├── gemini.py           # Google GenAI client wrapper
│       ├── reports.py          # Real-time barrier store & SSE pub/sub
│       ├── scans_db.py         # SQLite scan history & dashboard analytics
│       └── shopguard.py        # Evidence-only claim verification
├── index.html                  # AccessPulse public & community UI
├── trustai.html                # TrustAI dark security dashboard
├── app.js                      # Leaflet map, SSE sync, auth, and AI wiring
├── styles.css                  # AccessPulse responsive styles
├── server.mjs                  # Optional Node static fallback server
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variable template
└── .gitignore                  # Excludes .env, data/, .venv/, __pycache__/
```

---

## API Reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/` | AccessPulse web application |
| `GET` | `/trustai` | TrustAI Fraud & Scam Detection dashboard |
| `GET` | `/health` | Service & Gemini configuration status |
| `POST` | `/api/auth/register` | Register a new user account |
| `POST` | `/api/auth/login` | Authenticate and receive a JWT |
| `GET` | `/api/auth/me` | Fetch current authenticated user |
| `GET` | `/api/reports` | List live accessibility barrier reports |
| `POST` | `/api/reports` | Create and broadcast a barrier report |
| `POST` | `/api/reports/{report_id}/verify` | Mark a barrier resolved and broadcast |
| `GET` | `/api/events` | Server-Sent Events (SSE) real-time stream |
| `POST` | `/api/route-assistant` | Barrier-aware AI route guidance |
| `POST` | `/api/india-tourist` | India tourist corridor & safety assistant |
| `POST` | `/api/verify-claim` | Evidence-based barrier claim verification |
| `POST` | `/api/ecoroute` | General EcoRoute Gemini routing |
| `POST` | `/api/shopguard` | Evidence-based shopping claim checker |
| `POST` | `/api/scan/text` | Scam & phishing text analysis |
| `POST` | `/api/scan/url` | SSRF-safe static URL risk analysis |
| `POST` | `/api/scan/email` | Email sender, content & header analysis |
| `GET` | `/api/dashboard` | Scan totals and risk distribution |
| `GET` | `/api/history` | Filterable scan history |

---

## Security & Responsible AI Notes

- Never commit `.env` or `data/` (both are ignored in `.gitignore`).
- URL scanning inspects URL structure statically and blocks `localhost`, private/reserved IP ranges, and cloud metadata endpoints to prevent SSRF.
- Automated fraud and claim checks highlight risk indicators and evidence gaps — they do not guarantee safety or replace independent verification.
