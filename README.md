# 🛡️ AI Financial Audit System

A production-grade, AI-powered financial tracking platform for **continuous audit automation**. This system ingests financial transaction data, runs machine learning models (anomaly detection + fraud classification), generates risk scores, triggers alerts, and provides a full dashboard for auditors to review, investigate, and report on financial activity.

**Not tied to any specific organization** — this is a generic, reusable platform deployable anywhere.

---

## ✨ Key Features

- **Automated Anomaly Detection** — Isolation Forest, LOF unsupervised models
- **Fraud Classification** — XGBoost, LightGBM, Random Forest supervised models
- **Risk Scoring Engine** — Composite 0–100 risk scores with auto-classification
- **Real-Time Alerts** — Automatic alert generation on suspicious transactions
- **Continuous Audit Checks** — Scheduled and manual audit cycles
- **Full Audit Trail** — Immutable logging of every system action
- **Interactive Dashboard** — 10-page Streamlit UI with charts, filters, and actions
- **RESTful API** — FastAPI with JWT auth, RBAC, pagination, and OpenAPI docs
- **File Upload** — CSV and Excel transaction ingestion with validation
- **Report Generation** — CSV and Excel export
- **Role-Based Access** — Admin, Auditor, Viewer roles
- **Docker-Ready** — Full docker-compose stack with PostgreSQL, Redis, Nginx

---

## 🏗️ Architecture

```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐
│  Streamlit   │────▶│   FastAPI     │────▶│  PostgreSQL  │
│  Dashboard   │     │   REST API   │     │   Database   │
│  (Port 8501) │     │  (Port 8000) │     │  (Port 5432) │
└─────────────┘     └──────┬───────┘     └──────────────┘
                           │
                    ┌──────┴───────┐
                    │  ML Pipeline  │
                    │  - Features   │
                    │  - Anomaly    │
                    │  - Fraud      │
                    │  - Risk Score │
                    └──────────────┘
```

**Layers:**
- **Ingestion** — ETL pipeline, file handlers, validation, normalization
- **Features** — Time-based, amount-based, behavioral feature engineering
- **ML** — Anomaly detection, fraud classification, risk scoring, model training
- **Services** — Alerts, audit logging, report generation
- **API** — FastAPI with JWT auth, RBAC, rate limiting, WebSocket
- **Dashboard** — Streamlit with 10 pages, Plotly charts, interactive tables

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL 15+ (or Docker)
- Redis (optional, for background tasks)

### Option 1: Docker (Recommended)

```bash
# Clone the repository
git clone <repo-url> ai_audit_system
cd ai_audit_system

# Copy environment file
cp .env.example .env

# Start all services
docker-compose up -d --build

# Access:
#   Dashboard: http://localhost:8501
#   API Docs:  http://localhost:8000/docs
#   Nginx:     http://localhost (routes to dashboard + API)
```

### Option 2: Local Development

```bash
# 1. Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your PostgreSQL credentials

# 4. Setup database
python scripts/setup_db.py

# 5. Seed sample data
python scripts/seed_data.py

# 6. Train initial ML models
python scripts/train_models.py

# 7. Start API server
uvicorn src.api.app:app --reload --host 0.0.0.0 --port 8000

# 8. Start dashboard (new terminal)
streamlit run src/dashboard/app.py
```

### Default Login Credentials

| Role    | Email                      | Password        |
|---------|----------------------------|-----------------|
| Admin   | admin@auditsystem.com      | Admin@123456    |
| Auditor | auditor@auditsystem.com    | Auditor@123456  |
| Viewer  | viewer@auditsystem.com     | Viewer@123456   |

---

## 📁 Project Structure

```
ai_audit_system/
├── config/                  # App configuration (settings, DB, logging, ML config)
├── src/
│   ├── models.py            # SQLAlchemy ORM models (10 tables)
│   ├── ingestion/           # ETL pipeline, validation, normalization
│   ├── features/            # Feature engineering (time, amount, behavioral)
│   ├── ml/                  # ML models (anomaly, fraud, risk, training, evaluation)
│   ├── services/            # Alert engine, audit logger, report builder
│   ├── api/                 # FastAPI (routes, middleware, schemas, WebSocket)
│   └── dashboard/           # Streamlit (10 pages, components, charts)
├── database/                # Migrations (Alembic), seeds
├── tests/                   # Unit, integration, e2e tests
├── scripts/                 # Setup, seed, train scripts
├── docker/                  # Dockerfiles, nginx config
├── docker-compose.yml
├── Makefile
├── requirements.txt
└── README.md
```

