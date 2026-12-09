# SPEC — shared contract for all agents

## Data model
Every table inherits `BaseModel` (see `.claude/rules/database.md`), which adds:
`id UUID PK, created_at TIMESTAMPTZ, updated_at TIMESTAMPTZ, created_by_id FK users NULL,
updated_by_id FK users NULL, is_active BOOLEAN DEFAULT true` (soft delete).
```
users(+base, email UNIQUE, name, password_hash, role FK roles.code)
roles(+base, code UNIQUE, name, description)                 -- ADMIN, PM, MEMBER
permissions(+base, code UNIQUE, description)
role_permissions(+base, role_id FK roles, permission_id FK permissions,
                 UNIQUE(role_id, permission_id))
projects(+base, name, client_name, monthly_hour_cap NUMERIC(6,2) CHECK > 0,
         manager_id FK users NULL)            -- creator is the base created_by_id
project_members(+base, project_id FK, user_id FK, UNIQUE(project_id, user_id))
time_entries(+base, project_id FK, user_id FK, date DATE,
             hours NUMERIC(4,2) CHECK (hours > 0 AND hours <= 24), note TEXT NULL)
INDEX ix_time_entries_project_date ON time_entries(project_id, date)
```
- All ids are UUIDs; path parameters are `uuid.UUID`.
- Rows with `is_active = false` are invisible everywhere; inactive users cannot log in.
- Roles, permissions and grants are **reference data** inserted by the RBAC migration (not by the
  demo seed). A revoked grant (`is_active = false`) takes effect on the next request.

## RBAC: actions are permissions, visibility is relational
| Permission | Admin | PM | Member |
|---|---|---|---|
| `project.view_all` | ✓ | | |
| `project.create` | ✓ | ✓ | |
| `project.assign_manager` | ✓ | | |
| `project.add_member.any` | ✓ | | |
| `project.add_member.managed` | | ✓ | |
| `project.be_manager` (may be assigned as manager; creator becomes manager) | | ✓ | |
| `user.list` | ✓ | ✓ | |
| `time.log` (still only on projects you are a member of) | ✓ | ✓ | ✓ |
| `assistant.ask` | ✓ | ✓ | ✓ |

A user sees a project if their role holds `project.view_all`, **or** they created it, manage it
or are an active member. That relational rule is code (`access/scope.py`), not data; only
`project.view_all` widens visibility. The table below is what these grants produce.

## Access matrix
| Action | Admin | PM | Member |
|---|---|---|---|
| List / view projects | all | created, managed or assigned | assigned |
| Create project | yes | yes (becomes manager) | 403 |
| Assign manager | yes | 403 | 403 |
| Add member | yes | if managing | 403 |
| Log time | if member of project | if member of project | if assigned |
| View time entries / budget | all | created, managed or assigned | assigned |
| Out-of-scope project | — | 404 | 404 |

## Budget status (current month in `APP_TIMEZONE`, default `UTC`)
`used = coalesce(sum(hours), 0)` where `date >= first_of_month AND date < first_of_next_month`.
`pct = used / cap` → `OK` if pct < 0.9 · `WARNING` if 0.9 ≤ pct ≤ 1.0 · `OVER` if pct > 1.0

## API
| Method | Path | Body / Query | Response | Who |
|---|---|---|---|---|
| POST | /auth/login | {email, password} | UserOut + sets cookie | public |
| POST | /auth/logout | — | 204 | auth |
| GET | /auth/me | — | MeOut = UserOut + {permissions: string[]} | auth |
| GET | /projects | — | ProjectSummary[] | scoped |
| POST | /projects | {name, client_name, monthly_hour_cap} | ProjectSummary | ADMIN, PM |
| GET | /projects/{id} | — | ProjectDetail | scoped |
| PUT | /projects/{id}/manager | {user_id} | ProjectDetail | ADMIN |
| POST | /projects/{id}/members | {user_id} | ProjectDetail | ADMIN, managing PM |
| GET | /projects/{id}/time-entries | ?month=YYYY-MM | TimeEntryOut[] | scoped |
| POST | /projects/{id}/time-entries | {date, hours, note?} | TimeEntryOut | project member |
| GET | /users | ?role=PM\|MEMBER | UserOut[] | `user.list` |
| POST | /assistant/ask | {question} | {answer} | auth |
| GET | /health | — | {status:"ok"} | public |

