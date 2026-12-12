# INITIAL.md - FeedbackHub Product Definition

> A customer feedback SaaS that collects feedback from your customers and turns it into an analytics dashboard you can act on.

---

## PRODUCT

### Name
FeedbackHub

### Description
FeedbackHub lets product teams and small businesses collect customer feedback through a shareable public form, triage it by status and category, and understand it at a glance through an analytics dashboard (volume over time, ratings, categories, status breakdown).

### Target User
Founders, product managers and small SaaS / e-commerce teams who want a simple, affordable way to gather and analyze customer feedback without a heavyweight tool.

### Type
- [x] SaaS (Software as a Service)

---

## TECH STACK

### Backend
- [x] FastAPI + Python 3.11+

### Frontend
- [x] React + Vite + TypeScript

### Database
- [x] PostgreSQL + SQLAlchemy + Alembic

### Authentication
- [x] Email/Password (JWT access + refresh tokens, bcrypt hashing)

### UI Framework
- [x] Tailwind CSS + shadcn/ui (charts via Recharts)

### Payments
- [ ] None (no payments for now)

---

## MODULES

### Module 1: Authentication (Required)

**Description:** User authentication and authorization with email/password.

**Models:**
- User: id, email, hashed_password, full_name, is_active, is_verified, is_admin, created_at, updated_at
- RefreshToken: id, user_id (FK), token, expires_at, revoked, created_at

**API Endpoints:**
- POST /api/v1/auth/register - Create new account
- POST /api/v1/auth/login - Login with email/password
- POST /api/v1/auth/refresh - Refresh access token
- POST /api/v1/auth/logout - Revoke refresh token
- GET /api/v1/auth/me - Get current user profile
- PUT /api/v1/auth/me - Update profile
- PUT /api/v1/auth/me/password - Change password

**Frontend Pages:**
- /login - Login page
- /register - Registration page
- /profile - User profile page (protected)

---

### Module 2: Projects

**Description:** A project represents one product or business a user collects feedback for. Each project gets a public feedback form link.

**Models:**
- Project: id, user_id (FK), name, slug (unique, used in public URL), description, is_active, created_at, updated_at

**API Endpoints:**
- GET /api/v1/projects - List current user's projects
- POST /api/v1/projects - Create project
- GET /api/v1/projects/{id} - Get project
- PUT /api/v1/projects/{id} - Update project
- DELETE /api/v1/projects/{id} - Delete project (and its feedback)

**Frontend Pages:**
- /projects - Project list
- /projects/new - Create project
- /projects/{id}/settings - Edit project, copy public form link

---

### Module 3: Feedback

**Description:** Collect feedback from customers through a public (no login) form, then triage it inside the app.

**Models:**
- Feedback: id, project_id (FK), title, message, category (bug | feature_request | improvement | praise | other), rating (1-5, optional), status (new | under_review | planned | in_progress | done | closed), submitter_name (optional), submitter_email (optional), source (form | manual), created_at, updated_at
- Tag: id, project_id (FK), name, color
- FeedbackTag: feedback_id (FK), tag_id (FK)

**API Endpoints:**
- POST /api/v1/public/{project_slug}/feedback - Submit feedback (public, rate-limited)
- GET /api/v1/public/{project_slug} - Public project info for the form
- GET /api/v1/projects/{id}/feedback - List feedback (filter by status, category, rating, tag, date range, search; paginated)
- POST /api/v1/projects/{id}/feedback - Add feedback manually
- GET /api/v1/feedback/{id} - Get feedback detail
- PUT /api/v1/feedback/{id} - Update status, category, tags
- DELETE /api/v1/feedback/{id} - Delete feedback
- GET/POST/DELETE /api/v1/projects/{id}/tags - Manage tags

**Frontend Pages:**
- /f/{project_slug} - Public feedback form (no login)
- /projects/{id}/feedback - Feedback inbox with filters
- /feedback/{id} - Feedback detail (change status, category, tags)

---

### Module 4: Analytics Dashboard

**Description:** Visual overview of feedback per project, with filters by date range.

**API Endpoints:**
- GET /api/v1/projects/{id}/analytics/summary - Totals: all feedback, new this period, average rating, % resolved
- GET /api/v1/projects/{id}/analytics/trend?interval=day|week|month - Feedback volume over time
- GET /api/v1/projects/{id}/analytics/breakdown?by=category|status|rating - Distribution counts
- GET /api/v1/projects/{id}/analytics/top-tags - Most used tags
- GET /api/v1/projects/{id}/feedback/export - CSV export

