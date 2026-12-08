"""Create a cited answer from policy sections using the OpenAI API."""

import json
import os
from dataclasses import dataclass


FALLBACK_ANSWER = "I couldn’t find that information in the available policies."


class LLMConfigurationError(RuntimeError):
    """Raised when the LLM API configuration is missing."""


@dataclass
class AnswerResult:
    answer: str
    section_ids: list


def answer_question(question, sections, client=None):
    """Ask the model for an answer and accept only citations from retrieved sections."""
    if not sections:
        return AnswerResult(FALLBACK_ANSWER, [])

    if client is None:
        api_key = os.getenv("OPENAI_API_KEY")
        model = os.getenv("OPENAI_MODEL")
        if not api_key or not model:
            raise LLMConfigurationError(
                "Set OPENAI_API_KEY and OPENAI_MODEL in your environment or .env file."
            )
        from openai import OpenAI

        client = OpenAI(api_key=api_key)
    else:
        model = os.getenv("OPENAI_MODEL", "test-model")

    context = [
        {
            "section_id": section["section_id"],
            "policy_title": section["policy_title"],
            "heading": section["heading"],
            "text": section["content"],
        }
        for section in sections
    ]
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "Answer only from the supplied policy sections. If they do not "
                    "contain enough information, use the exact fallback answer and "
                    "an empty section_ids list. Return only a JSON object with "
                    '"answer" (a short string) and "section_ids" (a list of IDs '
                    "from the supplied sections)."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {"question": question, "sections": context},
                    ensure_ascii=False,
                ),
            },
        ],
        response_format={"type": "json_object"},
    )

    try:
        payload = json.loads(response.choices[0].message.content)
    except (AttributeError, IndexError, TypeError, json.JSONDecodeError):
        return AnswerResult(FALLBACK_ANSWER, [])

    answer = payload.get("answer") if isinstance(payload, dict) else None
    section_ids = payload.get("section_ids") if isinstance(payload, dict) else None
    retrieved_ids = {section["section_id"] for section in sections}
    if (
        not isinstance(answer, str)
        or not answer.strip()
        or answer.strip() == FALLBACK_ANSWER
        or not isinstance(section_ids, list)
        or not section_ids
        or any(not isinstance(section_id, str) for section_id in section_ids)
        or not set(section_ids).issubset(retrieved_ids)
    ):
        return AnswerResult(FALLBACK_ANSWER, [])
    return AnswerResult(answer.strip(), section_ids)
