<div align="center">
# 🌫️ VayuPlan
 
### Air Quality Intelligence & Real-Time Smog Alert Assistant
 
Personalized smog alerts and actionable guidance, built for **Challenge 6 of Google's H2H Prompt Wars**.
 
`Expo (React Native)` · `FastAPI` · `PostgreSQL + RLS` · `Redis` · `ARQ` · `Python 3.11+` · `Docker Compose`
 
[Features](#-key-features) · [Architecture](#-system-architecture) · [Quick Start](#-quick-start) · [Testing](#-tests--code-checks) · [Live Alert Test](#-live-push-alert-testing)
 
</div>
---
 
## 📖 Overview
 
**VayuPlan** connects an **Expo (React Native)** mobile client, a **FastAPI** backend, **PostgreSQL** (with Row-Level Security), **Redis**, and an **ARQ** background worker. A modular **Python engine** handles AQI, exposure, emissions and mitigation logic to deliver personalized smog alerts and practical guidance for each household.
 
## 📑 Contents
 
- [Key Features](#-key-features)
- [System Architecture](#-system-architecture)
- [Database Highlights](#-database-highlights)
- [Repository Structure](#-repository-structure)
- [Quick Start](#-quick-start)
- [Tests & Code Checks](#-tests--code-checks)
- [Live Push Alert Testing](#-live-push-alert-testing)
---
 
## ✨ Key Features
 
### 1. 🔔 End-to-End Smog Alert Push Pipeline
 
- **Token registration:** the mobile client registers Expo push tokens (`ExponentPushToken[...]`) in `apps/mobile/src/app/_layout.tsx` and `apps/mobile/src/api/household.ts`, then syncs them through FastAPI (`services/api/app/routers/household.py`) into PostgreSQL (`households.expo_push_token`).
- **Background jobs:** scheduled cron and on-demand **ARQ** jobs (`services/worker/worker/settings.py`, `services/worker/worker/tasks.py`) evaluate household AQI thresholds and send notifications (`services/worker/worker/push.py`).
- **Respectful alerting:** honors `alert_preferences` in PostgreSQL (`aqi_threshold`, `quiet_start_hour`, `quiet_end_hour`, `alerts_enabled`), daily alert caps, and AQI change hysteresis stored in Redis (`alert:count:*`, `alert:last_aqi:*`).
### 2. 📍 Hyperlocal AQI & Multi-Provider Data Resolution
 
- Resolves locations with **H3** spatial cells (`h3_cell`) and region codes (`region_code`).
- Combines multiple providers behind a resolver layer (`resolver.py`):
  | Provider | Module |
  | --- | --- |
  | CPCB | `cpcb.py` |
  | Google Air Quality | `google_aq.py` |
  | Open-Meteo | `open_meteo.py` |
  | NASA FIRMS | `nasa_firms.py` |
- Background seed and grid refresh (`refresh_delhi_seed_grid`) keeps current readings ready for alert checks.
### 3. 🧮 Exposure, Emissions & Mitigation Engine
 
A modular Python package in `packages/engine`:
 
| Module | Purpose |
| --- | --- |
| `aqi.py` | AQI calculations |
| `exposure.py` | Personal exposure estimation |
| `emissions.py` | Emissions modeling |
| `safety.py` | Safety thresholds |
| `regions/delhi.py` | Regional rules |
| `recommender.py` | Tailored recommendations |
 
### 4. 💬 Conversational Smog Assistant & Action Plans
 
- Chat guidance via `routers/chat.py` and `genai/assistant.py`.
- Personalized daily action plans via `routers/plan.py`.
- Grounded in air quality data and seeded domain knowledge (`genai/knowledge_seed.py`).
### 5. 🔐 Once-Enter Local Secrets Vault & Automated Security Scanning
 
- Local secrets live in an encrypted vault (`secrets_vault.py`, `admin_secrets.py`, `scripts/setup_secrets.py`) with masked status reporting, so keys are entered once rather than scattered in plaintext.
- A `.gitleaks.toml` configuration (with a test-fixture allowlist for `services/api/tests/test_secrets_vault.py`) pairs with **GitHub Actions** CI checks.
### 6. 📱 Multi-Screen Expo Mobile App
 
Built in `apps/mobile`, with English and Hindi localization (`en.json`, `hi.json`):
 
| Screen | File |
| --- | --- |
| Live AQI overview | `index.tsx` |
| Alerts | `alerts.tsx` |
| Assistant chat | `chat.tsx` |
| Exposure and impact | `impact.tsx` |
| Household and profile preferences | `profile.tsx` |
 
---
 
## 🏗️ System Architecture
 
```mermaid
flowchart LR
    app["📱 Expo Mobile App<br/>(React Native)"]
    api["⚙️ FastAPI<br/>/v1/household/..."]
    pg[("🐘 PostgreSQL<br/>households, alert_preferences")]
    redis[("⚡ Redis<br/>rate-limit and hysteresis state")]
    worker["🛠️ ARQ Worker<br/>check_household_alerts"]
    expo["📨 Expo Push Service"]
 
    app -- "registers push token" --> api
    api --> pg
    worker -- "queries households and preferences" --> pg
    worker -- "reads AQI grid and alert state" --> redis
    worker -- "sends notification" --> expo
    expo -- "push notification" --> app
```
 
<details>
<summary>Plain-text version</summary>
```text
Expo Mobile App (React Native)
  ├── Registers Expo Push Token ──▶ FastAPI API (/v1/household/...) ──▶ PostgreSQL (households, alert_preferences)
  └── Receives Push Notification ◀── Expo Push Service ◀── ARQ Worker (check_household_alerts)
                                                              ├── Reads AQI grid & Redis rate/hysteresis state
                                                              └── Queries PostgreSQL households + preferences
```
 
</details>
---
 
## 🗄️ Database Highlights
 
| Table | What it stores |
| --- | --- |
| `households` | Household location fields (`region_code`, `h3_cell`) and `expo_push_token` |
| `alert_preferences` | `household_id`, `user_id`, `aqi_threshold` (default `250`), `quiet_start_hour` (default `22`), `quiet_end_hour` (default `7`), `fcm_token`, `alerts_enabled` (default `true`), protected by Row-Level Security (`alerts_isolation`) |
 
> [!IMPORTANT]
> **Worker environment:** the worker service needs both `REDIS_URL` and `DATABASE_URL`, so `check_household_alerts` can query households and preferences without failing on a missing database URL.
 
---
 
## 📂 Repository Structure
 
```text
smog-assistant/
├── .env.example                  # Example environment variable template
├── .gitleaks.toml                # Gitleaks rules & test allowlist config
├── .github/workflows/ci.yml      # Automated CI & Gitleaks checks
├── apps/mobile/                  # Expo React Native client & i18n strings
├── evals/                        # Golden evaluation questions & runner
├── infra/
│   ├── docker/docker-compose.yml # PostgreSQL, Redis, API, and Worker stack
│   ├── k8s/                      # Kubernetes deployment manifests
│   └── terraform/                # Terraform infrastructure templates
├── packages/engine/              # Core AQI, exposure, safety & mitigation engine
├── scripts/                      # Secret vault setup helpers
└── services/
    ├── api/                      # FastAPI app, Alembic migrations, routers & tests
    └── worker/                   # ARQ worker, Expo push sender & cron tasks
```
 
---
 
## 🚀 Quick Start
 
### 1. Prerequisites
 
- **Docker Desktop** running with WSL 2 enabled on Windows (provides Docker Engine and `docker compose`)
- **Python 3.11+** (with your `.venv` activated if running `pytest` or local scripts outside containers)
- **Node.js and npm** (for the Expo mobile client and TypeScript type-checks)
### 2. Configure environment variables
 
From the project root (`E:\smog-assistant\smog-assistant`), create `.env` from `.env.example` if it does not exist yet:
 
```powershell
Copy-Item .env.example .env -ErrorAction SilentlyContinue
```
 
### 3. Start the backend, worker, PostgreSQL and Redis
 
Build and start all backend containers in detached mode:
 
```powershell
docker compose -f infra/docker/docker-compose.yml up -d --build
```
 
Check container status and confirm the ARQ worker starts cleanly with `REDIS_URL` and `DATABASE_URL` configured:
 
```powershell
docker compose -f infra/docker/docker-compose.yml ps
docker compose -f infra/docker/docker-compose.yml logs --tail=30 worker
```
 
### 4. Run database migrations
 
Apply Alembic schema migrations (including `households.expo_push_token` and `alert_preferences`):
 
```powershell
docker compose -f infra/docker/docker-compose.yml exec api alembic upgrade head
```
 
### 5. Run the Expo mobile app
 
Open a second PowerShell terminal, install dependencies, and start the Expo dev server:
 
```powershell
Set-Location E:\smog-assistant\smog-assistant\apps\mobile
npm install
npx expo start
```
 
Scan the QR code in **Expo Go**, or open your Android device or emulator, to register a push token and view the live AQI screens.
 
---
 
## 🧪 Tests & Code Checks
 
From `E:\smog-assistant\smog-assistant`:
 
```powershell
pytest
Push-Location .\apps\mobile; npx tsc --noEmit; Pop-Location
```
 
---
 
## 📲 Live Push Alert Testing
 
### Trigger a test alert
 
**1. Lower the threshold and open quiet hours** in PostgreSQL:
 
```powershell
docker compose -f infra/docker/docker-compose.yml exec postgres psql -U vayu -d vayu -c "UPDATE alert_preferences SET aqi_threshold = 1, quiet_start_hour = 0, quiet_end_hour = 0, alerts_enabled = true;"
```
 
**2. Enqueue `check_household_alerts`** via ARQ and check the worker logs:
 
```powershell
@'
import asyncio
from arq import create_pool
from worker.settings import WorkerSettings
 
async def main():
    pool = await create_pool(WorkerSettings.redis_settings)
    job = await pool.enqueue_job("check_household_alerts")
    print("Enqueued job:", job.job_id)
    await pool.aclose()
 
asyncio.run(main())
'@ | docker compose -f infra/docker/docker-compose.yml exec -T worker python -
 
docker compose -f infra/docker/docker-compose.yml logs --tail=30 worker
```
 
### Clean up after testing
 
**1. Restore the default `alert_preferences` values:**
 
```powershell
docker compose -f infra/docker/docker-compose.yml exec postgres psql -U vayu -d vayu -c "UPDATE alert_preferences SET aqi_threshold = 250, quiet_start_hour = 22, quiet_end_hour = 7;"
```
 
**2. Clear test rate-limit and hysteresis keys in Redis:**
 
```powershell
docker compose -f infra/docker/docker-compose.yml exec redis redis-cli --scan --pattern "alert:*" | ForEach-Object { docker compose -f infra/docker/docker-compose.yml exec redis redis-cli DEL $_ }
```
 