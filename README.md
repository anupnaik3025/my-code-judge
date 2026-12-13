# My Code Judge

[![CI](https://github.com/anupnaik3025/my-code-judge/actions/workflows/ci.yml/badge.svg)](https://github.com/anupnaik3025/my-code-judge/actions/workflows/ci.yml)

**My Code Judge** is a full-stack **online coding practice and live technical interview platform** (like a mini LeetCode + live pair-programming room).

Users can pick Data Structures & Algorithms (DSA) problems, write solutions in **Python, JavaScript, or Java** inside a VS Code-powered **Monaco Editor**, test code safely in the background, view pass/fail test diffs and time-complexity hints, compete on a **Leaderboard**, and pair-program in real time inside shareable **Interview Rooms**.

---

## Screenshots

### 1. Practice IDE (3-Column Workspace with Monaco Editor)
Browse and filter DSA problems on the left, read problem examples and constraints in the center, and code with syntax highlighting on the right.

![Practice IDE](docs/screenshots/practice-ide.png)

### 2. Submissions History & Complexity Analysis
Every run and submission shows pass/fail counts, execution runtime (`ms`), and a static Big-O time-complexity hint (`O(N)`, `O(N^2)`, etc.).

![Submissions History](docs/screenshots/submissions-history.png)

### 3. Candidate Leaderboard
Earn points once per uniquely solved problem (`Easy: +100`, `Medium: +200`) — solving the same problem again or in another language never double-counts your score.

![Candidate Leaderboard](docs/screenshots/leaderboard.png)

### 4. Live Collaborative Interview Room (Light & Dark Themes)
Create or join a room with a shareable room code (like `MCJ-FBC9EF`), edit code together in real time over WebSockets, chat live, and toggle between **Dark** and **Light** modes.

![Interview Room Light Mode](docs/screenshots/interview-room-light.png)

---

## How to Use the App (Step by Step)

1. **Sign In or Register:** Click **Sign In** at the top right. You can create your own account or click **Fill Demo Account** (`demo_candidate` / `demo1234`) to try it immediately.
2. **Choose a Problem:** Pick any of the **8 built-in DSA problems** (e.g., *Two Sum*, *Valid Parentheses*, *Binary Search*, *Coin Change*) or filter by **Easy / Medium** or keyword.
3. **Write or Load Code:** Pick **Python 3.12**, **JavaScript (Node)**, or **Java 21**. You can write your solution or click **Load Sample Solution** on supported demo problems to test right away.
4. **Run Sample vs. Submit:**
   - **Run Sample:** Checks only the visible sample test cases and shows Expected vs. Actual output diffs.
   - **Submit:** Grades your code against both sample and hidden test cases in the background, updates your score if all tests pass (`ACCEPTED`), and saves your submission history.
5. **Collaborate in Interview Room:** Open the **Interview Room** tab, create a room, share the generated `MCJ-XXXXXX` code, and code + chat together live.

---

## How It Works (Simple Architecture)

```mermaid
flowchart LR
    UI["Web Browser (React + Monaco Editor)"] -->|REST API + JWT| API["FastAPI Backend"]
    UI <-->|Live Status & Room Sync (WebSockets)| WS["WebSocket Hub"]
    API --> RL["Rate Limiter (15 requests/min)"]
    API --> DB[("Database (SQLite / PostgreSQL)")]
    API --> Q["Background Worker Queue"]
    Q --> GUARD["Safety Check + Big-O Complexity Hint"]
    GUARD --> SB["Isolated Runner (Docker Sandbox or Local Process)"]
    SB --> DB
    SB --> WS
```

In plain English:
- **Does not freeze the server:** When you click **Submit**, the API saves your submission (`QUEUED`) and hands it to background workers so the website stays fast.
- **Keeps execution safe:** Before running code, a quick static safety check blocks dangerous OS/network calls (`SECURITY_REJECTED`). Each test run executes in an isolated workspace with strict time limits (`Docker` container isolation when available, or isolated local process mode).
- **Protects against spam:** A sliding-window rate limiter caps submissions (default `15/min` per user/IP) using Redis when configured or in-memory fallback locally.

---

## Tech Stack at a Glance

| Part | Technology Used |
| --- | --- |
| **Frontend UI** | React 18, TypeScript, Vite, Monaco Editor (VS Code editor), Lucide Icons |
| **Backend API** | Python 3.12, FastAPI, Uvicorn, WebSockets, PyJWT, PBKDF2 Password Hashing |
| **Code Execution** | Python 3, Node.js, Java 21 (`javac`/`java`), Docker Sandbox support |
| **Database** | SQLite (default for local quickstart) & PostgreSQL (Docker Compose / production) |
| **Rate Limiting** | Sliding-window limiter (Redis Sorted Sets `ZSET` + thread-safe memory fallback) |
| **Testing & CI** | Pytest, Vitest, GitHub Actions CI (`.github/workflows/ci.yml`), Docker Compose |

---

## Included DSA Problems (Seeded Automatically)

| # | Problem | Difficulty | Topic |
| --- | --- | --- | --- |
| 1 | Two Sum | Easy | Arrays & Hashing |
| 2 | Valid Parentheses | Easy | Stack |
| 3 | Binary Search | Easy | Binary Search |
| 4 | Maximum Subarray | Medium | Dynamic Programming |
| 5 | Longest Substring Without Repeating Characters | Medium | Sliding Window |
| 6 | Merge Intervals | Medium | Intervals & Sorting |
| 7 | Coin Change | Medium | Dynamic Programming |
| 8 | Climbing Stairs | Easy | Dynamic Programming |

---

## How to Run Locally on Your Computer

### Prerequisites
- **Python 3.12+**
- **Node.js 20+** and `npm`
- **Java JDK 21** *(optional — only needed if running Java submissions locally)*

### Step 1: Start the Backend Server (Terminal 1)

**Windows (PowerShell):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Step 2: Start the Frontend App (Terminal 2)

```bash
cd web
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.  
API interactive docs are also available at **http://localhost:8000/docs**.

### Optional: Run Everything with Docker Compose (PostgreSQL + Redis + Web)

```bash
docker compose up --build
```
Then open **http://localhost**.

---

## Folder Structure

```text
my-code-judge/
├── backend/                  # FastAPI backend, sandbox runner, auth, DB models & tests
├── web/                      # React + TypeScript + Monaco IDE frontend & Vitest tests
├── docker/                   # Dockerfiles for isolated sandbox, backend, web, and Nginx
├── docs/screenshots/         # UI screenshots shown in this README
├── scripts/benchmark.py      # Concurrent throughput & latency benchmark script
├── .github/workflows/ci.yml  # Automated backend + frontend CI pipeline
├── docker-compose.yml        # Full-stack PostgreSQL + Redis + Backend + Web setup
└── .env.example              # Sample environment configuration
```

---

## Running Tests & Benchmark

**Backend Tests (`pytest`):**
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
Latest verified run: `5 passed` (health/seeding, multi-language Python/JS/Java execution, idempotent scoring, wrong-answer diff, static security guard, `429` rate limiting, WebSocket interview rooms, complexity heuristic, and Docker-image fallback).

**Frontend Tests & Production Build:**
```powershell
cd web
npm test
npm run build
```
Latest verified run: `1 passed` unit test suite (`App.test.tsx`) and clean TypeScript + Vite production bundle (`2664` modules).

**Load Benchmark (against running backend):**
```powershell
.\backend\.venv\Scripts\python.exe scripts\benchmark.py
```
Measured local benchmark (`12` concurrent sample runs across `4` threads against `2` background workers):  
`Completed=12/12`, `RateLimited(429)=0`, `TotalTime=3.34s`, `P50=1045.2ms`, `P95=1251.5ms`.
