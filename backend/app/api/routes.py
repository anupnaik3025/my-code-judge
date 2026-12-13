import json
import secrets
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.db.models import InterviewRoom, Problem, Submission, User
from app.db.session import SessionLocal, get_db
from app.schemas import (
    AuthResponse,
    LeaderboardEntry,
    LoginRequest,
    ProblemDetail,
    ProblemSummary,
    RegisterRequest,
    RoomCreateRequest,
    RoomResponse,
    SubmissionCreateRequest,
    SubmissionResponse,
    TestCaseResult,
    UserPublic,
)
from app.services.complexity_analyzer import estimate_time_complexity
from app.services.judge_queue import SubmissionQueue
from app.services.rate_limiter import SlidingWindowRateLimiter
from app.services.sandbox import resolve_execution_backend
from app.services.ws_manager import ws_manager

router = APIRouter(prefix="/api/v1")

_settings = get_settings()
submission_queue = SubmissionQueue(SessionLocal, worker_count=2)
rate_limiter = SlidingWindowRateLimiter(
    limit=_settings.rate_limit_submissions_per_minute,
    window_seconds=60,
    redis_url=_settings.redis_url,
)


def _user_public(user: User) -> UserPublic:
    """Map User ORM row to public schema."""
    return UserPublic(
        id=user.id,
        username=user.username,
        email=user.email,
        solved_count=user.solved_count,
        score=user.score,
    )


