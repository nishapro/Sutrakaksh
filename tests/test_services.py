"""Standalone unit tests for SutraKaksh evaluation, SQL, MongoDB, Web, C/C++, and Brainstorm services."""
from __future__ import annotations

import json
import shutil
import unittest
from unittest.mock import MagicMock, patch

from services.ai_hint import generate_socratic_hint
from services.brainstorm_evaluator import evaluate_brainstorm_response
from services.judge0_client import Judge0Backend, LocalSubprocessBackend, TestCaseSpec, _b64_encode
from services.mongo_evaluator import MongoEvaluator
from services.normalizer import normalize_output
from services.sql_evaluator import SQLEvaluator
from services.web_evaluator import WebEvaluator


class NormalizerTests(unittest.TestCase):
    def test_strips_trailing_spaces_and_blank_lines(self):
        raw = "hello   \nworld\t \r\n\n  \n"
        self.assertEqual(normalize_output(raw), "hello\nworld")

    def test_handles_empty_or_none(self):
        self.assertEqual(normalize_output(None), "")
        self.assertEqual(normalize_output(""), "")


class LocalSubprocessBackendTests(unittest.TestCase):
    def setUp(self):
        self.backend = LocalSubprocessBackend()

    def test_accepts_matching_python_solution(self):
        code = "n = int(input())\nprint(sum(i for i in range(2, n + 1, 2)))"
        cases = [
            TestCaseSpec(case_id=1, stdin="6", expected_output="12\n"),
            TestCaseSpec(case_id=2, stdin="1", expected_output="0"),
        ]
        results = self.backend.evaluate_batch(code, cases, language="python")
        self.assertTrue(all(r.passed and r.status == "PASSED" for r in results))

    def test_detects_syntax_error(self):
        code = "for i in range(5)\n    print(i)"
        results = self.backend.evaluate_batch(code, [TestCaseSpec(case_id=1, stdin="", expected_output="0")])
        self.assertEqual(results[0].status, "COMPILE_ERROR")
        self.assertFalse(results[0].passed)

    def test_detects_wrong_answer_and_runtime_error(self):
        wrong = self.backend.evaluate_batch("print(99)", [TestCaseSpec(case_id=1, stdin="", expected_output="10")])
        self.assertEqual(wrong[0].status, "FAILED")
        err = self.backend.evaluate_batch("print(1/0)", [TestCaseSpec(case_id=1, stdin="", expected_output="0")])
        self.assertEqual(err[0].status, "RUNTIME_ERROR")

    def test_enforces_timeout(self):
        results = self.backend.evaluate_batch(
            "while True:\n    pass",
            [TestCaseSpec(case_id=1, stdin="", expected_output="", time_limit_ms=500)],
        )
        self.assertEqual(results[0].status, "TLE")
        self.assertFalse(results[0].passed)

    @unittest.skipUnless(shutil.which("gcc"), "gcc not available")
    def test_c_compilation_and_execution(self):
        code = '#include <stdio.h>\nint main(){int n; scanf("%d",&n); printf("%d", n*2); return 0;}'
        res = self.backend.evaluate_batch(code, [TestCaseSpec(case_id=1, stdin="7", expected_output="14")], language="c")
        self.assertTrue(res[0].passed)

    @unittest.skipUnless(shutil.which("g++"), "g++ not available")
    def test_cpp_compilation_and_execution(self):
        code = '#include <iostream>\nusing namespace std;\nint main(){int a,b; cin>>a>>b; cout<<a+b; return 0;}'
        res = self.backend.evaluate_batch(code, [TestCaseSpec(case_id=1, stdin="3 5", expected_output="8")], language="cpp")
        self.assertTrue(res[0].passed)


class Judge0BackendTests(unittest.TestCase):
    def test_batch_submit_and_poll_mapping(self):
        fake_create_resp = MagicMock()
        fake_create_resp.json.return_value = [{"token": "tok-1"}, {"token": "tok-2"}]
        fake_poll_resp = MagicMock()
        fake_poll_resp.json.return_value = {
            "submissions": [
                {"token": "tok-1", "status": {"id": 3, "description": "Accepted"}, "stdout": _b64_encode("12 \n"), "time": "0.02"},
                {"token": "tok-2", "status": {"id": 4, "description": "Wrong Answer"}, "stdout": _b64_encode("99"), "time": "0.01"},
            ]
        }
        fake_client = MagicMock()
        fake_client.__enter__.return_value = fake_client
        fake_client.post.return_value = fake_create_resp
        fake_client.get.return_value = fake_poll_resp

        with patch.dict("sys.modules", {"httpx": MagicMock(Client=MagicMock(return_value=fake_client))}):
            backend = Judge0Backend("http://judge0.local:2358")
            results = backend.evaluate_batch(
                "print(12)",
                [
                    TestCaseSpec(case_id=10, stdin="", expected_output="12"),
                    TestCaseSpec(case_id=11, stdin="", expected_output="30"),
                ],
            )
        self.assertTrue(results[0].passed)
        self.assertEqual(results[0].status, "PASSED")
        self.assertFalse(results[1].passed)
        self.assertEqual(results[1].status, "FAILED")


