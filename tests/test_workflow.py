import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from policy_assistant.answer import FALLBACK_ANSWER, answer_question
from policy_assistant.loader import load_policies, parse_policy


POLICIES = Path(__file__).parents[1] / "policies"


class AnswerWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.sections = [
            {
                "section_id": "attendance-reporting-an-absence",
                "policy_title": "Attendance Policy",
                "heading": "Reporting an Absence",
                "content": "Contact your manager as soon as possible.",
            }
        ]

    def mocked_client(self, payload):
        client = Mock()
        client.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(payload, ensure_ascii=False)
                    )
                )
            ]
        )
        return client

    def test_no_matches_falls_back_without_calling_api(self):
        client = Mock()
        result = answer_question("Gym membership reimbursement?", [], client=client)
        self.assertEqual(result.answer, FALLBACK_ANSWER)
        client.chat.completions.create.assert_not_called()

    def test_invalid_citation_falls_back(self):
        client = self.mocked_client(
            {"answer": "Tell your manager.", "section_ids": ["unknown-section"]}
        )
        result = answer_question("Who should I contact?", self.sections, client)
        self.assertEqual(result.answer, FALLBACK_ANSWER)
        self.assertEqual(result.section_ids, [])

    def test_valid_citation_is_returned(self):
        client = self.mocked_client(
            {
                "answer": "Contact your manager as soon as possible.",
                "section_ids": ["attendance-reporting-an-absence"],
            }
        )
        result = answer_question("Who should I contact?", self.sections, client)
        self.assertEqual(result.section_ids, ["attendance-reporting-an-absence"])


class LoaderTests(unittest.TestCase):
    def test_parsing_produces_stable_unique_section_ids(self):
        first = parse_policy(POLICIES / "attendance.md")
        second = parse_policy(POLICIES / "attendance.md")
        self.assertEqual(
            [section["section_id"] for section in first],
            [section["section_id"] for section in second],
        )
        self.assertEqual(len(first), len({section["section_id"] for section in first}))

    def test_repeated_load_uses_upsert_without_duplicate_ids(self):
        class FakeCursor:
            def __init__(self, connection):
                self.connection = connection

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def execute(self, query, parameters=None):
                self.connection.statements.append(query)

            def executemany(self, query, rows):
                self.connection.statements.append(query)
                for row in rows:
                    self.connection.rows[row[0]] = row

        class FakeConnection:
            def __init__(self):
                self.rows = {}
                self.statements = []

            def cursor(self):
                return FakeCursor(self)

        connection = FakeConnection()
        policy_dir = POLICIES
        first_count = load_policies(connection, policy_dir)
        initial_ids = set(connection.rows)
        second_count = load_policies(connection, policy_dir)
        self.assertEqual(first_count, second_count)
        self.assertEqual(len(connection.rows), first_count)
        self.assertEqual(set(connection.rows), initial_ids)
        self.assertTrue(
            any(
                "ON CONFLICT (section_id) DO UPDATE" in statement
                for statement in connection.statements
            )
        )


class EvaluationQuestionTests(unittest.TestCase):
    def test_exactly_twenty_questions_include_answerable_and_fallback_cases(self):
        path = Path(__file__).parents[1] / "evaluation_questions.json"
        questions = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(questions), 20)
        self.assertTrue(any(question["expected_fallback"] for question in questions))
        self.assertTrue(any(not question["expected_fallback"] for question in questions))


if __name__ == "__main__":
    unittest.main()