```
ProjectSummary = {id, name, client_name, monthly_hour_cap, manager: UserOut|null,
                  month_used_hours, month_pct, status: "OK"|"WARNING"|"OVER"}
ProjectDetail  = ProjectSummary + {members: UserOut[]}
TimeEntryOut   = {id, project_id, user: UserOut, date, hours, note}
```
Hours are serialised as numbers with 2 decimals. `month_pct` is a ratio (0.92 = 92%), 4 decimals. All `id` fields are UUID strings.
Errors: 401 not logged in · 403 missing permission · 404 out of scope or missing · 422 invalid input.

## AI assistant
- `queries/assistant_context.py(user)` builds JSON from `scoped_projects(user)` only:
  user {name, role}, today's date, and per accessible project: name, client, cap, manager, members,
  monthly totals (all months), current-month per-member totals.
- System prompt: answer ONLY from the context; if a project/person/figure isn't in it, politely say
  you don't have access to that information; never confirm or deny existence of other projects.
- Provider: `LLM_PROVIDER=groq` (default; free tier, `GROQ_MODEL` default `openai/gpt-oss-120b`) or
  `anthropic` (`LLM_MODEL`, default `claude-opus-5-5`). Same system prompt and context for both.
- No key for the selected provider → 503 with a friendly message. Provider error → 502.

## Seed data (dummy records, password `Passw0rd!` for everyone)
`app/seed.py` runs on every api start, right after `alembic upgrade head`. It is **idempotent**: it does
nothing if `admin@demo.io` exists. bcrypt cost 12 (hash once, reuse for all users). It is
**deterministic** (`random.Random(42)`), and dates are relative to today, so the dashboard always looks current.
Seed rows set `created_by_id` explicitly (the admin, or the project's creator).

Users:
| Email | Name | Role | Notes |
|---|---|---|---|
| admin@demo.io | Ava Admin | ADMIN | |
| pm.a@demo.io | Priya Shah | PM | |
| pm.b@demo.io | Marco Rossi | PM | |
| pm.c@demo.io | Elena Park | PM | |
| member@demo.io | Sam Lee | MEMBER | the demo member |
| nina@demo.io | Nina Gomez | MEMBER | |
| omar@demo.io | Omar Khan | MEMBER | |
| lena@demo.io | Lena Fischer | MEMBER | |
| raj@demo.io | Raj Mehta | MEMBER | |
| kai@demo.io | Kai Tanaka | MEMBER | |
| maya@demo.io | Maya Singh | MEMBER | |
| leo@demo.io | Leo Martins | MEMBER | |
| zoe@demo.io | Zoe Clarke | MEMBER | |
| ben@demo.io | Ben Okafor | MEMBER | |
| ivy@demo.io | Ivy Chen | MEMBER | |
| tom@demo.io | Tom Becker | MEMBER | |
| former@demo.io | Former Employee | MEMBER | `is_active=false`: cannot log in |

Projects (current-month target is the share of the cap logged so far this month):
| Project | Client | Cap | Created by | Manager | Members | This month |
|---|---|---|---|---|---|---|
| Project A | Acme | 160 | pm.a | pm.a | member, nina, maya | ~92% → WARNING |
| Project B | Globex | 120 | pm.b | pm.b | nina, zoe | ~55% → OK |
| Project C | Initech | 80 | admin | pm.a (admin-assigned) | member, raj, leo | ~115% → OVER |
| Project D | Umbrella | 200 | pm.b | pm.b | lena, ben | ~35% → OK |
| Project E | Stark Industries | 100 | pm.c | pm.c | omar, kai, ivy, tom | ~97% → WARNING |
| Legacy Portal | Hooli | 60 | pm.a | pm.a | member | `is_active=false`: invisible to everyone |

Time entries:
- Weekdays from **2026-01-01 to today**, for every project member. Past months land between 60% and
  105% of the cap (so history has at least one over-cap month); the current month hits the targets above.
- Hours are quarter-hours between 1 and 8. One person logs at most 9 h a day across all projects; only if a
  current-month target can't be reached that way (early in the month) may it go up to 12 h. The seed prints
  each project's resulting % so a shortfall is visible.
- Notes are picked from a fixed list of realistic text ("Sprint planning", "API pagination", "Bug triage",
  "Code review", "Client call", …); about 20% of entries have no note.
- Never dated in the future.

With this data, `pm.a` sees A and C, `pm.b` sees B and D, `pm.c` sees E, `member` sees A and C, and `admin`
sees A–E. Nobody sees Legacy Portal.

Tests do **not** use this seed: `backend/tests/conftest.py` builds its own minimal fixtures (see testing rules).
