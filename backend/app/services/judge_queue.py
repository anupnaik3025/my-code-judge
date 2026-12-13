import asyncio
from datetime import datetime, timezone
import json
from typing import Callable

from sqlalchemy.orm import Session

from app.db.models import Problem, Submission, TestCase, User
from app.services.sandbox import SandboxCaseInput, evaluate_submission
from app.services.ws_manager import ws_manager

DIFFICULTY_POINTS = {"Easy": 100, "Medium": 200, "Hard": 300}


def process_submission_job(submission_id: int, session_factory: Callable[[], Session]) -> dict | None:
    """Evaluate one queued submission synchronously inside a worker thread."""
    db = session_factory()
    try:
        sub = db.get(Submission, submission_id)
        if sub is None:
            return None

        problem = db.get(Problem, sub.problem_id)
        if problem is None:
            return None

        sub.status = "RUNNING"
        db.commit()

        cases_query = db.query(TestCase).filter(TestCase.problem_id == problem.id).order_by(TestCase.order_index)
        if sub.mode == "run":
            cases_query = cases_query.filter(TestCase.is_sample.is_(True))
        db_cases = cases_query.all()

        sandbox_cases = [
            SandboxCaseInput(
                index=idx,
                is_sample=bool(tc.is_sample),
                input_data=tc.input_data,
                expected_output=tc.expected_output,
            )
            for idx, tc in enumerate(db_cases, start=1)
        ]

        result = evaluate_submission(
            language=sub.language,
            source_code=sub.source_code,
            cases=sandbox_cases,
            timeout_seconds=max(1, (problem.time_limit_ms + 999) // 1000 + 1),
        )

        # Check prior AC before saving current status so user score/solved_count stay idempotent.
        already_solved = False
        if sub.mode == "submit" and sub.user_id is not None and result.status == "ACCEPTED":
            already_solved = (
                db.query(Submission.id)
                .filter(
                    Submission.user_id == sub.user_id,
                    Submission.problem_id == problem.id,
                    Submission.mode == "submit",
                    Submission.status == "ACCEPTED",
                    Submission.id != sub.id,
                )
                .first()
                is not None
            )

        sub.status = result.status
        sub.passed_count = result.passed_count
        sub.total_count = result.total_count
        sub.runtime_ms = result.runtime_ms
        sub.memory_kb = result.memory_kb
        sub.error_output = result.error_output
        sub.testcase_results_json = json.dumps(
            [
                {
                    "index": c.index,
                    "is_sample": c.is_sample,
                    "passed": c.passed,
                    "status": c.status,
                    "runtime_ms": c.runtime_ms,
                    "input_preview": c.input_preview,
                    "expected_preview": c.expected_preview,
                    "actual_preview": c.actual_preview,
                }
                for c in result.case_outcomes
            ]
        )

        if sub.mode == "submit":
            problem.submission_count += 1
            if result.status == "ACCEPTED":
                problem.accepted_count += 1
                if sub.user_id is not None and not already_solved:
                    user = db.get(User, sub.user_id)
                    if user is not None:
                        user.solved_count += 1
                        user.score += DIFFICULTY_POINTS.get(problem.difficulty, 100)

        db.commit()
        return {
            "submission_id": sub.id,
            "status": sub.status,
            "passed_count": sub.passed_count,
            "total_count": sub.total_count,
            "runtime_ms": sub.runtime_ms,
            "memory_kb": sub.memory_kb,
            "error_output": sub.error_output,
            "execution_backend": result.execution_backend,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        db.close()


class SubmissionQueue:
    """Async FIFO execution queue with background worker coroutines."""

    def __init__(self, session_factory: Callable[[], Session], worker_count: int = 2) -> None:
        self._session_factory = session_factory
        self._worker_count = worker_count
        self._queue: asyncio.Queue[int] | None = None
        self._workers: list[asyncio.Task[None]] = []

    async def start(self) -> None:
        """Initialize queue and worker tasks on app startup."""
        if self._queue is None:
            self._queue = asyncio.Queue()
        if not self._workers:
            self._workers = [
                asyncio.create_task(self._worker_loop(idx), name=f"judge-worker-{idx}")
                for idx in range(self._worker_count)
            ]

    async def stop(self) -> None:
        """Gracefully cancel worker tasks on shutdown."""
        for task in self._workers:
            task.cancel()
        if self._workers:
            await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()
        self._queue = None

    async def enqueue(self, submission_id: int) -> None:
        """Schedule a submission ID for asynchronous judging."""
        if self._queue is None:
            await self.start()
        assert self._queue is not None
        await self._queue.put(submission_id)

    async def _worker_loop(self, _worker_idx: int) -> None:
        """Consume submission IDs, run blocking sandbox work in a thread, and emit WS updates."""
        assert self._queue is not None
        while True:
            submission_id = await self._queue.get()
            try:
                await ws_manager.broadcast(
                    f"submission:{submission_id}",
                    {"submission_id": submission_id, "status": "RUNNING"},
                )
                payload = await asyncio.to_thread(process_submission_job, submission_id, self._session_factory)
                if payload:
                    await ws_manager.broadcast(f"submission:{submission_id}", payload)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                await ws_manager.broadcast(
                    f"submission:{submission_id}",
                    {"submission_id": submission_id, "status": "RUNTIME_ERROR", "error_output": str(exc)},
                )
            finally:
                self._queue.task_done()
