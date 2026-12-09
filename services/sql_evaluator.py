"""Isolated in-memory SQLite evaluator for CBSE Class 11-12 SQL labs."""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class SQLEvalResult:
    passed: bool
    status: str  # PASSED | FAILED | COMPILE_ERROR | RUNTIME_ERROR | TLE
    columns: list[str]
    rows: list[list]
    formatted_output: str
    error_message: str = ""
    exec_time_ms: int = 0


def _strip_leading_comments(sql: str) -> str:
    lines = []
    for line in sql.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def _format_table(columns: list[str], rows: list[list]) -> str:
    if not columns:
        return "(no columns)"
    header = " | ".join(str(c) for c in columns)
    body = [" | ".join(str(cell) for cell in row) for row in rows]
    return "\n".join([header, *body]) if body else f"{header}\n(0 rows)"


class SQLEvaluator:
    """
    Grades single-statement student SQL queries inside an ephemeral `:memory:` SQLite DB.

    Uses `set_progress_handler` to abort runaway queries (e.g. infinite recursive CTEs).
    """

    def __init__(self, timeout_ms: int = 500, max_vm_ops: int = 250_000) -> None:
        self.timeout_ms = timeout_ms
        self.max_vm_ops = max_vm_ops

    def run_query(
        self,
        setup_sql: str,
        student_sql: str,
        read_only: bool = True,
    ) -> tuple[bool, list[str], list[list], str, str, int]:
        cleaned = _strip_leading_comments(student_sql)
        if not cleaned:
            return False, [], [], "COMPILE_ERROR", "SQL query cannot be empty.", 0

        # Allow one optional trailing semicolon; reject multi-statement scripts from students.
        body = cleaned.rstrip(";").strip()
        if ";" in body:
            return (
                False,
                [],
                [],
                "COMPILE_ERROR",
                "Please submit a single SQL statement without multiple semicolons.",
                0,
            )

        if read_only:
            first_kw = body.split(None, 1)[0].upper()
            if first_kw not in {"SELECT", "WITH"}:
                return (
                    False,
                    [],
                    [],
                    "COMPILE_ERROR",
                    "Only SELECT queries are allowed for this SQL lab.",
                    0,
                )

        conn = sqlite3.connect(":memory:")
        try:
            if setup_sql.strip():
                conn.executescript(setup_sql)

            started = time.monotonic()
            ops_counter = 0

            def _progress() -> int:
                nonlocal ops_counter
                ops_counter += 1000
                if (time.monotonic() - started) * 1000 > self.timeout_ms or ops_counter > self.max_vm_ops:
                    return 1  # Non-zero aborts SQLite execution
                return 0

            conn.set_progress_handler(_progress, 1000)
            cursor = conn.execute(body)
            columns = [desc[0] for desc in (cursor.description or [])]
            rows = [list(r) for r in cursor.fetchall()]
            elapsed_ms = int((time.monotonic() - started) * 1000)
            return True, columns, rows, "OK", "", elapsed_ms
        except sqlite3.OperationalError as exc:
            msg = str(exc)
            if "interrupted" in msg.lower():
                return False, [], [], "TLE", "SQL query exceeded time limit.", self.timeout_ms
            return False, [], [], "RUNTIME_ERROR", msg, 0
        except sqlite3.Error as exc:
            return False, [], [], "RUNTIME_ERROR", str(exc), 0
        finally:
            conn.close()

    def evaluate(
        self,
        setup_sql: str,
        student_sql: str,
        expected_output_json: str,
        order_sensitive: bool = True,
    ) -> SQLEvalResult:
        ok, cols, rows, status, err, elapsed = self.run_query(setup_sql, student_sql)
        formatted = _format_table(cols, rows)
        if not ok:
            return SQLEvalResult(
                passed=False,
                status=status,
                columns=cols,
                rows=rows,
                formatted_output=formatted,
                error_message=err,
                exec_time_ms=elapsed,
            )

        expected = json.loads(expected_output_json)
        exp_cols = [str(c) for c in expected.get("columns", [])]
        exp_rows = [list(r) for r in expected.get("rows", [])]

        actual_cols_norm = [c.lower() for c in cols]
        exp_cols_norm = [c.lower() for c in exp_cols]

        if exp_cols_norm and actual_cols_norm != exp_cols_norm:
            return SQLEvalResult(
                passed=False,
                status="FAILED",
                columns=cols,
                rows=rows,
                formatted_output=formatted,
                error_message=f"Expected columns {exp_cols}, got {cols}.",
                exec_time_ms=elapsed,
            )

        if order_sensitive:
            passed = rows == exp_rows
        else:
            passed = sorted(repr(r) for r in rows) == sorted(repr(r) for r in exp_rows)

        return SQLEvalResult(
            passed=passed,
            status="PASSED" if passed else "FAILED",
            columns=cols,
            rows=rows,
            formatted_output=formatted,
            error_message="" if passed else "Query result rows did not match expected output.",
            exec_time_ms=elapsed,
        )
