<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11-blue?logo=python" alt="Python">
  <img src="https://img.shields.io/badge/Flask-3.0-lightgrey?logo=flask" alt="Flask">
  <img src="https://img.shields.io/badge/MySQL-8.0-orange?logo=mysql" alt="MySQL">
  <img src="https://img.shields.io/badge/Docker-ready-2496ED?logo=docker" alt="Docker">
  <img src="https://img.shields.io/badge/CI%2FCD-GitHub%20Actions-2088FF?logo=github-actions" alt="CI/CD">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License">
</p>

<h1 align="center">🌱 EcoTrack</h1>
<h3 align="center">Smart Waste Collection & Management Platform</h3>
<p align="center">
  A full-stack DevOps mini-project — Citizens request pickups, Admins orchestrate,
  Staff collect. All tracked. All real. Zero dummy data.
</p>

---

## ✨ Features

| Role | Capabilities |
|------|-------------|
| 🏘️ **Citizen** | Submit pickup requests, track status in real-time (QR code), file complaints, earn Eco Points, view leaderboard |
| 🛡️ **Admin** | Live analytics dashboard, assign staff, manage users, generate CSV reports, resolve complaints |
| 🚛 **Collection Staff** | View assigned tasks, update collection status, photo upload, history log |

**Platform highlights:**
- 📊 Real-time analytics from live DB queries (Chart.js 4)
- 🏆 Gamified Eco Points system with leaderboard
- 📱 Mobile-responsive premium UI (Plus Jakarta Sans + Emerald design system)
- 🔒 Role-based access control (Flask-Login + custom decorators)
- 📋 QR-code-based task verification for field staff
- 📧 In-app notification system
- 📄 CSV report export (admin)
- 🧪 25 automated Pytest tests (SQLite, no MySQL in CI)
- 🐳 Docker + Docker Compose full-stack deploy

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend** | Python 3.11, Flask 3.0, SQLAlchemy, Flask-Login, Flask-WTF, Flask-Migrate |
| **Database** | MySQL 8.0 (production), SQLite (testing/CI) |
| **Frontend** | HTML5, Jinja2, CSS3 (custom design system), Chart.js 4, Lucide icons |
| **DevOps** | Docker, Docker Compose, GitHub Actions CI/CD, Gunicorn |
| **Testing** | Pytest, Flask test client, SQLite in-memory |
| **Deployment** | Render (via deploy hook) or any Docker host |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        BROWSER                              │
│          Citizen  │  Admin  │  Collection Staff             │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP/HTTPS
┌──────────────────────────▼──────────────────────────────────┐
│                   FLASK APPLICATION                          │
│  ┌────────────┐ ┌────────────┐ ┌──────────┐ ┌──────────┐   │
│  │  /public   │ │  /citizen  │ │  /admin  │ │  /staff  │   │
│  │ (landing)  │ │ (requests) │ │(analytics)│ │ (tasks)  │   │
│  └────────────┘ └────────────┘ └──────────┘ └──────────┘   │
│  ┌─────────────────────────────────────────────────────┐    │
│  │            Flask-Login │ Flask-WTF │ SQLAlchemy      │    │
│  └─────────────────────────────────────────────────────┘    │
└──────────────────────────┬──────────────────────────────────┘
                           │ SQLAlchemy ORM
┌──────────────────────────▼──────────────────────────────────┐
│                      MySQL 8.0                               │
│  users │ waste_requests │ collection_updates │ complaints     │
│  notifications │ eco_points │ activity_logs                  │
└─────────────────────────────────────────────────────────────┘

   CI/CD: GitHub Actions → Lint → Pytest → Docker Build → Deploy
