import time

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import routes
from app.db.models import Base
from app.db.seed import seed_initial_data
from app.db.session import get_db
from app.main import create_app
from app.services.complexity_analyzer import estimate_time_complexity
from app.services.judge_queue import SubmissionQueue

TWO_SUM_PYTHON = """import sys
data = list(map(int, sys.stdin.read().split()))
n = data[0]
nums = data[1:1+n]
target = data[1+n]
seen = {}
for i, v in enumerate(nums):
    if target - v in seen:
        print(f"{seen[target - v]} {i}")
        break
    seen[v] = i
"""

TWO_SUM_JS = """const fs = require('fs');
const d = fs.readFileSync(0, 'utf8').trim().split(/\\s+/).map(Number);
const n = d[0], nums = d.slice(1, 1 + n), t = d[1 + n];
const m = new Map();
for (let i = 0; i < n; i++) {
  if (m.has(t - nums[i])) { console.log(`${m.get(t - nums[i])} ${i}`); break; }
  m.set(nums[i], i);
}
"""

TWO_SUM_JAVA = """import java.util.*;
public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        int n = sc.nextInt();
        int[] nums = new int[n];
        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();
        int target = sc.nextInt();
        Map<Integer, Integer> seen = new HashMap<>();
        for (int i = 0; i < n; i++) {
            int need = target - nums[i];
            if (seen.containsKey(need)) {
                System.out.println(seen.get(need) + " " + i);
                return;
            }
            seen.put(nums[i], i);
        }
    }
}
"""


@pytest.fixture()
def client(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    seed_db = TestingSessionLocal()
    try:
        seed_initial_data(seed_db)
    finally:
        seed_db.close()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    test_queue = SubmissionQueue(TestingSessionLocal, worker_count=1)
    monkeypatch.setattr(routes, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(routes, "submission_queue", test_queue)
    routes.rate_limiter.reset()

    import app.main as main_mod
    monkeypatch.setattr(main_mod, "engine", test_engine)
    monkeypatch.setattr(main_mod, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(main_mod, "submission_queue", test_queue)

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as tc:
        yield tc


def _poll_until_done(client: TestClient, submission_id: int, timeout_sec: float = 12.0) -> dict:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        res = client.get(f"/api/v1/submissions/{submission_id}")
        assert res.status_code == 200
        body = res.json()
        if body["status"] not in {"QUEUED", "RUNNING"}:
            return body
        time.sleep(0.1)
    raise AssertionError(f"Submission {submission_id} did not settle within {timeout_sec}s")


def test_health_and_seeded_problems(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["problem_count"] == 8

    probs = client.get("/api/v1/problems?difficulty=Easy").json()
    assert len(probs) >= 3
    assert all(p["difficulty"] == "Easy" for p in probs)


def test_auth_and_idempotent_scoring_across_multiple_languages(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={"username": "anup_dev", "email": "anup@example.com", "password": "secret123"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Python ACCEPTED should award +100 once.
    sub_py = client.post(
        "/api/v1/submissions",
        headers=headers,
        json={"problem_slug": "two-sum", "language": "python", "source_code": TWO_SUM_PYTHON, "mode": "submit"},
    )
    assert sub_py.status_code == 202
    verdict_py = _poll_until_done(client, sub_py.json()["id"])
    assert verdict_py["status"] == "ACCEPTED"
    assert verdict_py["passed_count"] == 5
    assert verdict_py["total_count"] == 5

    # 2. JavaScript ACCEPTED on same problem must NOT double-count score.
    sub_js = client.post(
        "/api/v1/submissions",
        headers=headers,
        json={"problem_slug": "two-sum", "language": "javascript", "source_code": TWO_SUM_JS, "mode": "submit"},
    )
    assert sub_js.status_code == 202
    verdict_js = _poll_until_done(client, sub_js.json()["id"])
    assert verdict_js["status"] == "ACCEPTED"

    me = client.get("/api/v1/auth/me", headers=headers).json()
    assert me["solved_count"] == 1
    assert me["score"] == 100

    # 3. Java compilation and execution passes sample run mode cleanly.
    sub_java = client.post(
        "/api/v1/submissions",
        headers=headers,
        json={"problem_slug": "two-sum", "language": "java", "source_code": TWO_SUM_JAVA, "mode": "run"},
    )
    assert sub_java.status_code == 202
    verdict_java = _poll_until_done(client, sub_java.json()["id"], timeout_sec=15.0)
    assert verdict_java["status"] == "ACCEPTED"
    assert verdict_java["total_count"] == 2


def test_wrong_answer_security_guard_and_rate_limiter(client: TestClient, monkeypatch):
    bad = client.post(
        "/api/v1/submissions",
        json={"problem_slug": "two-sum", "language": "python", "source_code": "print('99 99')", "mode": "run"},
    )
    verdict_bad = _poll_until_done(client, bad.json()["id"])
    assert verdict_bad["status"] == "WRONG_ANSWER"
    assert verdict_bad["testcase_results"][0]["expected_preview"] == "0 1"

    unsafe = client.post(
        "/api/v1/submissions",
        json={"problem_slug": "two-sum", "language": "python", "source_code": "import os\nprint('0 1')", "mode": "run"},
    )
    verdict_unsafe = _poll_until_done(client, unsafe.json()["id"])
    assert verdict_unsafe["status"] == "SECURITY_REJECTED"

    monkeypatch.setattr(routes.rate_limiter, "limit", 2)
    routes.rate_limiter.reset()
    r1 = client.post("/api/v1/submissions", json={"problem_slug": "two-sum", "language": "python", "source_code": "print('0 1')", "mode": "run"})
    r2 = client.post("/api/v1/submissions", json={"problem_slug": "two-sum", "language": "python", "source_code": "print('0 1')", "mode": "run"})
    r3 = client.post("/api/v1/submissions", json={"problem_slug": "two-sum", "language": "python", "source_code": "print('0 1')", "mode": "run"})
    assert r1.status_code == 202
    assert r2.status_code == 202
    assert r3.status_code == 429


def test_collaborative_room_and_complexity_estimator(client: TestClient):
    room_res = client.post(
        "/api/v1/rooms",
        json={"title": "Mock SDE Round", "problem_slug": "two-sum", "language": "python"},
    )
    assert room_res.status_code == 201
    room_code = room_res.json()["room_code"]

    with client.websocket_connect(f"/api/v1/ws/rooms/{room_code}") as ws:
        ws.send_json({"type": "code_update", "code": "print('synced')", "language": "python"})
        msg = ws.receive_json()
        assert msg["code"] == "print('synced')"

    fetched = client.get(f"/api/v1/rooms/{room_code}").json()
    assert fetched["code"] == "print('synced')"

    assert "O(N^2)" in estimate_time_complexity("python", "for i in range(n):\n    for j in range(n):\n        pass")
    assert "O(N)" in estimate_time_complexity("python", TWO_SUM_PYTHON)


def test_resolve_execution_backend_falls_back_when_sandbox_image_missing(monkeypatch):
    from types import SimpleNamespace
    from app.services import sandbox

    monkeypatch.setattr(sandbox.shutil, "which", lambda _name: "/usr/bin/docker")
    calls = []

    def fake_run(cmd, **_kwargs):
        calls.append(cmd)
        if cmd[1] == "info":
            return SimpleNamespace(returncode=0)
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    assert sandbox.resolve_execution_backend("auto") == "local"
    assert len(calls) == 2
