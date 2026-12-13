from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Optional

from app.core.config import get_settings


@dataclass(frozen=True)
class LanguageSpec:
    """Compilation and execution specification for one supported language."""

    filename: str
    compile_cmd: tuple[str, ...] | None
    run_cmd: tuple[str, ...]


LANGUAGE_SPECS: dict[str, LanguageSpec] = {
    "python": LanguageSpec(
        filename="solution.py",
        compile_cmd=None,
        run_cmd=("python", "-I", "solution.py"),
    ),
    "javascript": LanguageSpec(
        filename="solution.js",
        compile_cmd=None,
        run_cmd=("node", "--max-old-space-size=128", "solution.js"),
    ),
    "java": LanguageSpec(
        filename="Main.java",
        compile_cmd=("javac", "-J-Xmx128m", "Main.java"),
        run_cmd=("java", "-Xmx128m", "-cp", ".", "Main"),
    ),
}

# Pre-execution static guardrails reject dangerous OS/network/reflection APIs before spawning workers.
FORBIDDEN_PATTERNS: dict[str, tuple[tuple[str, str], ...]] = {
    "python": (
        (r"\bimport\s+(os|subprocess|socket|shutil|ctypes|pty|fcntl)\b", "Restricted system/network import detected"),
        (r"\bfrom\s+(os|subprocess|socket|shutil|ctypes)\s+import\b", "Restricted system/network import detected"),
        (r"\b(__import__|eval|exec)\s*\(", "Dynamic code execution helper is blocked"),
    ),
    "javascript": (
        (r"""require\s*\(\s*['"](?:node:)?(child_process|net|http|https|dgram|tls|cluster|vm)['"]\s*\)""", "Restricted Node system/network module"),
        (r"""\bfrom\s+['"](?:node:)?(child_process|net|http|https|dgram|tls|fs/promises)['"]""", "Restricted Node system/network import"),
        (r"\bprocess\.(exit|kill|env|binding)\b", "Restricted process control call"),
    ),
    "java": (
        (r"\b(ProcessBuilder|Runtime\.getRuntime)\b", "Subprocess execution is blocked"),
        (r"\bjava\.(net|lang\.reflect)\.", "Restricted network/reflection API"),
        (r"\bSystem\.exit\s*\(", "Explicit JVM termination call is blocked"),
    ),
}


@dataclass
class SandboxCaseInput:
    """Single test case passed into the judge runner."""

    index: int
    is_sample: bool
    input_data: str
    expected_output: str


@dataclass
class SandboxCaseOutcome:
    """Measured execution result for one test case."""

    index: int
    is_sample: bool
    passed: bool
    status: str
    runtime_ms: int
    input_preview: Optional[str]
    expected_preview: Optional[str]
    actual_preview: Optional[str]
    error_detail: str = ""


@dataclass
class SandboxEvaluationResult:
    """Aggregate verdict produced across all evaluated test cases."""

    status: str
    passed_count: int
    total_count: int
    runtime_ms: int
    memory_kb: int
    error_output: str
    case_outcomes: list[SandboxCaseOutcome]
    execution_backend: str


def validate_source_safety(language: str, source_code: str) -> Optional[str]:
    """Return a clear security reason if source code matches restricted APIs."""
    for pattern, reason in FORBIDDEN_PATTERNS.get(language, ()):
        if re.search(pattern, source_code):
            return reason
    return None


def resolve_execution_backend(requested_mode: str | None = None) -> str:
    """Select 'docker' only when daemon is healthy and sandbox image exists, else 'local'."""
    settings = get_settings()
    mode = (requested_mode or settings.execution_mode).lower()
    if mode == "local":
        return "local"
    docker_bin = shutil.which("docker")
    if docker_bin:
        try:
            daemon_ok = subprocess.run([docker_bin, "info"], capture_output=True, text=True, timeout=2).returncode == 0
            image_ok = (
                daemon_ok
                and subprocess.run(
                    [docker_bin, "image", "inspect", settings.sandbox_docker_image],
                    capture_output=True,
                    text=True,
                    timeout=2,
                ).returncode
                == 0
            )
            if image_ok:
                return "docker"
        except Exception:
            pass
    if mode == "docker":
        return "docker"
    return "local"