```

---

## 🚀 Quick Start

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running
- Git

### 1. Clone the repository

```bash
git clone https://github.com/Prashant-06119/ecotrack.git
cd ecotrack
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your values (or keep defaults for local dev)
```

**Minimum required `.env`:**
```env
SECRET_KEY=your-secret-key-here-change-in-production
DATABASE_URL=mysql+pymysql://ecotrack:ecotrack_pass@db:3306/ecotrack_db
MYSQL_ROOT_PASSWORD=rootpass
MYSQL_DATABASE=ecotrack_db
MYSQL_USER=ecotrack
MYSQL_PASSWORD=ecotrack_pass
```

### 3. Start the stack

```bash
docker compose up --build -d
```

> The `web` container will run `flask --app run init-db` before starting Gunicorn.

### 4. Seed demo data

```bash
docker compose --profile seed run --rm seed
```

### 5. Open the app

Navigate to **http://localhost:5000**

---

## 👥 Demo Accounts

| Role | Email | Password |
|------|-------|----------|
| **Admin** | `admin@ecotrack.org` | `Admin@123` |
| **Citizen 1** | `citizen1@ecotrack.org` | `Citizen@123` |
| **Citizen 2** | `citizen2@ecotrack.org` | `Citizen@123` |
| **Staff 1** | `staff1@ecotrack.org` | `Staff@123` |
| **Staff 2** | `staff2@ecotrack.org` | `Staff@123` |

---

## 📁 Project Structure

```
ecotrack/
├── app/
│   ├── __init__.py          # Application factory
│   ├── extensions.py        # db, login_manager, migrate, csrf
│   ├── models/
│   │   ├── user.py          # User model (roles, Eco Points)
│   │   ├── waste_request.py # WasteRequest, CollectionUpdate
│   │   ├── complaint.py     # Complaint model
│   │   └── notification.py  # Notification, EcoPoint, ActivityLog
│   ├── services/
│   │   ├── auth_decorators.py    # role_required decorator
│   │   ├── workflow_service.py   # Business logic
│   │   └── analytics_service.py # KPIs, charts, CSV export
│   ├── public/              # Landing page blueprint
│   ├── auth/                # Login / register blueprint
│   ├── citizen/             # Citizen panel blueprint
│   ├── admin/               # Admin panel blueprint
│   ├── staff/               # Staff panel blueprint
│   ├── templates/           # Jinja2 HTML templates
│   └── static/
│       ├── css/design-system.css
│       └── js/main.js
├── database/
│   └── seed.py              # Demo data seeder
├── migrations/              # Flask-Migrate Alembic migrations
├── tests/
│   ├── conftest.py          # Pytest fixtures (SQLite in-memory)
│   └── test_app.py          # 25 automated tests
├── .github/
│   └── workflows/
│       └── ci-cd.yml        # GitHub Actions pipeline
├── Dockerfile               # Multi-stage Docker build
├── docker-compose.yml       # MySQL + Flask + Seed services
├── .dockerignore
├── .env.example
├── config.py                # Dev / Test / Prod configurations
├── requirements.txt
└── run.py                   # App entry point
```

---

## 🛰️ Real-Time Waste Truck GPS Tracking

EcoTrack includes built-in **Real-Time Waste Truck GPS Tracking** using the **Browser Geolocation API** (from the collection staff's smartphone or browser — no external hardware GPS device required) and **Leaflet.js + OpenStreetMap**.

### End-to-End Workflow
1. **Staff Starts Pickup**: On the Staff Dashboard (`/staff/dashboard`) or Task Detail page, the assigned collector clicks **Start Pickup & Enable GPS**.
2. **Browser GPS Capture**: The browser requests location permission (`navigator.geolocation`) and captures real latitude/longitude coordinates.
3. **Live Backend Sync**: Coordinates are sent every ~7 seconds to `POST /api/tracking/update`, validated, and stored in the `truck_locations` table with `staff_id`, `request_id`, `latitude`, `longitude`, `tracking_status`, and `timestamp`.
4. **Citizen Live Map**: On `/citizen/dashboard` and `/citizen/requests/<id>`, citizens see **Track My Waste Pickup** with their truck marker, pickup destination marker, status (`Waiting for Assignment` → `Truck Assigned` → `Truck On The Way` → `Pickup In Progress` → `Completed`), and last updated time.
5. **Admin Fleet Map**: On `/admin/dashboard`, administrators monitor all active trucks simultaneously in the **Fleet Tracking** section and inspect individual truck details.
6. **Auto-Stop on Completion**: Clicking **Complete Pickup** (or transitioning a request to `completed` / `cancelled` / `rejected`) immediately stops GPS tracking and removes the truck from the active fleet map.

### Tracking REST API Endpoints
| Endpoint | Method | Role | Description |
|----------|--------|------|-------------|
| `/api/tracking/start` | `POST` | `staff` | Start tracking session for an assigned active task |
| `/api/tracking/update` | `POST` | `staff` | Store validated GPS coordinates (`latitude`, `longitude`) |
| `/api/tracking/stop` | `POST` | `staff`, `admin` | Stop tracking and optionally mark pickup completed |
| `/api/tracking/request/<id>` | `GET` | `citizen` (own), `staff` (assigned), `admin` | Latest truck location, destination, and pickup status |
| `/api/tracking/request/<id>/history` | `GET` | `citizen` (own), `staff` (assigned), `admin` | Historical GPS breadcrumbs for a request |
| `/api/tracking/fleet` | `GET` | `admin` | All currently active collection trucks |

### HTTPS Requirement & Localhost Development Exception
- **Production**: Modern browsers strictly require a **secure context (`https://`)** for `navigator.geolocation`. In production deployments, serve EcoTrack behind HTTPS (e.g., Nginx/Caddy/Cloud Load Balancer with TLS).
- **Local Development**: Browsers explicitly treat `http://localhost` and `http://127.0.0.1` as secure contexts, allowing real GPS permission prompts and Geolocation API testing without TLS certificates.

---

## 🧪 Running Tests

Tests use **SQLite in-memory** — no MySQL needed.

```bash
# Local (requires Python 3.11 + pip install -r requirements.txt)
python -m pytest tests/ -v

# With coverage
python -m pytest tests/ -v --cov=app --cov-report=term-missing

# Inside Docker
docker compose exec web python -m pytest tests/ -v
```