class SQLEvaluatorTests(unittest.TestCase):
    SETUP = (
        "CREATE TABLE students (roll INT, name TEXT, marks INT);"
        "INSERT INTO students VALUES (1, 'Aarav', 92), (2, 'Diya', 78), (3, 'Kabir', 95);"
    )

    def setUp(self):
        self.evaluator = SQLEvaluator(timeout_ms=400, max_vm_ops=100_000)

    def test_grades_correct_query(self):
        expected = json.dumps({"columns": ["name", "marks"], "rows": [["Kabir", 95], ["Aarav", 92]]})
        res = self.evaluator.evaluate(
            self.SETUP,
            "SELECT name, marks FROM students WHERE marks > 80 ORDER BY marks DESC;",
            expected,
        )
        self.assertTrue(res.passed)
        self.assertEqual(res.status, "PASSED")

    def test_rejects_multi_statement_and_writes(self):
        expected = json.dumps({"columns": ["name"], "rows": []})
        multi = self.evaluator.evaluate(self.SETUP, "SELECT name FROM students; DROP TABLE students;", expected)
        self.assertFalse(multi.passed)
        self.assertEqual(multi.status, "COMPILE_ERROR")

        write_q = self.evaluator.evaluate(self.SETUP, "DELETE FROM students", expected)
        self.assertFalse(write_q.passed)
        self.assertEqual(write_q.status, "COMPILE_ERROR")

    def test_aborts_infinite_recursive_cte(self):
        expected = json.dumps({"columns": ["n"], "rows": [[1]]})
        res = self.evaluator.evaluate(
            "",
            "WITH RECURSIVE inf(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM inf) SELECT n FROM inf;",
            expected,
        )
        self.assertFalse(res.passed)
        self.assertEqual(res.status, "TLE")


class WebEvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.ev = WebEvaluator()

    def test_html_dom_and_attr_assertions(self):
        html = '<h1>SutraKaksh Lab</h1><a href="https://ncert.nic.in">NCERT</a>'
        spec = json.dumps([
            {"tag": "h1", "text_contains": "SutraKaksh"},
            {"tag": "a", "attr": "href", "attr_contains": "ncert.nic.in"},
        ])
        res = self.ev.evaluate(html, spec, language="html")
        self.assertTrue(res.passed)

    def test_css_rule_assertion(self):
        css = "h1 { color: blue; } .card { padding: 16px; }"
        spec = json.dumps({"selector": ".card", "property": "padding", "value": "16px"})
        res = self.ev.evaluate(css, spec, language="css", companion_code="<h1 /><div class='card' />")
        self.assertTrue(res.passed)


class MongoEvaluatorTests(unittest.TestCase):
    SEED = json.dumps({
        "students": [
            {"_id": 1, "name": "Aarav", "marks": 92},
            {"_id": 2, "name": "Diya", "marks": 78},
            {"_id": 3, "name": "Kabir", "marks": 95},
        ]
    })

    def setUp(self):
        self.ev = MongoEvaluator()

    def test_find_sort_projection(self):
        query = 'db.students.find({"marks": {"$gt": 80}}, {"name": 1, "marks": 1, "_id": 0}).sort({"marks": -1})'
        expected = json.dumps([{"name": "Kabir", "marks": 95}, {"name": "Aarav", "marks": 92}])
        res = self.ev.evaluate(self.SEED, query, expected)
        self.assertTrue(res.passed)

    def test_count_documents(self):
        res = self.ev.evaluate(self.SEED, 'db.students.countDocuments({marks: {$gte: 90}})', json.dumps({"count": 2}))
        self.assertTrue(res.passed)


class BrainstormAndHintTests(unittest.TestCase):
    def test_brainstorm_keyword_scoring(self):
        res = evaluate_brainstorm_response(
            "Using a primary key keeps roll numbers unique and creates an index for fast lookups.",
            ["unique|duplicate", "index|fast", "null"],
        )
        self.assertEqual(res.score, 66.67)
        self.assertEqual(len(res.matched_keywords), 2)

    def test_deterministic_hints_when_offline(self):
        hint = generate_socratic_hint(
            problem_statement="Add two numbers",
            student_code="a = input()\nprint(a + 1)",
            error_message="TypeError: can only concatenate str (not 'int') to str",
        )
        self.assertIn("input()", hint)


if __name__ == "__main__":
    unittest.main()
