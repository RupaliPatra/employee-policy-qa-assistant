"""Interactive terminal interface."""

from openai import APIError
from psycopg import Error as PsycopgError

from policy_assistant.answer import (
    FALLBACK_ANSWER,
    LLMConfigurationError,
    answer_question,
)
from policy_assistant.db import DatabaseConfigurationError, connect_db
from policy_assistant.retrieval import retrieve_sections


def main():
    try:
        with connect_db() as connection:
            print("Employee Policy Q&A Assistant (type 'exit' to quit)")
            while True:
                try:
                    question = input("\nYour question: ").strip()
                except EOFError:
                    print()
                    break
                if question.lower() == "exit":
                    break
                if not question:
                    continue
                try:
                    sections = retrieve_sections(connection, question)
                except PsycopgError as error:
                    print(f"Database error: {error}")
                    break

                try:
                    result = answer_question(question, sections)
                except (APIError, LLMConfigurationError) as error:
                    print(f"Answer service error: {error}")
                    continue

                print(f"\n{result.answer}")
                if result.answer != FALLBACK_ANSWER:
                    sections_by_id = {
                        section["section_id"]: section for section in sections
                    }
                    for section_id in result.section_ids:
                        section = sections_by_id[section_id]
                        print(
                            "Source: "
                            f"{section['policy_title']} → {section['heading']}"
                        )
    except DatabaseConfigurationError as error:
        print(f"Database error: {error}")
    except PsycopgError as error:
        print(f"Database error: {error}")


if __name__ == "__main__":
    main()
