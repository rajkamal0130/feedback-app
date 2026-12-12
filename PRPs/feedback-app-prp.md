# PRP: FeedbackHub

> Implementation blueprint for parallel agent execution

---

## METADATA

| Field | Value |
|-------|-------|
| **Product** | FeedbackHub |
| **Type** | SaaS |
| **Version** | 1.0 |
| **Created** | 2026-12-12 |
| **Complexity** | Medium |
| **Source** | INITIAL.md |

---

## PRODUCT OVERVIEW

**Description:** FeedbackHub lets product teams and small businesses collect customer feedback through a shareable public form, triage it by status, category and tags, and understand it through a feedback analytics dashboard.

**Target User:** Founders, product managers and small SaaS / e-commerce teams.

**Value Proposition:** A lightweight, affordable alternative to heavyweight feedback tools: one link to collect feedback, one inbox to triage it, and one dashboard that shows what customers care about most — set up in minutes.

**MVP Scope:**
- [ ] User registration and login (email/password, JWT)
- [ ] Projects with a unique public feedback form link
- [ ] Public feedback submission (no login, rate-limited)
- [ ] Feedback inbox: status, category, tags, filters, search
- [ ] Analytics dashboard: summary tiles, volume trend, category/status/rating breakdowns, CSV export
- [ ] Admin panel: user management + platform stats

**Out of scope (post-MVP):** voting & comments, embeddable widget, email notifications, screenshot uploads, AI sentiment, team members, payments.

---

## TECH STACK

| Layer | Technology | Skill Reference |
|-------|------------|-----------------|
| Backend | FastAPI + Python 3.11+ | skills/BACKEND.md |
| Frontend | React 18 + TypeScript (strict) + Vite | skills/FRONTEND.md |
| Database | PostgreSQL 16 + SQLAlchemy 2.0 + Alembic | skills/DATABASE.md |
| Auth | JWT (HS256) access + refresh tokens, bcrypt | skills/BACKEND.md |
| UI | Tailwind CSS + shadcn/ui, Recharts for charts | skills/FRONTEND.md |
| Data fetching | TanStack Query + axios | skills/FRONTEND.md |
| Rate limiting | slowapi | skills/BACKEND.md |
| Testing | pytest + pytest-cov, Vitest + React Testing Library | skills/TESTING.md |
| Deployment | Docker + docker-compose + GitHub Actions | skills/DEPLOYMENT.md |

---

## DATABASE MODELS

All tables have `id` (int PK), `created_at`, `updated_at` (timestamptz, server defaults) unless noted.

### User
- email (str, unique, indexed), hashed_password (str), full_name (str), is_active (bool, default true), is_verified (bool, default false), is_admin (bool, default false)
- Relationships: projects (1:N, cascade delete), refresh_tokens (1:N, cascade delete)

### RefreshToken
- user_id (FK → users.id, indexed), token (str, unique, indexed), expires_at (timestamptz), revoked (bool, default false)

### Project
- user_id (FK → users.id, indexed), name (str, max 100), slug (str, unique, indexed, max 120), description (text, nullable), is_active (bool, default true)
- Relationships: feedback (1:N, cascade delete), tags (1:N, cascade delete)

### Feedback
- project_id (FK → projects.id), title (str, max 200), message (text, max 5000)
- category (enum: bug | feature_request | improvement | praise | other, default other)
- rating (smallint, nullable, CHECK 1–5)
- status (enum: new | under_review | planned | in_progress | done | closed, default new)
- submitter_name (str, nullable), submitter_email (str, nullable), source (enum: form | manual)
- Indexes: (project_id, created_at), (project_id, status), (project_id, category)
- Relationships: tags (M:N via feedback_tags)

### Tag
- project_id (FK → projects.id, indexed), name (str, max 50), color (str, hex)
- Unique constraint: (project_id, name)

### FeedbackTag (association table)
- feedback_id (FK → feedback.id, cascade), tag_id (FK → tags.id, cascade); composite PK

---

## MODULES

All endpoints are prefixed with `/api/v1`. All non-public endpoints require a valid access token and enforce ownership (project.user_id == current_user.id), returning 404 for resources the user doesn't own.

### Module 1: Authentication
**Agents:** DATABASE-AGENT + BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /auth/register | Create account (rate-limited) |
| POST | /auth/login | Email/password → access + refresh tokens (rate-limited) |
| POST | /auth/refresh | Rotate refresh token, issue new access token |
| POST | /auth/logout | Revoke refresh token |
| GET | /auth/me | Current user |
| PUT | /auth/me | Update profile (full_name) |
| PUT | /auth/me/password | Change password (requires current password) |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /login | LoginPage | LoginForm, AuthLayout |
| /register | RegisterPage | RegisterForm, AuthLayout |
| /profile | ProfilePage | ProfileForm, ChangePasswordForm |

**Frontend infra:** AuthContext, ProtectedRoute, AdminRoute, axios interceptor that refreshes on 401.