def get_optional_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Decode Bearer JWT if supplied; return None for anonymous visitors."""
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        return None
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        return None
    return db.get(User, user_id)


def require_user(user: Optional[User] = Depends(get_optional_user)) -> User:
    """Enforce an authenticated user for protected endpoints."""
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return user


def _acceptance_rate(problem: Problem) -> float:
    """Compute percentage acceptance rate cleanly."""
    if problem.submission_count == 0:
        return 0.0
    return round((problem.accepted_count / problem.submission_count) * 100.0, 1)


def _problem_summary(problem: Problem, solved_ids: set[int]) -> ProblemSummary:
    """Map Problem ORM row to list summary."""
    return ProblemSummary(
        id=problem.id,
        slug=problem.slug,
        title=problem.title,
        difficulty=problem.difficulty,
        category=problem.category,
        acceptance_rate=_acceptance_rate(problem),
        submission_count=problem.submission_count,
        solved_by_me=problem.id in solved_ids,
    )


def _submission_response(sub: Submission, problem: Problem) -> SubmissionResponse:
    """Serialize Submission row along with parsed per-case outcomes and complexity hint."""
    raw_cases = json.loads(sub.testcase_results_json or "[]")
    return SubmissionResponse(
        id=sub.id,
        problem_slug=problem.slug,
        problem_title=problem.title,
        language=sub.language,
        mode=sub.mode,
        status=sub.status,
        passed_count=sub.passed_count,
        total_count=sub.total_count,
        runtime_ms=sub.runtime_ms,
        memory_kb=sub.memory_kb,
        error_output=sub.error_output,
        testcase_results=[TestCaseResult(**item) for item in raw_cases],
        created_at=sub.created_at,
        estimated_complexity=estimate_time_complexity(sub.language, sub.source_code),
    )


def _solved_problem_ids(db: Session, user: Optional[User]) -> set[int]:
    """Return problem IDs already solved by the active user."""
    if user is None:
        return set()
    rows = (
        db.query(Submission.problem_id)
        .filter(
            Submission.user_id == user.id,
            Submission.mode == "submit",
            Submission.status == "ACCEPTED",
        )
        .distinct()
        .all()
    )
    return {row[0] for row in rows}


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    """Health check exposing active sandbox mode and problem catalog count."""
    settings = get_settings()
    problem_count = db.query(Problem.id).count()
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.environment,
        "execution_backend": resolve_execution_backend(settings.execution_mode),
        "rate_limit_per_minute": rate_limiter.limit,
        "problem_count": problem_count,
    }


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Register a new user account and issue a JWT token."""
    conflict = (
        db.query(User)
        .filter((User.username == payload.username) | (User.email == payload.email.lower()))
        .first()
    )
    if conflict is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username or email already registered.")

    user = User(
        username=payload.username,
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(str(user.id), {"username": user.username})
    return AuthResponse(access_token=token, user=_user_public(user))


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Authenticate by username or email and return a fresh JWT."""
    ident = payload.identifier.strip()
    user = db.query(User).filter((User.username == ident) | (User.email == ident.lower())).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")
    token = create_access_token(str(user.id), {"username": user.username})
    return AuthResponse(access_token=token, user=_user_public(user))


@router.get("/auth/me", response_model=UserPublic)
def me(user: User = Depends(require_user)) -> UserPublic:
    """Return the authenticated user's profile and score."""
    return _user_public(user)


@router.get("/problems", response_model=list[ProblemSummary])
def list_problems(
    difficulty: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[ProblemSummary]:
    """List DSA problems with optional difficulty, category, and keyword filters."""
    query = db.query(Problem)
    if difficulty and difficulty.lower() != "all":
        query = query.filter(Problem.difficulty.ilike(difficulty))
    if category and category.lower() != "all":
        query = query.filter(Problem.category.ilike(category))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(Problem.title.ilike(term) | Problem.category.ilike(term))

    problems = query.order_by(Problem.id.asc()).all()
    solved = _solved_problem_ids(db, user)
    return [_problem_summary(p, solved) for p in problems]


@router.get("/problems/{slug}", response_model=ProblemDetail)
def get_problem(
    slug: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> ProblemDetail:
    """Return full problem specification, examples, and starter templates."""
    problem = db.query(Problem).filter(Problem.slug == slug).first()
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")
    solved = _solved_problem_ids(db, user)
    return ProblemDetail(
        id=problem.id,
        slug=problem.slug,
        title=problem.title,
        difficulty=problem.difficulty,
        category=problem.category,
        acceptance_rate=_acceptance_rate(problem),
        submission_count=problem.submission_count,
        solved_by_me=problem.id in solved,
        statement=problem.statement,
        constraints=problem.constraints,
        examples=json.loads(problem.examples_json),
        starter_code=json.loads(problem.starter_code_json),
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
    )


@router.post("/submissions", response_model=SubmissionResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_submission(
    payload: SubmissionCreateRequest,
    request: Request,
    response: Response,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> SubmissionResponse:
    """Rate-limit, persist, and enqueue an asynchronous code run or submission."""
    client_host = request.client.host if request.client else "unknown"
    actor_key = f"user:{user.id}" if user is not None else f"ip:{client_host}"
    limit_decision = rate_limiter.check_and_consume(actor_key)

    response.headers["X-RateLimit-Limit"] = str(limit_decision.limit)
    response.headers["X-RateLimit-Remaining"] = str(limit_decision.remaining)
    if not limit_decision.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Submission rate limit exceeded. Try again in {limit_decision.retry_after_seconds}s.",
            headers={"Retry-After": str(limit_decision.retry_after_seconds)},
        )

    problem = db.query(Problem).filter(Problem.slug == payload.problem_slug).first()
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")

    submission = Submission(
        user_id=user.id if user is not None else None,
        problem_id=problem.id,
        room_code=payload.room_code,
        language=payload.language,
        source_code=payload.source_code,
        mode=payload.mode,
        status="QUEUED",
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    await submission_queue.enqueue(submission.id)
    return _submission_response(submission, problem)


@router.get("/submissions", response_model=list[SubmissionResponse])
def list_submissions(
    problem_slug: Optional[str] = Query(default=None),
    mine: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=50),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> list[SubmissionResponse]:
    """List recent submissions filtered optionally by problem or current user."""
    query = db.query(Submission, Problem).join(Problem, Submission.problem_id == Problem.id)
    if problem_slug:
        query = query.filter(Problem.slug == problem_slug)
    if mine:
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in to view your submissions.")
        query = query.filter(Submission.user_id == user.id)

    rows = query.order_by(Submission.created_at.desc(), Submission.id.desc()).limit(limit).all()
    return [_submission_response(sub, prob) for sub, prob in rows]


@router.get("/submissions/{submission_id}", response_model=SubmissionResponse)
def get_submission(submission_id: int, db: Session = Depends(get_db)) -> SubmissionResponse:
    """Fetch a submission's latest status, test-case diffs, and complexity heuristic."""
    row = (
        db.query(Submission, Problem)
        .join(Problem, Submission.problem_id == Problem.id)
        .filter(Submission.id == submission_id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    sub, prob = row
    return _submission_response(sub, prob)


@router.get("/leaderboard", response_model=list[LeaderboardEntry])
def get_leaderboard(limit: int = Query(default=20, ge=1, le=100), db: Session = Depends(get_db)) -> list[LeaderboardEntry]:
    """Return top candidates ordered by score and unique solved count."""
    users = db.query(User).order_by(User.score.desc(), User.solved_count.desc(), User.id.asc()).limit(limit).all()
    return [
        LeaderboardEntry(rank=idx, username=u.username, solved_count=u.solved_count, score=u.score)
        for idx, u in enumerate(users, start=1)
    ]


@router.post("/rooms", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def create_room(
    payload: RoomCreateRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
) -> RoomResponse:
    """Create a shareable live collaborative coding interview room."""
    problem = db.query(Problem).filter(Problem.slug == payload.problem_slug).first()
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")

    starter_map = json.loads(problem.starter_code_json)
    initial_code = starter_map.get(payload.language, "")
    room_code = f"MCJ-{secrets.token_hex(3).upper()}"

    room = InterviewRoom(
        room_code=room_code,
        title=payload.title.strip(),
        problem_slug=problem.slug,
        language=payload.language,
        code=initial_code,
        created_by_id=user.id if user is not None else None,
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    return RoomResponse(
        room_code=room.room_code,
        title=room.title,
        problem_slug=room.problem_slug,
        language=room.language,
        code=room.code,
        updated_at=room.updated_at,
    )


@router.get("/rooms/{room_code}", response_model=RoomResponse)
def get_room(room_code: str, db: Session = Depends(get_db)) -> RoomResponse:
    """Fetch an existing collaborative room snapshot."""
    room = db.query(InterviewRoom).filter(InterviewRoom.room_code == room_code.upper()).first()
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview room not found.")
    return RoomResponse(
        room_code=room.room_code,
        title=room.title,
        problem_slug=room.problem_slug,
        language=room.language,
        code=room.code,
        updated_at=room.updated_at,
    )


@router.websocket("/ws/submissions/{submission_id}")
async def submission_ws(websocket: WebSocket, submission_id: int) -> None:
    """Stream real-time submission state transitions until completion."""
    channel = f"submission:{submission_id}"
    await ws_manager.connect(channel, websocket)
    db = SessionLocal()
    try:
        sub = db.get(Submission, submission_id)
        if sub is not None:
            await websocket.send_text(
                json.dumps(
                    {
                        "submission_id": sub.id,
                        "status": sub.status,
                        "passed_count": sub.passed_count,
                        "total_count": sub.total_count,
                        "runtime_ms": sub.runtime_ms,
                        "memory_kb": sub.memory_kb,
                        "error_output": sub.error_output,
                    }
                )
            )
    finally:
        db.close()

    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(channel, websocket)


@router.websocket("/ws/rooms/{room_code}")
async def room_ws(websocket: WebSocket, room_code: str) -> None:
    """Relay real-time code, language, and chat messages across interview room peers."""
    normalized = room_code.upper()
    channel = f"room:{normalized}"
    await ws_manager.connect(channel, websocket)
    try:
        while True:
            raw = await websocket.receive_text()
            data = json.loads(raw)
            event_type = data.get("type", "")
            if event_type in {"code_update", "language_update", "problem_update"}:
                db = SessionLocal()
                try:
                    room = db.query(InterviewRoom).filter(InterviewRoom.room_code == normalized).first()
                    if room is not None:
                        if "code" in data and isinstance(data["code"], str):
                            room.code = data["code"]
                        if "language" in data and data["language"] in {"python", "javascript", "java"}:
                            room.language = data["language"]
                        if "problem_slug" in data and isinstance(data["problem_slug"], str):
                            room.problem_slug = data["problem_slug"]
                        db.commit()
                finally:
                    db.close()
            await ws_manager.broadcast(channel, data)
    except WebSocketDisconnect:
        ws_manager.disconnect(channel, websocket)
