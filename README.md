# SunTrack — Multi-Company Solar Business Management SaaS

![React](https://img.shields.io/badge/React-19.3-61DAFB?logo=react&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-8.4-646CFF?logo=vite&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0+-D71F00?logo=sqlalchemy&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-psycopg3-4169E1?logo=postgresql&logoColor=white)
![Alembic](https://img.shields.io/badge/Migrations-Alembic-142B4A)

**SunTrack** is a full-stack, multi-tenant Solar Business Management SaaS platform designed for solar EPC and installation companies. It combines a public solar company discovery portal, a private multi-tenant Company Admin Workspace, and an authenticated Customer Portal in one cohesive system.

Repository: [https://github.com/rukminiraut412/SunTrack](https://github.com/rukminiraut412/SunTrack)

---

## Table of Contents

- [Project Overview](#project-overview)
- [Problem Statement](#problem-statement)
- [Key Features](#key-features)
- [User Roles](#user-roles)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Project Folder Structure](#project-folder-structure)
- [Prerequisites](#prerequisites)
- [Local Installation & Setup (Windows PowerShell)](#local-installation--setup-windows-powershell)
- [Environment Variable Setup (`.env.example`)](#environment-variable-setup-envexample)
- [Database Setup & Alembic Migrations](#database-setup--alembic-migrations)
- [Running the Application](#running-the-application)
- [API Documentation (Swagger & Endpoint Groups)](#api-documentation-swagger--endpoint-groups)
- [Payment Integration (Manual & Company-Scoped Razorpay)](#payment-integration-manual--company-scoped-razorpay)
- [Cloudinary File Storage](#cloudinary-file-storage)
- [Security Features](#security-features)
- [Deployment Guide (Render + PostgreSQL + Vercel)](#deployment-guide-render--postgresql--vercel)
- [Testing Instructions](#testing-instructions)
- [Screenshots (Placeholders)](#screenshots-placeholders)
- [Future Enhancements](#future-enhancements)
- [Author & Contributors](#author--contributors)

---

## Project Overview

SunTrack unifies three dedicated interfaces on top of a FastAPI + PostgreSQL multi-tenant backend:

1. **Public Website (`/`, `/companies`, `/companies/:companyId`, `/enquiry`)**: Prospective solar buyers browse registered solar companies by city and service category, inspect company profiles, and submit installation enquiries with site photos—without creating an account first.
2. **Private Company Admin Portal (`/portal/*`)**: Registered solar companies sign in with role-scoped JWT authentication to manage their isolated customers, employees, enquiries, scheduled site visits, versioned quotations, installation projects, manual/online payments, notifications, and settings.
3. **Private Customer Portal (`/customer`, `/customer-access/:accessToken`)**: Customers authenticate via their unique secure portal link token (or registered email/phone + access token) to track enquiries, respond to quotations, monitor scheduled site visits and engineering milestones, submit payment proof, download/print receipts, and contact their chosen solar company.

---

## Problem Statement

Residential and commercial solar installation businesses frequently manage customer leads in spreadsheets, send static PDF quotes over messaging apps, schedule site surveys informally, and reconcile bank transfers manually. Customers lack visibility into installation timelines and payment verification status, while platforms serving multiple EPC companies risk accidental cross-company data exposure.

SunTrack solves this by providing:
- A structured enquiry-to-installation pipeline (`Enquiry -> Site Visit -> Versioned Quotation -> Accepted Project -> Milestones -> Payments & Receipts`).
- Strict database-backed isolation (`company_id` and `customer_id` scoping enforced from verified JWT claims).
- Transparent customer self-service without requiring cumbersome upfront signup before enquiry submission.

---

## Key Features

### Public Marketplace & Lead Capture
- Search and filter active solar companies by company name, city/location, and service types (`Residential`, `Commercial`, `Industrial`, etc.).
- Public company profile pages showing services, installation types, description, logo, and contact details.
- Direct solar enquiry form with up to 5 validated site photos (`JPG`, `PNG`, `WEBP`), returning a unique enquiry reference ID and private customer portal access link/token inside a single atomic transaction.

### Company Admin Portal
- **Dashboard (`Home`)**: Real-time summary counts for Total Customers, New Enquiries, Pending Quotations, and Active Projects plus quick actions.
- **Customer Management**: Create, search, filter (`Active Only` / `Include Inactive`), edit, view related history, safely deactivate/reactivate customers (preserving financial and audit records), and publish direct customer portal announcements.
- **Employee Management**: Create, edit, activate/deactivate team members and independently assign engineers to enquiries, site visits, and projects.
- **Enquiry Management**: Filter by status (`New`, `Contacted`, `Converted`, `Rejected`), inspect customer details and authenticated site photos, update status, and trigger site visits or quotations.
- **Site Visit Scheduling**: Schedule site visits, assign survey engineers, reschedule, complete with outcome notes, or cancel with customer notifications.
- **Quotation Builder & Versioning**: Calculate line items, structure/installation cost, additional charges, tax/GST, and discounts on the backend; track immutable revision snapshots (`v1`, `v2`, ...); print proposals; and send quotations to customers.
- **Project & Milestone Tracking**: Create projects from accepted quotations (preventing duplicate project creation), assign installation engineers independently of site-visit engineers, toggle installation milestones, compute completion percentages, and post progress updates with attachments.
- **Payment Management**: Configure bank/UPI manual instructions and optional company-specific Razorpay credentials; create installment requests; verify submitted UPI/Bank Transfer/Cash payment proofs (`Approve`, `Reject`, `Refund`, `Status Override`); send payment reminders; and issue printable receipts.
- **Company Settings & Notifications**: Manage company profile, upload company logo, update admin user profile, change password, inspect notifications, and mark notifications read.

### Customer Portal
- **Overview Dashboard**: Summarizes selected solar company details, latest enquiry/site visit/quotation/project status, payment totals, and unread notifications.
- **My Enquiry & Site Visits**: View original enquiry details, uploaded site photos, and scheduled/rescheduled/completed/cancelled site visits with assigned survey engineer names.
- **My Quotations**: Inspect itemized costs and specifications, print/save proposals, and `Accept` or `Reject` sent quotations.
- **My Project**: Track assigned installation engineer, milestone progress bar, checklist, and timestamped company progress updates.
- **My Payments & Receipts**: View payment schedule and history, company bank/UPI details, manual payment proof upload (`JPG`, `PNG`, `WEBP`, `PDF`), dynamic Razorpay online checkout availability check (falling back cleanly to manual instructions when unconfigured), and printable receipts.
- **Updates & Contact Company**: Read categorized notifications (`read`/`unread` sync) and send messages directly to the company admin.

---

## User Roles

| Role | Authentication Mechanism | Portal Access | Isolation & Scope |
| :--- | :--- | :--- | :--- |
| **Public User** | Unauthenticated | `/`, `/companies`, `/companies/:companyId`, `/enquiry`, `/enquiry/:companyId`, `/enquiry-success` | Reads only active public company listings and submits new enquiries. |
| **Company Admin (`company_admin`)** | Email + `bcrypt` password -> JWT (`role: company_admin`, `company_id`) | `/portal/*` | Full management within their own `company_id`. Cannot access other companies or inactive company accounts. |
| **Customer (`customer`)** | Unique secure `access_token` link (`/customer-access/:accessToken`) or Email/Contact + `access_token` (`/customer-login`) -> JWT (`role: customer`, `company_id`, `customer_id`) | `/customer/*` | Strictly scoped to their own `customer_id` within their selected `company_id`. Rejected from `/api/company/*` routes. |

---

## Technology Stack

### Frontend (`frontend/`)
- **Framework & Build**: React `^19.3.1`, Vite `^8.4.0`
- **Routing**: React Router DOM `^7.18.7`
- **Styling & Icons**: Plain CSS (`frontend/src/styles/global.css`), Lucide React `^1.91.0`, Google Font `Inter`
- **State & Networking**: React Context (`AppContext`) + centralized `fetch` API client (`frontend/src/utils/apiClient.js`)
- **Linting**: `oxlint` `^1.94.0`

### Backend (`backend/`)
- **Framework & Server**: FastAPI `>=0.115.0`, Uvicorn (`uvicorn[standard]>=0.32.0`)
- **ORM & Migrations**: SQLAlchemy `>=2.0.36`, Alembic `>=1.14.0`, PostgreSQL (`psycopg[binary]>=3.2.4`)
- **Validation & Settings**: Pydantic `>=2.10.0`, `pydantic-settings>=2.7.0`, `email-validator>=2.2.0`, `python-dotenv>=1.0.1`
- **Security & Crypto**: PyJWT `>=2.10.0`, `bcrypt>=4.2.0`, `cryptography>=44.0.0` (Fernet), `python-multipart>=0.0.18`
- **External Integrations**: `httpx>=0.28.0` (signed Cloudinary REST uploads/fetches & company-scoped Razorpay Orders/Payments APIs)
- **Testing**: `pytest>=8.3.0` (in `requirements-dev.txt`)

---

## System Architecture

```mermaid
flowchart LR
    U["Public User / Admin / Customer<br/>React 19 + Vite UI"] -->|HTTPS / REST + Bearer JWT| API["FastAPI Backend<br/>Rate Limiter + CORS + RBAC"]
    API -->|SQLAlchemy 2 + psycopg3| DB[("PostgreSQL<br/>suntrack_db (17 tables)")]
    API -->|Signed Upload & Delivery| CLD["Cloudinary Object Storage<br/>(or local uploads/ in dev)"]
    API -->|Per-Company Encrypted Keys| RZP["Razorpay Orders & Webhooks"]
    RZP -->|HMAC-SHA256 Webhook| API
```

- **Strict Multi-Tenancy**: Every tenant table carries `company_id` (and customer-scoped tables carry `customer_id`). Authorization derives `company_id` and `customer_id` exclusively from verified JWT claims rather than request parameters.
- **Database Schema**: Managed by Alembic migrations (`0001_initial_schema` through `0010_customer_is_active`), covering `companies`, `company_users`, `company_payment_settings`, `customers`, `employees`, `enquiries`, `site_visits`, `quotations`, `quotation_versions`, `projects`, `project_updates`, `payments`, `payment_transactions`, `razorpay_orders`, `razorpay_webhook_events`, `notifications`, and `media_assets`.

---

## Project Folder Structure

```text
SunTrack/
├── .gitignore
├── README.md
├── backend/
│   ├── .env.example
│   ├── .gitignore
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/               # 0001_initial_schema.py .. 0010_customer_is_active.py
│   ├── app/
│   │   ├── main.py                 # FastAPI app factory, CORS, lifespan, 15 routers
│   │   ├── core/
│   │   │   ├── config.py           # Pydantic BaseSettings + Neon URL normalization & startup validation
│   │   │   ├── crypto.py           # Fernet encryption for company Razorpay secrets
│   │   │   ├── logging_config.py   # Structured stdout logger (secret-safe)
│   │   │   ├── rate_limit.py       # Sliding-window HTTP 429 rate limiter
│   │   │   └── security.py         # bcrypt hashing & JWT creation/guards
│   │   ├── database/
│   │   │   ├── base.py
│   │   │   └── connection.py       # Pooled SQLAlchemy engine & get_db dependency
│   │   ├── models/                 # company.py, customer.py, operations.py, payment.py
│   │   ├── routes/                 # auth, public, customers, employees, enquiries, site_visits,
│   │   │                           # quotations, projects, payments, notifications, settings,
│   │   │                           # customer_portal, uploads, webhooks, health
│   │   ├── schemas/                # Pydantic request/response contracts
│   │   └── services/               # Transactional business logic, storage & gateway adapters
│   ├── tests/                      # 20 pytest suites
│   └── uploads/                    # Local non-production fallback directory
└── frontend/
    ├── .env.example
    ├── .gitignore
    ├── .oxlintrc.json
    ├── index.html
    ├── package.json
    ├── vercel.json                 # SPA fallback rewrites preserving static assets
    ├── vite.config.js
    └── src/
        ├── App.jsx                 # Route definitions & ProtectedRoute / CustomerProtectedRoute
        ├── main.jsx
        ├── components/             # Sidebar, Topbar, CustomerSidebar, CustomerTopbar,
        │                           # ProtectedImage, DataTable, Modal, DemoPaymentModal, etc.
        ├── context/                # AppContext.jsx, useApp.js
        ├── data/                   # sampleData.js (UI option constants / unauthenticated fallback)
        ├── layouts/                # PublicLayout, AppLayout, CustomerLayout
        ├── pages/                  # Public pages, Auth pages, Company Admin pages, customer/*
        ├── styles/                 # global.css
        └── utils/                  # apiClient.js, formatters.js, demoPaymentGateway.js
```

---

## Prerequisites

- **Python**: `3.11+` (project verified on Python `3.14.3`)
- **Node.js & npm**: Node.js `20+` and npm `10+` (project verified on Node `v24.14.0` / npm `11.9.0`)
- **PostgreSQL**: PostgreSQL `14+` with `psql` or pgAdmin
- **Git**
- *(Optional)* **Cloudinary account** for cloud media uploads and **company-specific Razorpay merchant credentials** for online checkout

---

## Local Installation & Setup (Windows PowerShell)

### 1. Clone the Repository

```powershell
git clone https://github.com/rukminiraut412/SunTrack.git
cd SunTrack
```

### 2. Backend Installation

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
```

> Use `pip install -r requirements.txt` for production-only runtime dependencies without `pytest`.

### 3. Frontend Installation

Open a new PowerShell window (or return to repo root):

```powershell
cd frontend
npm install
```

---

## Environment Variable Setup (`.env.example`)

> **Security Warning:** Never commit `.env` files, real database URLs, JWT secrets, Cloudinary API secrets, or Razorpay keys to GitHub. Both `.gitignore` files exclude `.env` automatically.

### Backend (`backend/.env`)

Copy the template:

```powershell
cd backend
Copy-Item .env.example .env
```

Generate secure random secrets in PowerShell using Python inside the backend `venv`:

```powershell
# Generate JWT_SECRET_KEY
.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"

# Generate RAZORPAY_ENCRYPTION_KEY (store permanently; required to decrypt saved company keys)
.\venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Reference of all variables defined in `backend/.env.example`:

| Variable | Description | Example / Notes |
| :--- | :--- | :--- |
| `APP_NAME` | FastAPI application title | `SunTrack API` |
| `APP_VERSION` | API semantic version | `0.1.0` |
| `ENVIRONMENT` | Runtime environment (`development` or `production`) | Enforces stricter production rules (such as Cloudinary requirement) |
| `DEBUG` | FastAPI debug flag | `false` |
| `DATABASE_URL` | PostgreSQL SQLAlchemy URL (`postgres://`, `postgresql://`, or `postgresql+psycopg://` normalized automatically) | `postgresql+psycopg://<user>:<password>@localhost:5432/suntrack_db` |
| `DB_POOL_SIZE` | SQLAlchemy connection pool size | `5` |
| `DB_MAX_OVERFLOW` | Max overflow connections above pool size | `10` |
| `DB_POOL_TIMEOUT` | Seconds to wait for a pooled connection | `10` |
| `DB_POOL_RECYCLE` | Connection recycle interval in seconds | `300` |
| `DB_CONNECT_TIMEOUT` | PostgreSQL TCP connect timeout in seconds | `5` |
| `JWT_SECRET_KEY` | Signing secret for company/customer JWTs | Strong random secret |
| `JWT_ALGORITHM` | JWT HMAC algorithm | `HS256` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | JWT lifetime in minutes | `60` |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `CORS_ALLOW_METHODS` | Explicit HTTP methods allowed by CORS | `GET,POST,PUT,PATCH,DELETE,OPTIONS` |
| `CORS_ALLOW_HEADERS` | Explicit request headers allowed by CORS | `Authorization,Content-Type,Accept,Origin,X-Requested-With` |
| `RATE_LIMIT_ENABLED` | Enables per-IP rate limits | `true` |
| `RATE_LIMIT_WINDOW_SECONDS` | Sliding window duration in seconds | `60` |
| `RATE_LIMIT_COMPANY_LOGIN_MAX` | Max company login requests per window | `10` |
| `RATE_LIMIT_CUSTOMER_LOGIN_MAX` | Max customer login requests per window | `10` |
| `RATE_LIMIT_CUSTOMER_ACCESS_MAX` | Max customer token-exchange requests per window | `15` |
| `RATE_LIMIT_PUBLIC_ENQUIRY_MAX` | Max public enquiry submissions per window | `10` |
| `TRUST_PROXY_HEADERS` | Trust `X-Forwarded-For` behind reverse proxy | `false` locally; `true` behind Render/load balancer |
| `UPLOAD_DIR` | Local fallback upload directory | `uploads` |
| `MAX_UPLOAD_SIZE_MB` | Maximum file upload size per file (MB) | `10` |
| `CLOUDINARY_CLOUD_NAME` | Cloudinary cloud name | Leave blank for local dev fallback |
| `CLOUDINARY_API_KEY` | Cloudinary API key | Leave blank for local dev fallback |
| `CLOUDINARY_API_SECRET` | Cloudinary API secret | Keep server-side only |
| `RAZORPAY_ENCRYPTION_KEY` | Fernet key encrypting per-company Razorpay secrets | Required when saving/using Razorpay keys |

### Frontend (`frontend/.env`)

```powershell
cd frontend
Copy-Item .env.example .env
```

| Variable | Description | Example |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | FastAPI backend base URL (no trailing slash) | `http://127.0.0.1:8000` |

---

## Database Setup & Alembic Migrations

1. Ensure the local PostgreSQL service is running and create the database:

```powershell
psql -U postgres -c "CREATE DATABASE suntrack_db;"
```

2. Update `DATABASE_URL` inside `backend/.env` with your PostgreSQL credentials.
3. Run Alembic migrations from `backend/`:

```powershell
cd backend
.\venv\Scripts\alembic.exe upgrade head
.\venv\Scripts\alembic.exe current
```

The expected head revision is `0010_customer_is_active (head)`.

---

## Running the Application

### Start the Backend Server

```powershell
cd backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Verify readiness:
- Root metadata: `http://127.0.0.1:8000/`
- Liveness: `http://127.0.0.1:8000/api/health`
- Database readiness (`200 OK` when connected): `http://127.0.0.1:8000/api/ready`

### Start the Frontend Dev Server

```powershell
cd frontend
npm run dev
```

Open [http://localhost:5173](http://localhost:5173) (or `http://127.0.0.1:5173`).

### Build Frontend for Production

```powershell
cd frontend
npm run lint
npm run build
npm run preview
```

---

## API Documentation (Swagger & Endpoint Groups)

Interactive OpenAPI documentation is served automatically by FastAPI when the backend is running:

- **Swagger UI**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`
- **OpenAPI JSON**: `http://127.0.0.1:8000/openapi.json`

The backend exposes **97 OpenAPI paths** grouped cleanly across modules:

| Group | Base Prefix | Capabilities |
| :--- | :--- | :--- |
| **System** | `/`, `/api/health`, `/api/ready` | Service info, liveness, PostgreSQL readiness |
| **Authentication** | `/api/auth/*` | Company registration/login (`/company/register`, `/company/login`, `/me`) and Customer portal access/login (`/customer/access`, `/customer/login`, `/customer/me`, `/customer/verify`) |
| **Public** | `/api/public/*` | Active solar company directory, profiles, public enquiry + site photo submission |
| **Company Customers** | `/api/company/customers*` | Search, create, update, enquiry history, safe deactivate/activate (`PATCH .../deactivate`, `DELETE` soft-deactivates) |
| **Company Employees** | `/api/company/employees*` | Staff CRUD, active/inactive toggle |
| **Company Enquiries** | `/api/company/enquiries*` | List, inspect, update status, assign employee |
| **Company Site Visits** | `/api/company/site-visits*` | Schedule, reschedule, complete, cancel, assign engineer |
| **Company Quotations** | `/api/company/quotations*` | Create, edit, list revision snapshots (`/versions`), send to customer (`/send`) |
| **Company Projects** | `/api/company/projects*` | Create from accepted quotation, update, assign engineers, toggle/add milestones, post updates |
| **Company Payments** | `/api/company/payments*` | Overview, Razorpay status, create requests, approve/reject/refund/status, reminders, receipts |
| **Company Notifications** | `/api/company/notifications*` | List, unread count, mark read/read-all, publish customer announcements (`/announce`) |
| **Company Settings** | `/api/company/settings*` | Profile, logo upload, manual bank/UPI details, admin profile, password change, encrypted Razorpay credentials |
| **Customer Portal** | `/api/customer/*` | Overview, profile, contact company, enquiries, site visits, quotations + respond, projects + updates, payment instructions/gateway status/summary/proof upload/Razorpay order & verify/receipts, notifications |
| **Uploads** | `/api/uploads/*` | Authorized retrieval & short-lived signed Cloudinary URLs (`/signed-url`) |
| **Webhooks** | `/api/webhooks/razorpay*` | Global and company-scoped Razorpay webhook verification & idempotent event ingestion |

---

## Payment Integration (Manual & Company-Scoped Razorpay)

SunTrack is built for **multi-company payments**: each solar company receives funds directly under its own instructions or merchant account rather than sharing one global merchant key.

1. **Manual Payments (UPI / Bank Transfer / Cash)**:
   - Company admins configure UPI ID, Account Holder Name, Bank Name, Account Number, IFSC Code, and transfer instructions in **Settings** or **Payments -> Bank & UPI Settings**.
   - Customers submit paid amount, method, transaction/UTR reference, payment date, and optional receipt proof (`JPG`, `PNG`, `WEBP`, `PDF`).
   - Payments enter `Verification Pending`; only admin **Approve Payment** actions increment `paid_amount` and generate receipts. Partial approvals transition status to `Partially Paid`, and rejections capture a customer-visible reason.
2. **Company-Specific Razorpay Integration**:
   - Under **Settings -> Online Payment Gateway (Razorpay)**, each company can configure separate `test` (`rzp_test_...`) and `live` (`rzp_live_...`) Key IDs, Key Secrets, and Webhook Secrets.
   - Secrets are encrypted at rest with Fernet (`RAZORPAY_ENCRYPTION_KEY`) and never returned in API responses (`has_test_key_secret` booleans only).
   - Before displaying online checkout in `CustomerPayments`, the frontend checks `GET /api/customer/payments/gateway/status`. If Razorpay is not configured/enabled for that company, online checkout is hidden and manual UPI/Bank Transfer/Cash instructions are shown clearly.
   - When configured, orders are created server-side (`POST .../razorpay/order`), checkout signatures are verified server-side via HMAC-SHA256 + Razorpay API checks (`POST .../razorpay/verify`), and webhooks (`payment.captured`, `payment.failed`, `order.paid` at `/api/webhooks/razorpay` or `/api/webhooks/razorpay/{company_id}`) enforce idempotency via `razorpay_webhook_events`.

---

## Cloudinary File Storage

Asset handling in `backend/app/services/storage_service.py` enforces strict company isolation and upload safety:

- **Organized Asset Prefixes**:
  - `companies/{company_id}/enquiries` (`delivery_type="authenticated"` — private)
  - `companies/{company_id}/project_updates` (`delivery_type="authenticated"` — private)
  - `companies/{company_id}/payment_proofs` (`delivery_type="authenticated"` — private)
  - `companies/{company_id}/logos` (`delivery_type="upload"` — public company branding)
- **Pre-Upload Validation**: Checks file extension, MIME type, binary magic-byte signatures, and size limit (`MAX_UPLOAD_SIZE_MB=10`) before accepting uploads (`JPG`, `PNG`, `WEBP` for images/logos; plus `PDF` for documents/payment proofs).
- **Protected Delivery**: Private assets (`enquiries`, `project_updates`, `payment_proofs`) require a valid company or owning customer JWT on `/api/uploads/{category}/{company_id}/{filename}` (or `/signed-url`), rendered in React using [ProtectedImage.jsx](frontend/src/components/ProtectedImage.jsx).
- **Development Fallback**: When Cloudinary credentials are left blank in local `ENVIRONMENT=development`, uploads fall back automatically to `backend/uploads/` while preserving the exact same database `MediaAsset` metadata and authorization checks. In `ENVIRONMENT=production`, Cloudinary credentials are enforced.

---

## Security Features

- **JWT Role & Tenant Isolation**: `company_admin` and `customer` tokens encode role, `company_id`, and (for customers) `customer_id`; cross-company and cross-customer requests return `403 Forbidden`.
- **Active Account Enforcement**: Inactive companies cannot log in (`403`), and customers of inactive companies or deactivated customers cannot exchange access tokens or log in.
- **No Sensitive Credential Leakage**: Passwords (`bcrypt`, 12 salt rounds), customer portal `access_token`s, and Razorpay secrets are excluded from API list/detail responses.
- **Safe Customer Deactivation**: Deactivating or deleting a customer preserves historical enquiries, quotations, projects, payments, notifications, and uploaded files instead of cascading deletes.
- **Sliding-Window Rate Limiting**: Configurable per-IP HTTP `429 Too Many Requests` limits on `/api/auth/company/login`, `/api/auth/customer/login`, `/api/auth/customer/access`, and `/api/public/enquiries`.
- **Strict CORS Policy**: Explicit allow-lists for `CORS_ORIGINS`, `CORS_ALLOW_METHODS`, and `CORS_ALLOW_HEADERS` (no wildcard `*` methods or headers).

---

## Deployment Guide (Render + Neon PostgreSQL + Vercel)

> Note: Frontend SPA routing is pre-configured in [frontend/vercel.json](frontend/vercel.json). Backend configuration is entered directly in Render's Web Service dashboard.

### 1. Neon PostgreSQL
1. Provision a Neon PostgreSQL database and copy the connection string (including `?sslmode=require`).
2. SunTrack accepts `postgres://...`, `postgresql://...`, and `postgresql+psycopg://...` URLs and automatically normalizes them to SQLAlchemy's `postgresql+psycopg://` (`psycopg3`) dialect while preserving URL-encoded credentials and query parameters.
3. For Alembic schema migrations, run `alembic upgrade head` against Neon's direct (unpooled) connection string when using PgBouncer poolers for runtime queries.

### 2. Backend on Render (Web Service)
- **Root Directory**: `backend`
- **Build Command**:
  ```bash
  pip install -r requirements.txt
  ```
- **Pre-Deploy Command** (recommended):
  ```bash
  alembic upgrade head
  ```
- **Start Command**:
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1
  ```
- **Health Check Path**: `/api/ready`
- **Required Environment Variables** (validated strictly on boot when `ENVIRONMENT=production`):
  - `ENVIRONMENT=production`
  - `DEBUG=false`
  - `DATABASE_URL` (Neon connection string with `?sslmode=require`)
  - `DB_POOL_RECYCLE=300`
  - `JWT_SECRET_KEY` (strong random secret, minimum 32 characters)
  - `RAZORPAY_ENCRYPTION_KEY` (permanent Fernet key; required on startup even if companies only use manual payments)
  - `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`
  - `CORS_ORIGINS` (your deployed Vercel URL, e.g. `https://your-app.vercel.app`)
  - `TRUST_PROXY_HEADERS=true`
- *Scaling Note*: Keep `--workers 1` while using the built-in in-memory rate limiter in `app/core/rate_limit.py`; multi-worker/multi-instance scaling requires shared Redis or reverse-proxy rate limits.

### 3. Frontend on Vercel
- **Root Directory**: `frontend`
- **Framework Preset**: `Vite`
- **Build Command**: `npm run build`
- **Output Directory**: `dist`
- **Environment Variable**:
  - `VITE_API_BASE_URL=https://<your-render-backend-domain>`
- **SPA Routing & Cold Starts**: [frontend/vercel.json](frontend/vercel.json) rewrites all non-asset routes (`/`, `/login`, `/customer-access/:accessToken`, `/portal/*`, etc.) to `/index.html` while keeping `/assets/*`, `/favicon.svg`, and `/icons.svg` intact. [apiClient.js](frontend/src/utils/apiClient.js) uses a 45-second default timeout (60 seconds for file uploads) to tolerate sleeping Render instance wakeups.

---

## Testing Instructions

### Backend Verification

```powershell
# 1. Compile check all backend Python modules and tests
cd backend
.\venv\Scripts\python.exe -m compileall app tests -q

# 2. Run the full automated test suite (requires PostgreSQL reachable via DATABASE_URL)
.\venv\Scripts\python.exe -m pytest -q
```

Test coverage across `backend/tests/` spans 20 test files (`61 passed` in full run), including auth, customer auth, security hardening, production readiness (Neon URL normalization, startup validation, proxy rate limits), public/enquiries, customers, employees, site visits, quotations, projects, project updates, payments, notifications, settings, customer portal, Razorpay signature/webhook verification, and Cloudinary storage tests (external Cloudinary/Razorpay HTTP calls mocked in unit/integration tests unless explicitly testing credentials).

### Frontend Verification

```powershell
cd frontend
npm run lint
npm run build
```

---

## Screenshots (Placeholders)

Add screenshots under `docs/screenshots/` and link them below:

| Screen | Placeholder |
| :--- | :--- |
| Public Homepage & Company Explorer | `![Public Explorer](docs/screenshots/public-explore.png)` |
| Company Admin Dashboard & Enquiries | `![Admin Dashboard](docs/screenshots/admin-dashboard.png)` |
| Printable Quotation Preview | `![Quotation Preview](docs/screenshots/quotation-preview.png)` |
| Customer Portal Payments & Receipts | `![Customer Payments](docs/screenshots/customer-payments.png)` |

---

## Future Enhancements

- Redis-backed distributed rate limiting for horizontal multi-instance scaling
- Automated email/WhatsApp delivery of customer access links, quotation PDFs, and payment reminders
- Multi-user company RBAC (separate manager / engineer / accountant logins inside a company)
- Custom PWA / PDF invoice generator endpoint instead of browser print layout

---

## Author & Contributors

- **Rukmini Raut** — Project Author & Developer ([GitHub @rukminiraut412](https://github.com/rukminiraut412))
