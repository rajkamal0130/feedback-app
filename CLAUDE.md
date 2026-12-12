# CLAUDE.md - FeedbackHub Project Rules

> Project-specific rules for Claude Code. This file is read automatically.

---

## Project Overview

**Project Name:** FeedbackHub
**Description:** Customer feedback SaaS — collect feedback through a public form, triage it, and analyze it in a feedback analytics dashboard.
**Tech Stack:**
- Backend: FastAPI + Python 3.11+
- Frontend: React + Vite + TypeScript
- Database: PostgreSQL + SQLAlchemy + Alembic
- Auth: Email/Password (JWT access + refresh tokens, bcrypt)
- UI: Tailwind CSS + shadcn/ui, charts with Recharts

---

## Project Structure

```
feedback-app/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── refresh_token.py
│   │   │   ├── project.py
│   │   │   ├── feedback.py
│   │   │   └── tag.py
│   │   ├── schemas/
│   │   ├── routers/        # auth, projects, feedback, public, analytics, admin
│   │   ├── services/       # analytics_service.py holds aggregation queries
│   │   └── auth/
│   ├── alembic/
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/     # components/ui = shadcn/ui, components/charts = Recharts wrappers
│   │   ├── pages/
│   │   ├── hooks/
│   │   ├── services/
│   │   ├── context/
│   │   └── types/
│   └── package.json
├── .claude/
│   └── commands/
├── skills/
├── agents/
└── PRPs/
```

---

## Code Standards

### Python (Backend)
```python
# ALWAYS use type hints
def get_feedback(db: Session, feedback_id: int) -> Feedback:
    pass

# ALWAYS add docstrings for public functions
def create_feedback(db: Session, project: Project, data: FeedbackCreate) -> Feedback:
    """
    Create a new feedback item for a project.

    Args:
        db: Database session
        project: Project the feedback belongs to
        data: Feedback creation data

    Returns:
        Created Feedback object
    """
    pass
```

### TypeScript (Frontend)
```typescript
// ALWAYS define interfaces for props and data
type FeedbackStatus = "new" | "under_review" | "planned" | "in_progress" | "done" | "closed";
type FeedbackCategory = "bug" | "feature_request" | "improvement" | "praise" | "other";

interface Feedback {
  id: number;
  projectId: number;
  title: string;
  message: string;
  category: FeedbackCategory;
  rating: number | null;
  status: FeedbackStatus;
  createdAt: string;
}

// NO any types allowed
const fetchFeedback = async (id: number): Promise<Feedback> => {
  // ...
};
```

---

## Forbidden Patterns

### Backend
- ❌ Never use `print()` - use `logging` module
- ❌ Never store passwords in plain text - use bcrypt
- ❌ Never hardcode secrets - use environment variables
- ❌ Never use `SELECT *` - specify columns
- ❌ Never skip input validation
- ❌ Never compute analytics in Python loops over all rows - aggregate in SQL (`GROUP BY`, `date_trunc`)

### Frontend
- ❌ Never use `any` type
- ❌ Never leave console.log in production
- ❌ Never skip error handling in async operations
- ❌ Never use inline styles - use Tailwind classes and shadcn/ui components
- ❌ Never render user-submitted feedback with `dangerouslySetInnerHTML`

---

## Module-Specific Rules

### Projects Module
- Every project belongs to a user (`user_id` FK); all queries filter by the current user
- `slug` is unique, lowercase, URL-safe; generated from the name and editable

### Feedback Module
- Every feedback item belongs to a project (`project_id` FK); ownership is checked through the project
- `status` must be one of: new, under_review, planned, in_progress, done, closed (default: new)
- `category` must be one of: bug, feature_request, improvement, praise, other
- `rating` is optional, integer 1-5
- Public submission endpoint (`/api/v1/public/{slug}/feedback`) requires no auth, is rate-limited per IP, and rejects inactive projects
- Strip/escape HTML in all submitted text

### Analytics Module
- All analytics endpoints are scoped to one project owned by the current user
- Accept `from` / `to` date filters; default to the last 30 days
- Return chart-ready JSON (arrays of `{label, value}` or `{date, count}`)
- Add DB indexes on `feedback(project_id, created_at)`, `feedback(project_id, status)`, `feedback(project_id, category)`

### Admin Module
- Admin routes require `is_admin = true` (return 403 otherwise)
- Deactivated users (`is_active = false`) cannot log in or refresh tokens

---

## API Conventions

- All endpoints prefixed with `/api/v1/`
- Use plural nouns for resources: `/projects`, `/feedback`, `/tags`
- List endpoints are paginated (`page`, `page_size`, max 100)
- Return appropriate HTTP status codes:
  - 200: Success
  - 201: Created
  - 400: Bad Request
  - 401: Unauthorized
  - 403: Forbidden
  - 404: Not Found
  - 409: Conflict
  - 429: Too Many Requests

---

## Authentication

Email/password only (no OAuth).

### JWT Configuration
- Access token expires: 30 minutes
- Refresh token expires: 7 days
- Algorithm: HS256
- Refresh tokens stored in DB and revocable on logout

---

## Environment Variables

```env
# Database
DATABASE_URL=postgresql://user:password@localhost:5432/feedbackhub

# Auth
SECRET_KEY=your-secret-key-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# CORS / Frontend
FRONTEND_URL=http://localhost:5173
VITE_API_URL=http://localhost:8000
```

---

## Development Commands

```bash
# Backend
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev

# Docker
docker-compose up -d

# Tests
pytest backend/tests -v
cd frontend && npm test

# Linting / type checks
ruff check backend/
cd frontend && npm run lint && npm run type-check
```

---

## Commit Message Format

```
feat([module]): add [feature]
fix([module]): fix [bug]
refactor([module]): refactor [component]
test([module]): add tests for [feature]
docs: update [documentation]
```

Modules: auth, projects, feedback, analytics, admin

---

## Skills Reference

| Task | Skill to Read |
|------|---------------|
| Database models | skills/DATABASE.md |
| API + Auth | skills/BACKEND.md |
| React + UI | skills/FRONTEND.md |
| Testing | skills/TESTING.md |
| Deployment | skills/DEPLOYMENT.md |

---

## Agent Coordination

For complex tasks, the ORCHESTRATOR coordinates:
- DATABASE-AGENT → Backend models
- BACKEND-AGENT → API development
- FRONTEND-AGENT → UI components
- TEST-AGENT → Testing
- REVIEW-AGENT → Code review
- DEVOPS-AGENT → Deployment

Read agent definitions in `/agents/` folder.
