"""Evaluate SQL retrieval, with optional live LLM answer checks."""

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv
from openai import APIError

from policy_assistant.answer import (
    FALLBACK_ANSWER,
    LLMConfigurationError,
    answer_question,
)
from policy_assistant.db import DatabaseConfigurationError, connect_db
from policy_assistant.retrieval import retrieve_sections
from psycopg import Error as PsycopgError


ROOT = Path(__file__).parent
QUESTIONS_PATH = ROOT / "evaluation_questions.json"
RESULTS_PATH = ROOT / "evaluation_results" / "retrieval_evaluation.json"


def _write_report(report):
    RESULTS_PATH.parent.mkdir(exist_ok=True)
    RESULTS_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _answer_metrics(rows):
    answerable = [row for row in rows if not row["expected_fallback"]]
    unanswerable = [row for row in rows if row["expected_fallback"]]

    def accuracy(row):
        answer = row["answer"].lower()
        return all(fact.lower() in answer for fact in row["key_facts"])

    return {
        "answer_accuracy": {
            "passed": sum(accuracy(row) for row in answerable),
            "total": len(answerable),
            "method": "All listed key-fact phrases must occur in the answer.",
        },
        "citation_correctness": {
            "passed": sum(
                row["expected_section"] in row["cited_section_ids"]
                for row in answerable
            ),
            "total": len(answerable),
        },
        "fallback_behaviour": {
            "passed": sum(
                row["answer"] == FALLBACK_ANSWER for row in unanswerable
            ),
            "total": len(unanswerable),
        },
    }


def run_evaluation(with_api=False):
    load_dotenv()
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    report = {
        "question_count": len(questions),
        "retrieval": {"status": "not_run"},
        "live_answer_evaluation": {
            "status": "not_run",
            "reason": "Pass --with-api to run live answer checks.",
        },
        "automated_mocked_checks": {
            "status": "run separately with: python -m unittest discover -s tests -v"
        },
    }
    if len(questions) != 20:
        raise ValueError(f"Expected exactly 20 evaluation questions, got {len(questions)}.")

    try:
        with connect_db() as connection:
            rows = []
            for item in questions:
                sections = retrieve_sections(connection, item["question"])
                retrieved_ids = [section["section_id"] for section in sections]
                row = {
                    **item,
                    "retrieved_section_ids": retrieved_ids,
                    "expected_section_in_top_three": (
                        item["expected_section"] in retrieved_ids
                        if item["expected_section"]
                        else None
                    ),
                }
                if with_api:
                    try:
                        answer = answer_question(item["question"], sections)
                        row["answer"] = answer.answer
                        row["cited_section_ids"] = answer.section_ids
                    except (APIError, LLMConfigurationError) as error:
                        row["answer_error"] = str(error)
                        row["answer"] = ""
                        row["cited_section_ids"] = []
                rows.append(row)
    except (DatabaseConfigurationError, PsycopgError) as error:
        report["retrieval"] = {
            "status": "not_run",
            "error": str(error),
            "answerable_questions": sum(
                not item["expected_fallback"] for item in questions
            ),
            "evaluated_questions": 0,
            "expected_section_hits": None,
            "hit_rate": None,
        }
        _write_report(report)
        return report

    answerable = [row for row in rows if not row["expected_fallback"]]
    hits = sum(row["expected_section_in_top_three"] for row in answerable)
    report["retrieval"] = {
        "status": "completed",
        "expected_section_hits": hits,
        "answerable_questions": len(answerable),
        "hit_rate": hits / len(answerable) if answerable else 0,
        "per_question": [
            {
                "question": row["question"],
                "expected_section": row["expected_section"],
                "retrieved_section_ids": row["retrieved_section_ids"],
                "expected_section_in_top_three": row[
                    "expected_section_in_top_three"
                ],
            }
            for row in rows
        ],
    }

    if with_api:
        answered_rows = [row for row in rows if "answer" in row]
        report["live_answer_evaluation"] = {
            "status": "completed",
            "metrics": _answer_metrics(answered_rows),
            "api_errors": [
                {"question": row["question"], "error": row["answer_error"]}
                for row in rows
                if "answer_error" in row
            ],
            "per_question": [
                {
                    "question": row["question"],
                    "answer": row.get("answer"),
                    "cited_section_ids": row.get("cited_section_ids"),
                    "answer_error": row.get("answer_error"),
                }
                for row in rows
            ],
        }
    _write_report(report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--with-api",
        action="store_true",
        help="Also call the configured live LLM API for all 20 questions.",
    )
    args = parser.parse_args()
    report = run_evaluation(with_api=args.with_api)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nSaved evaluation report to {RESULTS_PATH}")


if __name__ == "__main__":
    main()