**Frontend Pages:**
- /dashboard - Overview across all projects (stat tiles + recent feedback)
- /projects/{id}/analytics - Project analytics: stat tiles, volume line chart, category bar chart, status breakdown, rating distribution, date range picker
- /settings - User settings

---

### Module 5: Admin Panel

**Description:** Admin-only management interface (users with is_admin = true).

**API Endpoints:**
- GET /api/v1/admin/users - List all users (paginated, searchable)
- PUT /api/v1/admin/users/{id} - Activate/deactivate user, toggle admin
- GET /api/v1/admin/stats - Platform statistics (users, projects, feedback counts, signups over time)

**Frontend Pages:**
- /admin - Admin dashboard (protected, admin only)
- /admin/users - User management

---

## MVP SCOPE

### Must Have (MVP)
- [x] User registration and login (email/password)
- [x] Create and manage projects with a public feedback form link
- [x] Collect feedback through the public form (no login for customers)
- [x] Triage feedback: status, category, tags, filters and search
- [x] Analytics dashboard: summary tiles, volume trend, category/status/rating breakdowns
- [x] Admin panel: user list and platform stats

### Nice to Have (Post-MVP)
- [ ] Public voting and comments on feedback
- [ ] Embeddable JS feedback widget
- [ ] Email notifications for new feedback
- [ ] Screenshot uploads on feedback
- [ ] AI sentiment analysis and auto-categorization
- [ ] Team members per project
- [ ] Paid plans (Dodo Payments / Stripe)

---

## ACCEPTANCE CRITERIA

### Authentication
- [ ] User can register with email/password
- [ ] User can login with email/password
- [ ] JWT tokens work correctly with refresh
- [ ] Protected routes redirect to login

### Projects
- [ ] User can create, edit and delete projects
- [ ] Each project has a unique slug and a working public form URL
- [ ] Users only see their own projects

### Feedback
- [ ] Anyone can submit feedback via /f/{slug} without logging in
- [ ] Public submissions are rate-limited and validated
- [ ] Owner can filter, search, and change status/category/tags
- [ ] Owner can delete feedback

### Analytics Dashboard
- [ ] Summary tiles show correct totals and average rating
- [ ] Trend chart reflects feedback volume for the selected date range
- [ ] Category, status and rating breakdowns match the underlying data
- [ ] CSV export downloads the filtered feedback

### Admin Panel
- [ ] Only admin users can access /admin routes (403 otherwise)
- [ ] Admin can deactivate a user; deactivated users cannot log in
- [ ] Platform stats are accurate

### Quality
- [ ] All API endpoints documented in OpenAPI
- [ ] Backend test coverage 80%+
- [ ] Frontend TypeScript strict mode passes
- [ ] Docker builds and runs successfully

---

## SPECIAL REQUIREMENTS

### Security
- [x] Rate limiting on auth endpoints and the public feedback endpoint
- [x] Input validation on all endpoints
- [x] SQL injection prevention (ORM only, no raw string SQL)
- [x] XSS prevention (sanitize/escape user-submitted feedback text)
- [x] Ownership checks on every project/feedback endpoint

### Integrations
- [ ] Email service for notifications (post-MVP)
- [ ] Payments (not needed)
- [ ] File upload service (post-MVP)

---

## AGENTS

> These agents will build your product in parallel:

| Agent | Role | Works On |
|-------|------|----------|
| DATABASE-AGENT | Creates all models and migrations | User, RefreshToken, Project, Feedback, Tag |
| BACKEND-AGENT | Builds API endpoints and services | Auth, Projects, Feedback, Analytics, Admin APIs |
| FRONTEND-AGENT | Creates UI pages and components | All pages, charts, public form |
| DEVOPS-AGENT | Sets up Docker, CI/CD, environments | Infrastructure |
| TEST-AGENT | Writes unit and integration tests | All code |
| REVIEW-AGENT | Security and code quality audit | All code |

---

# READY?

```bash
/generate-prp INITIAL.md
```

Then:

```bash
/execute-prp PRPs/feedback-app-prp.md
```
