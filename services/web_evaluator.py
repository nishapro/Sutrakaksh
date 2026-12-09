"""HTML5 & CSS3 structural and rule-based evaluator for school web design labs."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from html.parser import HTMLParser


@dataclass(frozen=True)
class WebEvalResult:
    passed: bool
    status: str  # PASSED | FAILED | COMPILE_ERROR
    actual_summary: str
    error_message: str = ""


class _DOMCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.elements: list[dict] = []
        self._stack: list[dict] = []
        self.style_blocks: list[str] = []
        self._in_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        node = {"tag": tag_l, "attrs": attr_map, "text_parts": []}
        self.elements.append(node)
        self._stack.append(node)
        if tag_l == "style":
            self._in_style = True

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "style":
            self._in_style = False
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i]["tag"] == tag_l:
                self._stack.pop(i)
                break

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.style_blocks.append(data)
        for node in self._stack:
            node["text_parts"].append(data)


def _parse_css_rules(css_text: str) -> dict[str, dict[str, str]]:
    """Parse CSS blocks into `{normalized_selector: {prop: value}}`."""
    cleaned = re.sub(r"/\*.*?\*/", "", css_text, flags=re.DOTALL)
    rules: dict[str, dict[str, str]] = {}
    for match in re.finditer(r"([^{}]+)\{([^{}]+)\}", cleaned):
        selectors_raw, body = match.group(1), match.group(2)
        props: dict[str, str] = {}
        for decl in body.split(";"):
            if ":" not in decl:
                continue
            prop, val = decl.split(":", 1)
            props[prop.strip().lower()] = re.sub(r"\s+", " ", val.strip().lower())
        for sel in selectors_raw.split(","):
            norm_sel = re.sub(r"\s+", " ", sel.strip().lower())
            if norm_sel:
                rules.setdefault(norm_sel, {}).update(props)
    return rules


class WebEvaluator:
    """Evaluates HTML5 and CSS3 student submissions against JSON DOM/CSS assertions."""

    def evaluate(
        self,
        student_code: str,
        expected_spec_json: str,
        language: str = "html",
        companion_code: str = "",
    ) -> WebEvalResult:
        if not student_code.strip():
            return WebEvalResult(
                passed=False,
                status="COMPILE_ERROR",
                actual_summary="",
                error_message="Submission cannot be empty.",
            )

        spec = json.loads(expected_spec_json)
        assertions = spec["assertions"] if isinstance(spec, dict) and "assertions" in spec else (
            spec if isinstance(spec, list) else [spec]
        )

        html_src = student_code if language == "html" else companion_code
        css_src = student_code if language == "css" else companion_code

        parser = _DOMCollector()
        try:
            parser.feed(html_src)
        except Exception as exc:
            return WebEvalResult(
                passed=False,
                status="COMPILE_ERROR",
                actual_summary="",
                error_message=f"Invalid HTML syntax: {exc}",
            )

        combined_css = "\n".join(parser.style_blocks + ([css_src] if css_src.strip() else []))
        css_rules = _parse_css_rules(combined_css)

        failures: list[str] = []
        for rule in assertions:
            if "selector" in rule:
                err = self._check_css_rule(css_rules, rule)
            else:
                err = self._check_dom_rule(parser.elements, rule)
            if err:
                failures.append(err)

        summary = f"Found {len(parser.elements)} HTML elements, {len(css_rules)} CSS selector rules."
        if failures:
            return WebEvalResult(
                passed=False,
                status="FAILED",
                actual_summary=summary,
                error_message="; ".join(failures),
            )
        return WebEvalResult(passed=True, status="PASSED", actual_summary=summary)

    @staticmethod
    def _check_dom_rule(elements: list[dict], rule: dict) -> str | None:
        tag = str(rule.get("tag", "")).lower()
        matching = [el for el in elements if el["tag"] == tag]
        min_count = int(rule.get("min_count", 1))
        if len(matching) < min_count:
            return f"Expected at least {min_count} <{tag}> element(s), found {len(matching)}."

        if "text_contains" in rule:
            needle = str(rule["text_contains"]).strip().lower()
            if not any(needle in " ".join(el["text_parts"]).strip().lower() for el in matching):
                return f"Expected <{tag}> containing text '{rule['text_contains']}'."

        if "attr" in rule:
            attr_name = str(rule["attr"]).lower()
            attr_needle = str(rule.get("attr_contains", "")).lower()
            if not any(attr_name in el["attrs"] and attr_needle in el["attrs"][attr_name].lower() for el in matching):
                return f"Expected <{tag}> with attribute '{attr_name}' matching '{attr_needle}'."

        return None

    @staticmethod
    def _check_css_rule(css_rules: dict[str, dict[str, str]], rule: dict) -> str | None:
        selector = re.sub(r"\s+", " ", str(rule["selector"]).strip().lower())
        prop = str(rule["property"]).strip().lower()
        expected_val = re.sub(r"\s+", " ", str(rule["value"]).strip().lower())

        props = css_rules.get(selector)
        if not props:
            return f"Missing CSS rule for selector '{rule['selector']}'."
        actual_val = props.get(prop)
        if actual_val is None:
            return f"Selector '{rule['selector']}' is missing property '{prop}'."
        if expected_val not in actual_val:
            return f"Expected '{selector} {{ {prop}: {expected_val} }}', got '{actual_val}'."
        return None
