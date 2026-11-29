# VayuPlan — Smog & Air Pollution Assistant

Delhi-first, configuration-driven air-quality mobile assistant built strictly to the roadmap tech stack:
- **Mobile:** React Native + Expo SDK 58 (`expo-router`, TypeScript, `expo-secure-store`, `expo-notifications`, EN/HI i18n)
- **Backend:** FastAPI (Python 3.11+, async), `pydantic-settings`, Alembic, Firebase Auth + App Check, `google-genai` SDK (no LangChain)
- **Deterministic Engine:** Pure Python `vayu-engine` package (Indian CPCB AQI, WHO ratio, inhaled PM2.5 exposure ranges, cited commute emissions, Delhi GRAP Stages I–IV)
- **Data & Jobs:** PostgreSQL 16 + PostGIS + pgvector + H3 Res-8 + Row-Level Security (RLS), Redis + ARQ async worker
- **Security:** Enter-once encrypted local secrets vault (`scripts/setup_secrets.py`), field-level Fernet health-flag encryption, medical emergency bypass before LLM, CI (`ruff`, `mypy`, `pytest`, `pip-audit`, `gitleaks`, evals gate)

## Quick Start (Windows PowerShell + Docker)

### 1. Create Python virtual environment & run tests locally
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e packages/engine[dev]
pip install -e services/api[dev]
pytest packages/engine/tests
$env:PYTHONPATH="services/api"; pytest services/api/tests
$env:PYTHONPATH="packages/engine;services/api"; python evals/run_evals.py
```

### 2. Enter API Keys Securely ONCE (Never Leaked to Git or Terminal History)
```powershell
.\scripts\setup_secrets.ps1
```
- Masked input (`getpass`) encrypts keys with AES-128 Fernet into `~/.smog-assistant/secrets.vault.enc` (**outside** git).
- Master key is saved in Windows Credential Manager via `keyring`.
- Syncs read-only files to gitignored `.secrets/` for Docker `/run/secrets/` mounts.
- You can press **Enter** to skip optional keys right now — **Open-Meteo + Deterministic Engine + Docker Postgres/Redis work with ZERO keys**.

### 3. Start Backend Stack (Postgres PostGIS+pgvector, Redis, FastAPI, ARQ Worker)
```powershell
docker compose -f infra/docker/docker-compose.yml up --build
```
Verify: `http://localhost:8000/healthz` and `http://localhost:8000/docs`.

### 4. Start Expo Mobile App (Android)
```powershell
cd apps/mobile
npm install
npx expo start --android
```
