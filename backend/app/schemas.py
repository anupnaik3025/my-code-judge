from datetime import datetime
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, Field

SupportedLanguage = Literal["python", "javascript", "java"]
SubmissionMode = Literal["run", "submit"]
EmailField = Annotated[str, Field(min_length=5, max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]


class RegisterRequest(BaseModel):
    """Payload to register a new candidate account."""

    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_-]+$")
    email: EmailField
    password: str = Field(min_length=6, max_length=128)


class LoginRequest(BaseModel):
    """Payload to authenticate an existing user."""

    identifier: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    """Public profile summary returned with auth responses."""

    id: int
    username: str
    email: str
    solved_count: int
    score: int


class AuthResponse(BaseModel):
    """JWT access token paired with user profile."""

    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class ProblemExample(BaseModel):
    """Sample input/output/explanation rendered on the problem card."""

    input: str
    output: str
    explanation: str = ""


class ProblemSummary(BaseModel):
    """Lightweight problem row for the catalog table."""

    id: int
    slug: str
    title: str
    difficulty: str
    category: str
    acceptance_rate: float
    submission_count: int
    solved_by_me: bool = False


class ProblemDetail(ProblemSummary):
    """Full problem specification including examples and starter templates."""

    statement: str
    constraints: str
    examples: list[ProblemExample]
    starter_code: dict[str, str]
    time_limit_ms: int
    memory_limit_mb: int


class SubmissionCreateRequest(BaseModel):
    """Request to run sample cases or submit against all hidden tests."""

    problem_slug: str = Field(min_length=1, max_length=80)
    language: SupportedLanguage
    source_code: str = Field(min_length=1, max_length=50_000)
    mode: SubmissionMode = "submit"
    room_code: Optional[str] = Field(default=None, max_length=24)


class TestCaseResult(BaseModel):
    """Per-test-case execution telemetry."""

    index: int
    is_sample: bool
    passed: bool
    status: str
    runtime_ms: int
    input_preview: Optional[str] = None
    expected_preview: Optional[str] = None
    actual_preview: Optional[str] = None


class SubmissionResponse(BaseModel):
    """Complete submission status and test-case verdict payload."""

    id: int
    problem_slug: str
    problem_title: str
    language: str
    mode: str
    status: str
    passed_count: int
    total_count: int
    runtime_ms: int
    memory_kb: int
    error_output: str
    testcase_results: list[TestCaseResult]
    created_at: datetime
    estimated_complexity: str = ""


class LeaderboardEntry(BaseModel):
    """Ranked user entry on the live scoreboard."""

    rank: int
    username: str
    solved_count: int
    score: int


class RoomCreateRequest(BaseModel):
    """Request to create a real-time collaborative coding room."""

    title: str = Field(min_length=2, max_length=120)
    problem_slug: str = Field(min_length=1, max_length=80)
    language: SupportedLanguage = "python"


class RoomResponse(BaseModel):
    """Snapshot of an interview room state."""

    room_code: str
    title: str
    problem_slug: str
    language: str
    code: str
    updated_at: datetime