**Test coverage:**
- ✅ Health endpoint
- ✅ Public pages (index, segregation guide)
- ✅ Auth flows (register, login, logout)
- ✅ Role-based access control (citizen/admin/staff redirect)
- ✅ Citizen features (new request, request list, complaints)
- ✅ Admin features (dashboard, request management, reports)
- ✅ 404 handling

---

## 🐳 Docker Commands

```bash
# Start everything (detached)
docker compose up --build -d

# View logs
docker compose logs -f web

# Run database migrations manually
docker compose exec web flask --app run init-db

# Seed demo data
docker compose --profile seed run --rm seed

# Stop everything
docker compose down

# Full reset (removes DB volume too)
docker compose down -v
```

---

## ⚙️ Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Flask session signing key | *required* |
| `DATABASE_URL` | SQLAlchemy connection string | Required for Vercel deployments |
| `FLASK_ENV` | `development` / `production` / `testing` | `production` |
| `MYSQL_ROOT_PASSWORD` | MySQL root password | `rootpass` |
| `MYSQL_DATABASE` | Database name | `ecotrack_db` |
| `MYSQL_USER` | MySQL application user | `ecotrack` |
| `MYSQL_PASSWORD` | MySQL application password | `ecotrack_pass` |
| `MAIL_SERVER` | SMTP server (optional) | — |
| `MAIL_USERNAME` | SMTP username (optional) | — |
| `MAIL_PASSWORD` | SMTP password (optional) | — |

---

## 🔄 CI/CD Pipeline

```
Push to main/develop
       │
       ▼
  ┌──────────┐
  │  Lint    │  flake8 syntax + undefined names
  └────┬─────┘
       │
       ▼
  ┌──────────┐
  │  Test    │  pytest (25 tests, SQLite in-memory)
  └────┬─────┘
       │
       ▼
  ┌──────────┐
  │  Build   │  docker buildx (multi-stage, cached)
  └────┬─────┘
       │
  (main only)
       │
       ▼
  ┌──────────┐    ┌────────────┐
  │  Push    │    │  Deploy    │
  │ Docker   │    │  Render    │
  │   Hub    │    │ (webhook)  │
  └──────────┘    └────────────┘
```

**GitHub Secrets needed for full pipeline:**

| Secret | Purpose |
|--------|---------|
| `DOCKER_USERNAME` | Docker Hub username |
| `DOCKER_PASSWORD` | Docker Hub access token |
| `RENDER_DEPLOY_HOOK_URL` | Render deploy hook URL |

> Tests and Docker build run without any secrets configured.

---

## Vercel deployment (persistent data required)

Do not merge/deploy this change until you have a working external database and have reviewed any existing data you need to preserve. Previous deployments automatically seeded isolated temporary SQLite files; these may already contain different histories. They are not a reliable backup and this version does not attempt to overwrite or silently migrate them.

1. Provision a persistent MySQL or PostgreSQL database for EcoTrack. Use the provider's TLS-enabled connection URL (e.g. `postgresql://user:password@host/db?sslmode=require`).
2. Set `DATABASE_URL` and a shared random `SECRET_KEY` (at least 32 characters) in Vercel project environment variables, including Preview if testing previews. Keep secrets out of GitHub. Use a separate database for previews.
3. From a trusted local checkout, configure the same variables locally using a private .env or your shell. Install requirements and run `python -m flask --app run init-db` against the intended database. This creates missing tables only. For existing databases, back up and review the schema before changing it; create_all does not migrate existing columns.
4. For a disposable demo database only, set `ALLOW_DEMO_SEED=1` and run `python -m database.seed` once. The seeder refuses non-empty databases; never seed a real production database with public demo accounts. For real operation, create an administrator privately and use unique credentials.
5. Review and deploy the fix branch after successful CI checks. Verify /health, login, pickup, assignment, GPS/QR, completion and reward consistency in an isolated preview, then approve production deployment.

The API fails clearly without a persistent database URL and strong shared key, and it never seeds or recreates tables on cold starts.

## 🌍 Deployment (Render)

1. Create a **Web Service** on [Render](https://render.com) pointing to this repo
2. Set the **Dockerfile** as the build method
3. Add all environment variables from the table above
4. Create a **PostgreSQL** or **MySQL** add-on and set `DATABASE_URL`
5. Copy the deploy hook URL → add as `RENDER_DEPLOY_HOOK_URL` secret in GitHub

---

## 🗺️ SDG Alignment

This project contributes to **UN Sustainable Development Goal 11** — *Sustainable Cities and Communities* by:
- Enabling efficient door-to-door waste collection scheduling
- Tracking waste diversion (dry/wet/hazardous) with quantity analytics
- Gamifying citizen participation via Eco Points and leaderboards
- Providing ward-level analytics for urban planners

---

## 🤝 Contributing

1. Fork the repo
2. Create a feature branch: `git checkout -b feature/your-feature`
3. Run tests: `python -m pytest tests/ -v`
4. Commit: `git commit -m "feat: add your feature"`
5. Push and open a PR

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">Built with 💚 as a college DevOps mini-project</p>