---

### Module 2: Projects
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects | List current user's projects (with feedback counts) |
| POST | /projects | Create project (auto-generate unique slug) |
| GET | /projects/{id} | Get project |
| PUT | /projects/{id} | Update name, description, slug, is_active (409 on slug clash) |
| DELETE | /projects/{id} | Delete project and its feedback |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /projects | ProjectsPage | ProjectCard, EmptyState, CreateProjectButton |
| /projects/new | NewProjectPage | ProjectForm |
| /projects/:id/settings | ProjectSettingsPage | ProjectForm, PublicLinkCopy, DeleteProjectDialog |

---

### Module 3: Feedback
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /public/{slug} | Public project info for the form (404 if inactive) |
| POST | /public/{slug}/feedback | Submit feedback — no auth, rate-limited per IP (10/min) |
| GET | /projects/{id}/feedback | List feedback; filters: status, category, rating, tag_id, from, to, q; paginated |
| POST | /projects/{id}/feedback | Add feedback manually (source = manual) |
| GET | /feedback/{id} | Feedback detail with tags |
| PUT | /feedback/{id} | Update status, category, tag_ids |
| DELETE | /feedback/{id} | Delete feedback |
| GET | /projects/{id}/tags | List tags |
| POST | /projects/{id}/tags | Create tag (409 on duplicate name) |
| DELETE | /tags/{id} | Delete tag |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /f/:slug | PublicFeedbackPage | PublicFeedbackForm, StarRating, CategorySelect, ThankYouState |
| /projects/:id/feedback | FeedbackInboxPage | FeedbackTable, FeedbackFilters, SearchInput, StatusBadge, CategoryBadge, Pagination |
| /feedback/:id | FeedbackDetailPage | StatusSelect, CategorySelect, TagPicker, DeleteFeedbackDialog |

---

### Module 4: Analytics Dashboard
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

All aggregation done in SQL (`COUNT`, `AVG`, `GROUP BY`, `date_trunc`) inside `services/analytics_service.py`. Date filters `from`/`to` default to the last 30 days.

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /projects/{id}/analytics/summary | total, new_in_period, avg_rating, resolved_pct (done + closed), change vs previous period |
| GET | /projects/{id}/analytics/trend?interval=day\|week\|month | `[{date, count}]`, zero-filled |
| GET | /projects/{id}/analytics/breakdown?by=category\|status\|rating | `[{label, value}]` |
| GET | /projects/{id}/analytics/top-tags | `[{label, value}]`, top 10 |
| GET | /projects/{id}/feedback/export | CSV download of filtered feedback |
| GET | /dashboard/overview | Cross-project totals + 10 most recent feedback items |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /dashboard | DashboardPage | StatTile ×4, RecentFeedbackList, ProjectQuickLinks |
| /projects/:id/analytics | ProjectAnalyticsPage | DateRangePicker, StatTile ×4, VolumeLineChart, CategoryBarChart, StatusDonutChart, RatingBarChart, TopTagsList, ExportCsvButton |
| /settings | SettingsPage | AccountSettings |

---

### Module 5: Admin Panel
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

All endpoints require `is_admin = true` (403 otherwise). First admin is created via a CLI script: `python -m app.scripts.create_admin`.

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /admin/users | List users (paginated, search by email/name) |
| PUT | /admin/users/{id} | Set is_active / is_admin (cannot demote or deactivate yourself) |
| GET | /admin/stats | Users, projects, feedback totals + signups per day (30d) |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /admin | AdminDashboardPage | StatTile ×3, SignupsLineChart |
| /admin/users | AdminUsersPage | UsersTable, UserStatusToggle, SearchInput |

---

### Shared / Infrastructure
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /health | Liveness + DB check (no prefix) |

**Shared frontend:** AppLayout (sidebar + topbar), Toaster, ErrorBoundary, LoadingSkeletons, 404 page.

---

## AGENT ASSIGNMENTS

```yaml
DATABASE-AGENT:
  skills: [skills/DATABASE.md]
  outputs:
    - backend/app/database.py
    - backend/app/models/{user,refresh_token,project,feedback,tag}.py
    - backend/alembic/ + initial migration
    - backend/app/scripts/seed.py (demo user, 2 projects, ~200 feedback over 90 days)

BACKEND-AGENT:
  skills: [skills/BACKEND.md]
  outputs:
    - backend/app/{main,config}.py, auth/, schemas/, services/, routers/
    - routers: auth, projects, feedback, public, tags, analytics, dashboard, admin
    - backend/app/scripts/create_admin.py

FRONTEND-AGENT:
  skills: [skills/FRONTEND.md]
  outputs:
    - frontend/ (Vite + TS strict + Tailwind + shadcn/ui + Recharts + TanStack Query + React Router)
    - src/{components,pages,hooks,services,context,types}
    - types in src/types mirror backend Pydantic schemas exactly

DEVOPS-AGENT:
  skills: [skills/DEPLOYMENT.md]
  outputs:
    - backend/Dockerfile, frontend/Dockerfile (nginx), docker-compose.yml (db, backend, frontend)
    - .env.example, .github/workflows/ci.yml (lint, type-check, tests)

TEST-AGENT:
  skills: [skills/TESTING.md]
  outputs:
    - backend/tests/ (conftest with test DB, test_auth, test_projects, test_feedback, test_public, test_analytics, test_admin)
    - frontend tests for forms, ProtectedRoute, analytics charts rendering

REVIEW-AGENT:
  review: [ownership checks, rate limiting, XSS on feedback text, SQL aggregation performance, secrets handling]
```

