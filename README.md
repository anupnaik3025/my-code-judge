# My Code Judge

A **sandboxed online code judge, DSA practice workspace, and real-time collaborative coding interview platform** built with **FastAPI**, **React + TypeScript + Monaco Editor**, **WebSockets**, **PostgreSQL / SQLite**, **Redis**, and **Docker** sandbox isolation.

---

## Architecture Overview

```mermaid
flowchart LR
    UI["React + TypeScript + Monaco IDE"] -->|HTTPS REST / JWT| API["FastAPI API Gateway"]
    UI <-->|WebSocket Live Updates & Room Sync| WS["WS Hub (Submissions & Interview Rooms)"]
    API --> RL["Sliding-Window Rate Limiter (Redis ZSET / Memory)"]
    API --> DB[("PostgreSQL / SQLite")]
    API --> Q["Async Submission Queue"]
    Q --> W["Background Judge Workers"]
    W --> GUARD["Static Safety Guardrail + AST Complexity Estimator"]
    W --> SB["Sandboxed Runner (Docker --network none OR Isolated Process)"]
    SB --> W
    W --> DB
    W --> WS
```

---

## Core Engineering Highlights

- **Asynchronous Judge Queue + Live WebSockets:** Submissions return `202 Accepted` immediately (`QUEUED -> RUNNING -> verdict`) so long-running or infinite-loop submissions never block API request threads; progress streams live over WebSockets with polling fallback.
- **Dual-Mode Sandboxed Execution (`docker` + `local`):**
  - **Docker mode (`EXECUTION_MODE=docker` / `auto`):** Executes user code inside ephemeral containers (`docker/sandbox.Dockerfile`) with `--network none`, memory caps, CPU limits, `--pids-limit 64`, and hard wall-clock timeouts.
  - **Local isolated mode:** Runs **Python 3**, **JavaScript (Node.js)**, and **Java 21** (`javac` compile once per submission + `java`) in isolated temporary directories with stripped environment variables, strict timeouts, and byte-capped `stdout`/`stderr`.
- **Pre-Execution Static Guardrails & Heuristic Complexity:** Rejects unsafe system/network imports (`SECURITY_REJECTED`) before execution and computes an AST/structural Big-O time complexity estimate (`O(1)`, `O(N)`, `O(N log N)`, `O(N^2)`) without external API keys.
- **Sliding-Window Rate Limiter:** Supports distributed **Redis Sorted Sets (`ZSET`)** (`ZREMRANGEBYSCORE` / `ZCARD` / `ZADD`) with automatic thread-safe in-memory fallback (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `Retry-After` on `429`).
- **Idempotent Scoring & Composite Indexes:** Solving the same problem multiple times or in multiple languages awards points once (`Easy: +100`, `Medium: +200`). Submission tables carry composite indexes (`(user_id, problem_id, created_at)` and `(problem_id, status)`).
- **Real-Time Collaborative Interview Rooms:** Shareable room codes (`MCJ-XXXXXX`) synchronize code edits, language changes, session chat, and sample runs across participants over WebSockets with database persistence.

---

## Project Structure

```text
my-code-judge/
├── .github/workflows/ci.yml        # Automated backend + frontend CI
├── backend/
│   ├── app/
│   │   ├── api/routes.py           # Auth, problems, submissions, leaderboard, rooms, WS
│   │   ├── core/config.py          # Pydantic settings (.env)
│   │   ├── core/security.py        # PBKDF2-HMAC-SHA256 hashing & HS256 JWT
│   │   ├── db/models.py            # SQLAlchemy ORM schema & composite indexes
│   │   ├── db/seed.py              # 8 seeded DSA interview problems & sample/hidden cases
│   │   └── services/
│   │       ├── sandbox.py          # Dual-mode multi-language runner & safety guardrails
│   │       ├── judge_queue.py      # Async FIFO workers & idempotent scoring
│   │       ├── rate_limiter.py     # Redis ZSET / in-memory sliding-window limiter
│   │       ├── complexity_analyzer.py # AST/structural time-complexity heuristic
│   │       └── ws_manager.py       # WebSocket room & submission pub/sub hub
│   ├── tests/test_api_and_sandbox.py
│   └── requirements.txt
├── web/
│   ├── src/
│   │   ├── App.tsx                 # Practice IDE, Submissions, Leaderboard, Interview Room
│   │   ├── components/CodeEditor.tsx # Bundled Monaco Editor + theme support
│   │   └── components/AuthModal.tsx
│   └── package.json
├── docker/                         # Sandbox, backend, frontend, and Nginx Dockerfiles
├── docker-compose.yml              # Postgres + Redis + Backend + Frontend stack
└── scripts/benchmark.py            # Concurrent throughput & latency benchmark
```

---

## Quick Start

### 1. Local Development (Python + Node)

**Backend (port `8000`):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend (port `5173`):**
```powershell
cd web
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.  
Seeded demo login: `demo_candidate` / `demo1234` (or register any new account).

### 2. Full Stack via Docker Compose

```bash
docker compose up --build
```
- Web UI: http://localhost
- Backend API Docs (Swagger): http://localhost:8000/docs

*(To build the isolated sandbox image for Docker-in-Docker worker setups: `docker build -f docker/sandbox.Dockerfile -t my-code-judge-sandbox:latest .`)*

---

## Key API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Sandbox mode, rate limit config, seeded problem count |
| `POST` | `/api/v1/auth/register` | Create user account (PBKDF2 hash) + return JWT |
| `POST` | `/api/v1/auth/login` | Sign in with username or email + return JWT |
| `GET` | `/api/v1/problems` | Filterable DSA problem catalog (`difficulty`, `search`) |
| `GET` | `/api/v1/problems/{slug}` | Problem specification, constraints, sample examples, stubs |
| `POST` | `/api/v1/submissions` | Rate-limited `202 Accepted` async job enqueue (`run` or `submit`) |
| `GET` | `/api/v1/submissions/{id}` | Live verdict, per-case diff, runtime, complexity estimate |
| `GET` | `/api/v1/leaderboard` | Ranked scoreboard (`score`, `solved_count`) |
| `POST` | `/api/v1/rooms` | Create shareable collaborative coding room (`MCJ-XXXXXX`) |
| `WS` | `/api/v1/ws/submissions/{id}` | Live submission status stream |
| `WS` | `/api/v1/ws/rooms/{room_code}` | Real-time code sync & session chat |

---

## Verification & Local Benchmark

Run the automated test suites:
```powershell
# Backend integration + multi-language execution tests (Python, Node.js, Java)
cd backend && .\.venv\Scripts\pytest.exe -v

# Frontend unit tests & TypeScript production build
cd web && npm test && npm run build
```

Run the concurrent throughput benchmark (`scripts/benchmark.py` against a live backend):
```powershell
.\backend\.venv\Scripts\python.exe scripts\benchmark.py
```

Observed local benchmark (`12` concurrent `run` jobs across `4` worker threads against `2` async judge workers):
- `Completed=12/12`, `RateLimited(429)=0`, `TotalTime=3.34s`, `P50=1045.2ms`, `P95=1251.5ms`.
