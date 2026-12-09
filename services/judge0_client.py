"""Pluggable code execution backends for Python, C, and C++: Judge0 CE (prod) and LocalSubprocess (dev only)."""
from __future__ import annotations

import base64
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from typing import Protocol, Sequence

from services.normalizer import normalize_output

JUDGE0_LANGUAGE_IDS = {
    "python": 71,  # Python 3
    "c": 50,       # C (GCC 9.2.0)
    "cpp": 54,     # C++ (GCC 9.2.0)
}


@dataclass(frozen=True)
class TestCaseSpec:
    case_id: int
    stdin: str
    expected_output: str
    time_limit_ms: int = 2000
    memory_limit_kb: int = 131072


@dataclass(frozen=True)
class ExecutionResult:
    case_id: int
    status: str  # PASSED | FAILED | COMPILE_ERROR | RUNTIME_ERROR | TLE
    passed: bool
    stdout: str
    stderr: str
    status_desc: str
    exec_time_ms: int | None = None


class RunnerBackend(Protocol):
    def evaluate_batch(
        self,
        source_code: str,
        cases: Sequence[TestCaseSpec],
        language: str = "python",
    ) -> list[ExecutionResult]:
        ...


def _b64_encode(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def _b64_decode(value: str | None) -> str:
    if not value:
        return ""
    return base64.b64decode(value.encode("ascii")).decode("utf-8", errors="replace")


class Judge0Backend:
    """
    Submits test cases in batch to a Judge0 CE server using base64 encoding.

    Supports Python 3 (71), C (50), and C++ (54).
    """

    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        poll_interval_s: float = 0.5,
        max_wait_s: float = 25.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.poll_interval_s = poll_interval_s
        self.max_wait_s = max_wait_s

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-Auth-Token"] = self.api_key
        return headers

    def evaluate_batch(
        self,
        source_code: str,
        cases: Sequence[TestCaseSpec],
        language: str = "python",
    ) -> list[ExecutionResult]:
        if not cases:
            return []

        import httpx  # Imported lazily so unit tests without httpx can use LocalSubprocessBackend

        lang_id = JUDGE0_LANGUAGE_IDS.get(language, 71)
        submissions_payload = [
            {
                "language_id": lang_id,
                "source_code": _b64_encode(source_code),
                "stdin": _b64_encode(case.stdin),
                "expected_output": _b64_encode(normalize_output(case.expected_output)),
                "cpu_time_limit": max(0.5, case.time_limit_ms / 1000.0),
                "memory_limit": case.memory_limit_kb,
            }
            for case in cases
        ]

        with httpx.Client(timeout=15.0, headers=self._headers()) as client:
            create_resp = client.post(
                f"{self.base_url}/submissions/batch?base64_encoded=true",
                json={"submissions": submissions_payload},
            )
            create_resp.raise_for_status()
            tokens = [item["token"] for item in create_resp.json()]

            deadline = time.monotonic() + self.max_wait_s
            raw_results: list[dict] = []
            while time.monotonic() < deadline:
                poll_resp = client.get(
                    f"{self.base_url}/submissions/batch",
                    params={
                        "tokens": ",".join(tokens),
                        "base64_encoded": "true",
                        "fields": "token,status,stdout,stderr,compile_output,time",
                    },
                )
                poll_resp.raise_for_status()
                raw_results = poll_resp.json().get("submissions", [])
                if raw_results and all(r.get("status", {}).get("id", 0) > 2 for r in raw_results):
                    break
                time.sleep(self.poll_interval_s)

        if not raw_results or any(r.get("status", {}).get("id", 0) <= 2 for r in raw_results):
            return [
                ExecutionResult(
                    case_id=case.case_id,
                    status="TLE",
                    passed=False,
                    stdout="",
                    stderr="Judge0 evaluation timed out waiting for worker.",
                    status_desc="Evaluation Timeout",
                )
                for case in cases
            ]

        return [self._map_result(case, item) for case, item in zip(cases, raw_results)]

    @staticmethod
    def _map_result(case: TestCaseSpec, item: dict) -> ExecutionResult:
        status_obj = item.get("status") or {}
        status_id = int(status_obj.get("id", 0))
        status_desc = str(status_obj.get("description", "Unknown"))
        stdout = _b64_decode(item.get("stdout"))
        stderr = _b64_decode(item.get("stderr"))
        compile_out = _b64_decode(item.get("compile_output"))
        exec_time_ms = int(float(item["time"]) * 1000) if item.get("time") else None

        norm_actual = normalize_output(stdout)
        norm_expected = normalize_output(case.expected_output)

        if status_id == 6:
            return ExecutionResult(
                case_id=case.case_id,
                status="COMPILE_ERROR",
                passed=False,
                stdout=norm_actual,
                stderr=compile_out or stderr,
                status_desc=status_desc,
                exec_time_ms=exec_time_ms,
            )
        if status_id == 5:
            return ExecutionResult(
                case_id=case.case_id,
                status="TLE",
                passed=False,
                stdout=norm_actual,
                stderr=stderr or "Time Limit Exceeded",
                status_desc=status_desc,
                exec_time_ms=exec_time_ms,
            )
        if status_id >= 7:
            return ExecutionResult(
                case_id=case.case_id,
                status="RUNTIME_ERROR",
                passed=False,
                stdout=norm_actual,
                stderr=stderr,
                status_desc=status_desc,
                exec_time_ms=exec_time_ms,
            )

        passed = status_id == 3 or (status_id == 4 and norm_actual == norm_expected)
        return ExecutionResult(
            case_id=case.case_id,
            status="PASSED" if passed else "FAILED",
            passed=passed,
            stdout=norm_actual,
            stderr=stderr,
            status_desc="Accepted" if passed else status_desc,
            exec_time_ms=exec_time_ms,
        )


class LocalSubprocessBackend:
    """
    Development-only local runner for Python, C (gcc), and C++ (g++).

    Do NOT expose untrusted public traffic to this backend in production; deploy
    Judge0 CE on a Linux VPS for cgroup/isolate sandboxing.
    """

    def evaluate_batch(
        self,
        source_code: str,
        cases: Sequence[TestCaseSpec],
        language: str = "python",
    ) -> list[ExecutionResult]:
        if not cases:
            return []

        with tempfile.TemporaryDirectory() as tmpdir:
            cmd, compile_err = self._prepare_command(source_code, language, tmpdir)
            if compile_err is not None:
                return [
                    ExecutionResult(
                        case_id=case.case_id,
                        status="COMPILE_ERROR",
                        passed=False,
                        stdout="",
                        stderr=compile_err,
                        status_desc="Compilation / Syntax Error",
                    )
                    for case in cases
                ]

            return [self._run_case(cmd, case, tmpdir) for case in cases]

    @staticmethod
    def _prepare_command(source_code: str, language: str, tmpdir: str) -> tuple[list[str], str | None]:
        if language == "python":
            try:
                compile(source_code, "<student_submission>", "exec")
            except SyntaxError as exc:
                return [], f"SyntaxError on line {exc.lineno}: {exc.msg}"
            script_path = f"{tmpdir}/main.py"
            with open(script_path, "w", encoding="utf-8") as fh:
                fh.write(source_code)
            return [sys.executable, "-I", script_path], None

        if language in {"c", "cpp"}:
            ext = "c" if language == "c" else "cpp"
            compiler = shutil.which("gcc" if language == "c" else "g++")
            if not compiler:
                return [], f"No local {language.upper()} compiler found. Configure Judge0 for production."
            src_path = f"{tmpdir}/main.{ext}"
            bin_path = f"{tmpdir}/main.out"
            with open(src_path, "w", encoding="utf-8") as fh:
                fh.write(source_code)
            std_flag = "-std=c11" if language == "c" else "-std=c++17"
            comp = subprocess.run(
                [compiler, std_flag, "-O2", src_path, "-o", bin_path],
                capture_output=True,
                text=True,
                timeout=10,
                cwd=tmpdir,
            )
            if comp.returncode != 0:
                return [], (comp.stderr or comp.stdout or "Compilation failed.").strip()
            return [bin_path], None

        return [], f"Unsupported compiled/interpreted language: {language}"

    @staticmethod
    def _run_case(cmd: list[str], case: TestCaseSpec, cwd: str) -> ExecutionResult:
        timeout_s = max(0.5, case.time_limit_ms / 1000.0)
        started = time.monotonic()
        try:
            proc = subprocess.run(
                cmd,
                input=case.stdin,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                cwd=cwd,
            )
            elapsed_ms = int((time.monotonic() - started) * 1000)
        except subprocess.TimeoutExpired:
            return ExecutionResult(
                case_id=case.case_id,
                status="TLE",
                passed=False,
                stdout="",
                stderr=f"Program exceeded {timeout_s:.1f}s time limit.",
                status_desc="Time Limit Exceeded",
                exec_time_ms=int(timeout_s * 1000),
            )

        norm_actual = normalize_output(proc.stdout)
        norm_expected = normalize_output(case.expected_output)

        if proc.returncode != 0:
            return ExecutionResult(
                case_id=case.case_id,
                status="RUNTIME_ERROR",
                passed=False,
                stdout=norm_actual,
                stderr=proc.stderr.strip(),
                status_desc="Runtime Error",
                exec_time_ms=elapsed_ms,
            )

        passed = norm_actual == norm_expected
        return ExecutionResult(
            case_id=case.case_id,
            status="PASSED" if passed else "FAILED",
            passed=passed,
            stdout=norm_actual,
            stderr=proc.stderr.strip(),
            status_desc="Accepted" if passed else "Wrong Answer",
            exec_time_ms=elapsed_ms,
        )


def get_runner_backend(backend_name: str, judge0_url: str = "", judge0_api_key: str = "") -> RunnerBackend:
    if backend_name == "judge0":
        return Judge0Backend(base_url=judge0_url, api_key=judge0_api_key)
    return LocalSubprocessBackend()