> Note: `agents/` currently defines ORCHESTRATOR, DATABASE, BACKEND and FRONTEND agents. DEVOPS, TEST and REVIEW roles follow the skill files listed above.

---

## PHASE EXECUTION PLAN

**Phase 1: Foundation (4 agents in parallel)**
- DATABASE-AGENT: all 6 models, Alembic setup + initial migration, database.py, seed script
- BACKEND-AGENT: main.py (CORS, /health, router registration), config.py (pydantic-settings), folder structure, security utils (bcrypt, JWT)
- FRONTEND-AGENT: Vite + TS strict, Tailwind + shadcn/ui init, router, AppLayout, API client with refresh interceptor, AuthContext
- DEVOPS-AGENT: Dockerfiles, docker-compose.yml, .env.example, CI workflow

**Validation Gate 1:** `pip install -r requirements.txt`, `alembic upgrade head`, `npm install`, `docker-compose config`

**Phase 2: Modules (backend + frontend in parallel per module; API contract = Pydantic schemas)**
1. Auth: JWT endpoints + Login/Register/Profile pages
2. Projects: CRUD API + Projects pages
3. Feedback: public + private API, tags + public form, inbox, detail pages
4. Analytics: aggregation service + Dashboard and Project Analytics pages
5. Admin: admin API + Admin pages

Order: Auth first (everything depends on it); then Projects → Feedback → Analytics; Admin can run in parallel with Feedback.

**Validation Gate 2:** `ruff check backend/`, `mypy backend/app`, `npm run lint`, `npm run type-check`

**Phase 3: Quality (3 agents in parallel)**
- TEST-AGENT: pytest + RTL tests, 80%+ backend coverage
- REVIEW-AGENT: security audit (ownership, rate limits, XSS, secrets), query performance review
- RESEARCH-AGENT: validate analytics queries and chart UX against best practices

**Final Validation:** full test suite, docker build, health check, seed data renders on analytics page

---

## VALIDATION GATES

| Gate | Commands |
|------|----------|
| 1 | `alembic upgrade head`, `npm install`, `docker-compose config` |
| 2 | `ruff check backend/`, `mypy backend/app`, `npm run lint`, `npm run type-check` |
| 3 | `pytest backend/tests --cov=app --cov-fail-under=80`, `npm test -- --run` |
| Final | `docker-compose up -d --build`, `curl localhost:8000/health`, `curl localhost:8000/docs` |

---

## ACCEPTANCE CRITERIA

### Authentication
- [ ] Register, login, refresh and logout work; deactivated users can't log in or refresh
- [ ] Protected routes redirect to /login; admin routes return 403 for non-admins

### Projects
- [ ] CRUD works; slugs are unique; users only see their own projects

### Feedback
- [ ] Anyone can submit via /f/{slug} without logging in; 11th submission in a minute from one IP gets 429
- [ ] Inbox filters (status, category, rating, tag, date, search) return correct results
- [ ] Submitted HTML/script text renders as plain text

### Analytics
- [ ] Summary, trend, breakdowns and top tags match the underlying data for the selected range
- [ ] Trend is zero-filled for days with no feedback
- [ ] CSV export downloads the filtered feedback

### Admin
- [ ] Admin can list/search users, deactivate users, and view platform stats

### Quality
- [ ] OpenAPI docs complete at /docs
- [ ] Backend coverage ≥ 80%
- [ ] TypeScript strict mode passes with no `any`
- [ ] `docker-compose up` brings up a working app

---

## ENVIRONMENT VARIABLES

```env
# Backend
DATABASE_URL=postgresql://feedbackhub:feedbackhub@localhost:5432/feedbackhub
SECRET_KEY=change-me-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
FRONTEND_URL=http://localhost:5173
PUBLIC_FEEDBACK_RATE_LIMIT=10/minute

# Frontend
VITE_API_URL=http://localhost:8000
```

---

## SUMMARY

| Item | Count |
|------|-------|
| Modules | 5 (Auth, Projects, Feedback, Analytics, Admin) |
| Models | 6 |
| API endpoints | 32 (incl. /health) |
| Frontend pages | 14 (incl. public form) |

---

## NEXT STEP

Execute with parallel agents:

```bash
/execute-prp PRPs/feedback-app-prp.md
```