---

## 🖥️ Dashboard Pages

1. **📊 Dashboard** — KPIs, risk distribution, trends, recent activity
2. **💳 Transactions** — Searchable/filterable table, detail view, review actions
3. **🔔 Alerts** — Active alerts, acknowledge, resolve, mark false positive
4. **📋 Audit Log** — Complete audit trail + continuous audit checks
5. **📤 Upload** — CSV/Excel upload, manual entry, sample data generator
6. **🤖 Model Training** — Train, evaluate, and deploy ML models
7. **📈 Analytics** — Trends, distributions, heatmaps, summary stats
8. **👥 Users** — User management (Admin only)
9. **👤 Profile** — View profile, change password
10. **⚙️ Settings** — System settings, user preferences

---

## 🔌 API Endpoints

Full API documentation is auto-generated at `/docs` (Swagger UI) and `/redoc`.

| Prefix                    | Description                        |
|---------------------------|------------------------------------|
| `/api/v1/auth`            | Login, register, JWT management    |
| `/api/v1/users`           | User CRUD (Admin only)             |
| `/api/v1/transactions`    | Transaction CRUD, upload, review   |
| `/api/v1/alerts`          | Alert management                   |
| `/api/v1/audit`           | Audit logs and continuous checks   |
| `/api/v1/reports`         | Report generation                  |
| `/api/v1/ml`              | ML model training and deployment   |
| `/api/v1/analytics`       | Dashboard KPIs, trends, charts     |
| `/api/v1/settings`        | System and user settings           |
| `/ws/live`                | WebSocket real-time streaming      |
| `/health`                 | Health check                       |
| `/ready`                  | Readiness check (DB connectivity)  |

---

## 🤖 ML Pipeline

### Feature Engineering
- **Time-based:** hour, day of week, days since last transaction, frequency windows
- **Amount-based:** z-scores (global + per-category), percentiles, rolling stats
- **Behavioral:** unusual time flags, rapid succession detection, velocity
- **Categorical:** label encoding for category, currency, source

### Models
- **Unsupervised:** Isolation Forest (primary), Local Outlier Factor
- **Supervised:** XGBoost (primary), LightGBM, Random Forest
- **Risk Scoring:** Weighted combination of anomaly + fraud scores → 0–100

### Training Pipeline
1. Data validation and cleaning
2. Feature engineering (20+ features)
3. Time-based train/test split
4. Class imbalance handling (SMOTE)
5. Cross-validation (TimeSeriesSplit)
6. Model evaluation (precision, recall, F1, ROC-AUC)
7. Model versioning and saving (joblib)
8. Deployment to production

---

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=src --cov-report=html

# Run specific test suites
pytest tests/unit/ -v
pytest tests/integration/ -v
pytest tests/e2e/ -v
```

---

## 🐳 Docker

```bash
# Start all services
make docker-up

# Stop all services
make docker-down

# Services:
#   db        - PostgreSQL 15
#   redis     - Redis 7
#   api       - FastAPI (port 8000)
#   dashboard - Streamlit (port 8501)
#   worker    - Celery worker
#   nginx     - Reverse proxy (port 80)
```

---

## 🔒 Security

- Passwords hashed with **bcrypt** (12 rounds)
- JWT access tokens (24h expiry) + refresh tokens (7 days)
- Role-based access control (Admin, Auditor, Viewer)
- Rate limiting (60 req/min per IP)
- CORS middleware
- SQL injection prevention via SQLAlchemy ORM
- Complete audit trail for all actions

---

## 📋 Make Commands

```bash
make install        # Install dependencies
make dev            # Install dev dependencies
make test           # Run tests
make lint           # Run linter
make format         # Format code
make migrate        # Run database migrations
make seed           # Seed database with sample data
make train          # Train ML models
make run-api        # Run FastAPI server
make run-dashboard  # Run Streamlit dashboard
make docker-up      # Start all containers
make docker-down    # Stop all containers
make clean          # Clean temporary files
```

---

## 📄 License

MIT License. This is a generic, non-organizational financial audit automation platform.
