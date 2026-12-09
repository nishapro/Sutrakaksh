"""In-memory MongoDB Query Language (MQL) evaluator for Class 11-12 NoSQL labs."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MongoEvalResult:
    passed: bool
    status: str  # PASSED | FAILED | COMPILE_ERROR | RUNTIME_ERROR
    formatted_output: str
    error_message: str = ""


def _parse_js_object(raw: str) -> Any:
    """Parse a JSON or relaxed JS object literal (e.g. unquoted keys / single quotes)."""
    text = raw.strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Convert single-quoted strings and unquoted keys into strict JSON
    normalized = re.sub(r"'([^']*)'", r'"\1"', text)
    normalized = re.sub(r'([{\[,]\s*)([A-Za-z_$][A-Za-z0-9_$]*)\s*:', r'\1"\2":', normalized)
    return json.loads(normalized)


def _split_top_level_args(args_str: str) -> list[str]:
    args: list[str] = []
    depth = 0
    in_quote: str | None = None
    buf: list[str] = []
    for ch in args_str:
        if in_quote:
            buf.append(ch)
            if ch == in_quote:
                in_quote = None
            continue
        if ch in {"'", '"'}:
            in_quote = ch
            buf.append(ch)
        elif ch in {"{", "["}:
            depth += 1
            buf.append(ch)
        elif ch in {"}", "]"}:
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            args.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        args.append(tail)
    return args


def _matches_filter(doc: dict[str, Any], filt: dict[str, Any]) -> bool:
    for key, cond in filt.items():
        if key == "$and":
            if not all(_matches_filter(doc, sub) for sub in cond):
                return False
            continue
        if key == "$or":
            if not any(_matches_filter(doc, sub) for sub in cond):
                return False
            continue

        val = doc.get(key)
        if isinstance(cond, dict):
            for op, target in cond.items():
                if op == "$eq" and val != target:
                    return False
                elif op == "$ne" and val == target:
                    return False
                elif op == "$gt" and (val is None or not val > target):
                    return False
                elif op == "$gte" and (val is None or not val >= target):
                    return False
                elif op == "$lt" and (val is None or not val < target):
                    return False
                elif op == "$lte" and (val is None or not val <= target):
                    return False
                elif op == "$in" and val not in target:
                    return False
                elif op == "$nin" and val in target:
                    return False
                elif op not in {"$eq", "$ne", "$gt", "$gte", "$lt", "$lte", "$in", "$nin"}:
                    raise ValueError(f"Unsupported MongoDB operator: {op}")
        else:
            if val != cond:
                return False
    return True


def _apply_projection(doc: dict[str, Any], proj: dict[str, int] | None) -> dict[str, Any]:
    if not proj:
        return dict(doc)
    include_fields = {k for k, v in proj.items() if v and k != "_id"}
    exclude_fields = {k for k, v in proj.items() if not v}
    if include_fields:
        out = {k: doc[k] for k in doc if k in include_fields}
        if proj.get("_id", 1) and "_id" in doc:
            out["_id"] = doc["_id"]
        return out
    return {k: v for k, v in doc.items() if k not in exclude_fields}


class MongoEvaluator:
    """Evaluates read-only `db.<collection>.find(...)` and `.countDocuments(...)` queries."""

    HEAD_RE = re.compile(r"^\s*db\.([A-Za-z_][A-Za-z0-9_]*)\.(find|countDocuments)\(")

    @staticmethod
    def _extract_balanced_call(text: str, open_paren_idx: int) -> tuple[str, str]:
        depth = 0
        in_quote: str | None = None
        for idx in range(open_paren_idx, len(text)):
            ch = text[idx]
            if in_quote:
                if ch == in_quote:
                    in_quote = None
                continue
            if ch in {"'", '"'}:
                in_quote = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return text[open_paren_idx + 1 : idx], text[idx + 1 :]
        raise ValueError("Unclosed parenthesis in MongoDB query.")

    def evaluate(
        self,
        setup_json: str,
        student_query: str,
        expected_output_json: str,
    ) -> MongoEvalResult:
        cleaned = student_query.strip().rstrip(";").strip()
        if not cleaned:
            return MongoEvalResult(False, "COMPILE_ERROR", "", "MongoDB query cannot be empty.")

        match = self.HEAD_RE.match(cleaned)
        if not match:
            return MongoEvalResult(
                False,
                "COMPILE_ERROR",
                "",
                "Expected format: db.<collection>.find({...}) or db.<collection>.countDocuments({...})",
            )

        collection_name, method = match.groups()
        try:
            inner_args, chain_tail = self._extract_balanced_call(cleaned, match.end() - 1)
        except ValueError as exc:
            return MongoEvalResult(False, "COMPILE_ERROR", "", str(exc))
        try:
            datasets = json.loads(setup_json) if setup_json.strip() else {}
            docs = datasets.get(collection_name, []) if isinstance(datasets, dict) else list(datasets)
            args = _split_top_level_args(inner_args)
            filt = _parse_js_object(args[0]) if len(args) >= 1 and args[0] else {}
            proj = _parse_js_object(args[1]) if len(args) >= 2 and args[1] else None

            matched = [d for d in docs if _matches_filter(d, filt)]

            if method == "countDocuments":
                actual_result: Any = {"count": len(matched)}
            else:
                sort_match = re.search(r"\.sort\(([^)]+)\)", chain_tail)
                if sort_match:
                    sort_spec = _parse_js_object(sort_match.group(1))
                    for field, direction in reversed(list(sort_spec.items())):
                        matched.sort(key=lambda d: d.get(field, 0), reverse=int(direction) < 0)

                limit_match = re.search(r"\.limit\((\d+)\)", chain_tail)
                if limit_match:
                    matched = matched[: int(limit_match.group(1))]

                actual_result = [_apply_projection(d, proj) for d in matched]
        except Exception as exc:
            return MongoEvalResult(False, "RUNTIME_ERROR", "", f"Query error: {exc}")

        formatted = json.dumps(actual_result, indent=2)
        expected = json.loads(expected_output_json)
        expected_val = expected["rows"] if isinstance(expected, dict) and "rows" in expected else expected

        passed = actual_result == expected_val
        return MongoEvalResult(
            passed=passed,
            status="PASSED" if passed else "FAILED",
            formatted_output=formatted,
            error_message="" if passed else "Query output did not match expected MongoDB result.",
        )
