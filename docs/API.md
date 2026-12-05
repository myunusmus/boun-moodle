# API contract (v1)

Base URL: `/api/v1`. All bodies are JSON. Errors always look like
`{"error": {"status": 403, "message": "...", "details": {...}}}`.
Authentication: `Authorization: Bearer <access_token>` from `POST /auth/login`
(rules for register/login are in `app/auth/routes.py`).
Lists are paginated: `?page=1&per_page=20` -> `{"items": [...], "page", "per_page", "total"}`.

"Manager" = the course's instructor or an admin.

Status: ✅ done · 🚧 stub (returns 501) · ⬜ planned

| Method | Path | Who | Success | Owner | Status |
|---|---|---|---|---|---|
| GET | `/` (no prefix, service info) | public | 200 | - | ✅ |
| GET | `/health` (no prefix) | public | 200 | - | ✅ |
| POST | `/auth/register` | public | 201 / 400 / 409 | P2 | ✅ |
| POST | `/auth/login` | public | 200 `{access_token, token_type, expires_in}` / 401 | P2 | ✅ |
| GET | `/auth/me` | logged in | 200 | P2 | ✅ |
| GET | `/courses?term=&dept=&instructor_id=` | public | 200 | P1 | ✅ |
| POST | `/courses` | instructor, admin | 201 | P1 | ✅ |
| GET | `/courses/<cid>` | public | 200 | P1 | ✅ |
| PATCH | `/courses/<cid>` | manager | 200 | P1 | ✅ |
| DELETE | `/courses/<cid>` | manager | 204 | P1 | ✅ |
| POST | `/courses/<cid>/enrollments` | student (self), admin | 201 / 409 | P1 | ✅ |
| GET | `/courses/<cid>/enrollments` | manager | 200 | P1 | ✅ |
| DELETE | `/courses/<cid>/enrollments/<uid>` | self, manager | 204 | P1 | ✅ |
| PUT | `/courses/<cid>/enrollments/<uid>/letter-grade` | manager | 200 | P1 | ✅ |
| GET | `/users/me/courses` | logged in | 200 | P1 | ✅ |
| GET | `/courses/<cid>/assignments` | enrolled, manager | 200 | P1 | ✅ |
| POST | `/courses/<cid>/assignments` | manager | 201 (+`warnings`) | P1 | ✅ |
| GET | `/assignments/<aid>` | enrolled, manager | 200 | P1 | ✅ |
| PATCH | `/assignments/<aid>` | manager | 200 (+`warnings`) | P1 | ✅ |
| DELETE | `/assignments/<aid>` | manager | 204 | P1 | ✅ |
| POST | `/assignments/<aid>/submissions` | enrolled student | 201 / 200 resubmit | P1 | ✅ |
| GET | `/assignments/<aid>/submissions` | manager: all, student: own | 200 | P1 | ✅ |
| GET | `/submissions/<sid>` | owner, manager | 200 | P1 | ✅ |
| PUT | `/submissions/<sid>/grade` | manager | 201 / 200 | P1 | ✅ |
| GET | `/courses/<cid>/grades` | manager: all, student: own | 200 | P1 | ✅ |
| GET | `/courses/<cid>/announcements` | enrolled, manager | 200 | P1 | ✅ |
| POST | `/courses/<cid>/announcements` | manager | 201 | P1 | ✅ |
| GET | `/announcements/<id>` | enrolled, manager | 200 | P1 | ✅ |
| DELETE | `/announcements/<id>` | manager | 204 | P1 | ✅ |
| GET | `/calendar/holidays?year=` | public | 200 / 400 / 502 | P3 | ✅ |
| GET | `/courses/<cid>/reading-list` | logged in | 200 | P3 | ✅ |
| POST | `/courses/<cid>/reading-list` | manager | 201 / 400 / 404 / 409 / 502 | P3 | ✅ |
| DELETE | `/courses/<cid>/reading-list/<id>` | manager | 204 / 403 / 404 | P3 | ✅ |

Detailed rules for each stub are in the docstring at the top of its file in `app/api/`.
Update the Status column in the same PR that implements an endpoint.
