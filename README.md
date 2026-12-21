# Fitagent MVP

Fitagent turns your Hevy workouts into a simple dashboard: a workout calendar, your top exercise by
volume, muscle groups hit, workout length, this week's sessions, and next-session recommendations.

**Works with free Hevy.** Users export a CSV from the Hevy app and upload it. The Hevy API key is
optional and only for Hevy Pro members.

## What's in the box

| Part | Where |
| --- | --- |
| Frontend (plain HTML/CSS/JS, no build step) | `public/` |
| JSON API (FastAPI) | `app/web/api.py`, Vercel entrypoint `api/index.py` |
| Hevy CSV import (free plan) | `app/integrations/hevy_csv.py` |
| Exercise → muscle group mapping | `app/analytics/muscle_groups.py` |
| Dashboard numbers | `app/analytics/dashboard_data.py` |
| Existing analytics, progression, reports, security, Hevy API client, AI coach | unchanged in `app/analytics`, `app/security.py`, `app/integrations/hevy_client.py`, `app/agent` |
| Database (Postgres when `DATABASE_URL` is set, otherwise SQLite) | `app/storage/database.py` |
| Legacy Streamlit UI (kept for reference, not used in deployment) | `app/dashboard/dashboard.py` |

## Run locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env     # then set FITAGENT_ENCRYPTION_KEY (command is in the file)
uvicorn app.web.api:app --reload
```

Open http://127.0.0.1:8000. Locally it uses SQLite (`data/fitagent.db`) and serves the frontend itself.
Use "Try with sample data" to explore without a Hevy export.

Tests: `pytest -q`

## Deploy to Vercel (for your friends)

1. **Database.** Create a free Postgres database at [neon.tech](https://neon.tech) (or Supabase) and copy its connection string.
2. **Push this folder to a GitHub repo** (`.env` and `*.db` are git-ignored).
3. **Import the repo in Vercel** (Add New → Project). Leave the framework as "Other"; `vercel.json` handles the rest.
4. **Add environment variables** in Vercel → Settings → Environment Variables:
   - `DATABASE_URL` — your Postgres connection string
   - `FITAGENT_ENCRYPTION_KEY` — generate with the command in `.env.example`
   - `FITAGENT_SESSION_SECRET` — generate with the command in `.env.example`
   - *(optional)* `OPENAI_API_KEY` — only if you want the AI Coach tab (you pay for everyone's usage)
5. Deploy, then share the URL. Tables are created automatically on the first request.

Back up `FITAGENT_ENCRYPTION_KEY`; without it stored Hevy API keys can't be decrypted. Changing
`FITAGENT_SESSION_SECRET` logs everyone out.

## How users get their data in (free plan)

In Hevy: **Profile → Settings → Export & Import Data → Export workouts**, then upload the CSV in
Fitagent → Settings. Re-importing later only adds new workouts. Hevy Pro members can optionally connect an
API key in Settings for one-click sync; a workout that arrives from both sources is kept once.

## Known limits (fine for a 5-person beta)

- Muscle groups come from exercise names (Hevy's exercise-template API is Pro-only), and each exercise counts toward
  its primary muscle only. Unrecognised exercises show as "Other" — extend `muscle_groups.py` as you find them.
- No password reset, email verification, or login rate limiting yet.
- CSV times have no time zone; the calendar uses the date exactly as Hevy exported it.
- Reports are generated from recorded data and are not medical advice.
