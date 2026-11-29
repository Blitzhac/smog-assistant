# VayuPlan — Air Quality & Smog Alert Assistant

**VayuPlan** is a full-stack air quality intelligence and real-time smog alert system built for **Challenge 6 of Google's H2H Prompt Wars**. It combines a **FastAPI** backend, an **ARQ + Redis** background worker, **PostgreSQL** with Row-Level Security, a **Python AQI/exposure/mitigation engine**, and an **Expo (React Native)** mobile client to turn hyperlocal air quality data into timely, personalized alerts.

---

## Key Features to Showcase in Challenge 6

1. **End-to-End Smog Alert Push Pipeline**
   * Registers Expo push tokens (`ExponentPushToken[...]`) from the Expo client and syncs them with the FastAPI backend into PostgreSQL (`households.expo_push_token`).
   * Runs scheduled and on-demand `check_household_alerts` jobs via **ARQ** and **Redis** to evaluate household AQI thresholds against live/seeded grid data.
   * Respects user-configured `alert_preferences` (`aqi_threshold`, `quiet_start_hour`, `quiet_end_hour`, and `alerts_enabled`), daily alert caps, and AQI change hysteresis before dispatching alerts.
2. **Spatial AQI & Multi-Source Data Resolution**
   * Maps locations using **H3** spatial cells (`h3_cell`) and region codes (`region_code`) with a multi-provider resolver (`cpcb.py`, `google_aq.py`, `open_meteo.py`, `nasa_firms.py`) and Delhi seed grid refresh tasks (`refresh_delhi_seed_grid`).
3. **Exposure, Emissions & Mitigation Engine (`packages/engine`)**
   * Modular Python engine covering AQI calculation (`aqi.py`), exposure modeling (`exposure.py`), emissions (`emissions.py`), safety rules (`safety.py`), regional rules (`regions/delhi.py`), and actionable recommendations (`recommender.py`).
4. **AI Assistant & Action Planning (`routers/chat.py`, `routers/plan.py`, `genai/`)**
   * Provides conversational smog guidance and daily action plans grounded in local air quality context and seeded knowledge.
5. **Local Secrets Vault & CI Security Hardening**
   * Includes an encrypted local secrets vault (`secrets_vault.py`, `admin_secrets.py`, and `scripts/setup_secrets.py`) with once-enter key management and automated **GitHub Actions** CI checks including **Gitleaks** secret scanning.
6. **Multi-Screen Expo Mobile Experience (`apps/mobile`)**
   * Includes dedicated screens for AQI overview (`index.tsx`), alerts (`alerts.tsx`), assistant chat (`chat.tsx`), impact (`impact.tsx`), and profile/preferences (`profile.tsx`), with English and Hindi localization (`en.json`, `hi.json`).

---

## System Architecture

```text
Expo Mobile App (React Native)
  ├── Registers Expo Push Token ──▶ FastAPI API (/v1/household/...) ──▶ PostgreSQL (households, alert_preferences)
  └── Receives Push Notification ◀── Expo Push Service ◀── ARQ Worker (check_household_alerts)
                                                              ├── Reads AQI grid & Redis rate/hysteresis state
                                                              └── Queries PostgreSQL households + preferences