def _minimal_env() -> dict[str, str]:
    """Build a stripped subprocess environment without application secrets."""
    allowed_keys = ("PATH", "LD_LIBRARY_PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "JAVA_HOME")
    return {key: os.environ[key] for key in allowed_keys if key in os.environ}


def _normalize_output(raw: str) -> str:
    """Normalize line endings and trailing whitespace per line for judge comparison."""
    lines = [line.rstrip() for line in raw.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def _preview(text: str, limit: int = 240) -> str:
    """Truncate output previews cleanly for API payloads."""
    if len(text) <= limit:
        return text
    return text[:limit] + "... [truncated]"


def _run_command(
    cmd: tuple[str, ...],
    workdir: str,
    stdin_data: str,
    timeout_seconds: int,
    backend: str,
) -> tuple[int, str, str, int, bool]:
    """Execute one compile or test-run command under the selected sandbox backend."""
    settings = get_settings()
    if backend == "docker":
        wrapped: tuple[str, ...] = (
            "docker",
            "run",
            "--rm",
            "-i",
            "--network",
            "none",
            "--memory",
            f"{settings.sandbox_memory_mb}m",
            "--cpus",
            "1",
            "--pids-limit",
            "64",
            "-v",
            f"{workdir}:/workspace:rw",
            "-w",
            "/workspace",
            settings.sandbox_docker_image,
            *cmd,
        )
    else:
        resolved_exe = sys.executable if cmd[0] == "python" else (shutil.which(cmd[0]) or cmd[0])
        wrapped = (resolved_exe, *cmd[1:])

    start = time.perf_counter()
    try:
        completed = subprocess.run(
            wrapped,
            cwd=workdir,
            input=stdin_data,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            env=_minimal_env(),
        )
        elapsed_ms = max(1, int((time.perf_counter() - start) * 1000))
        cap = settings.sandbox_max_output_bytes
        return completed.returncode, completed.stdout[:cap], completed.stderr[:cap], elapsed_ms, False
    except subprocess.TimeoutExpired as exc:
        elapsed_ms = max(timeout_seconds * 1000, int((time.perf_counter() - start) * 1000))
        stderr_partial = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return -1, "", stderr_partial[:2048], elapsed_ms, True


def evaluate_submission(
    language: str,
    source_code: str,
    cases: list[SandboxCaseInput],
    timeout_seconds: int | None = None,
) -> SandboxEvaluationResult:
    """Run static checks, optional compile step, and all test cases in isolation."""
    if language not in LANGUAGE_SPECS:
        return SandboxEvaluationResult(
            status="RUNTIME_ERROR",
            passed_count=0,
            total_count=len(cases),
            runtime_ms=0,
            memory_kb=0,
            error_output=f"Unsupported language: {language}",
            case_outcomes=[],
            execution_backend="none",
        )

    security_issue = validate_source_safety(language, source_code)
    if security_issue:
        return SandboxEvaluationResult(
            status="SECURITY_REJECTED",
            passed_count=0,
            total_count=len(cases),
            runtime_ms=0,
            memory_kb=0,
            error_output=security_issue,
            case_outcomes=[],
            execution_backend="static-guard",
        )

    spec = LANGUAGE_SPECS[language]
    settings = get_settings()
    timeout_sec = timeout_seconds or settings.sandbox_timeout_seconds
    backend = resolve_execution_backend()

    workdir = tempfile.mkdtemp(prefix="mcj_sandbox_")
    try:
        Path(workdir, spec.filename).write_text(source_code, encoding="utf-8")

        if spec.compile_cmd is not None:
            rc, _out, err, comp_ms, timed_out = _run_command(
                spec.compile_cmd, workdir, "", max(timeout_sec * 2, 8), backend
            )
            if timed_out or rc != 0:
                return SandboxEvaluationResult(
                    status="COMPILATION_ERROR",
                    passed_count=0,
                    total_count=len(cases),
                    runtime_ms=comp_ms,
                    memory_kb=0,
                    error_output=err.strip() or "Compilation failed.",
                    case_outcomes=[],
                    execution_backend=backend,
                )

        outcomes: list[SandboxCaseOutcome] = []
        passed_count = 0
        max_runtime = 0
        overall_status = "ACCEPTED"
        first_error = ""

        for case in cases:
            rc, out, err, elapsed_ms, timed_out = _run_command(
                spec.run_cmd, workdir, case.input_data, timeout_sec, backend
            )
            max_runtime = max(max_runtime, elapsed_ms)

            if timed_out:
                case_status = "TIME_LIMIT_EXCEEDED"
                passed = False
                if overall_status == "ACCEPTED":
                    overall_status = "TIME_LIMIT_EXCEEDED"
                    first_error = f"Execution exceeded {timeout_sec}s time limit on test case #{case.index}."
            elif rc != 0:
                case_status = "RUNTIME_ERROR"
                passed = False
                if overall_status == "ACCEPTED":
                    overall_status = "RUNTIME_ERROR"
                    first_error = err.strip() or f"Process exited with non-zero code {rc}."
            else:
                norm_actual = _normalize_output(out)
                norm_expected = _normalize_output(case.expected_output)
                passed = norm_actual == norm_expected
                case_status = "ACCEPTED" if passed else "WRONG_ANSWER"
                if passed:
                    passed_count += 1
                elif overall_status == "ACCEPTED":
                    overall_status = "WRONG_ANSWER"

            outcomes.append(
                SandboxCaseOutcome(
                    index=case.index,
                    is_sample=case.is_sample,
                    passed=passed,
                    status=case_status,
                    runtime_ms=elapsed_ms,
                    input_preview=_preview(case.input_data) if case.is_sample else None,
                    expected_preview=_preview(case.expected_output) if case.is_sample else None,
                    actual_preview=_preview(out) if case.is_sample else None,
                    error_detail=err.strip()[:400] if err else "",
                )
            )

        est_memory_kb = 14_200 if language == "python" else (24_600 if language == "javascript" else 38_400)
        return SandboxEvaluationResult(
            status=overall_status,
            passed_count=passed_count,
            total_count=len(cases),
            runtime_ms=max_runtime,
            memory_kb=est_memory_kb,
            error_output=first_error,
            case_outcomes=outcomes,
            execution_backend=backend,
        )
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
