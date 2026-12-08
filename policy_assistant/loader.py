"""Read Markdown policy sections and load them into PostgreSQL."""

import re
from pathlib import Path

from policy_assistant.db import create_schema


def _slug(value):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.lower())).strip("-")


def parse_policy(path):
    """Return policy metadata and sections split on Markdown level-two headings."""
    lines = path.read_text(encoding="utf-8").splitlines()
    title = next(
        (line[2:].strip() for line in lines if line.startswith("# ")),
        None,
    )
    if not title:
        raise ValueError(f"{path.name} must start with a level-one policy title.")

    policy_key = _slug(path.stem)
    sections = []
    current_heading = None
    current_lines = []

    def save_section():
        if current_heading is None:
            return
        content = "\n".join(current_lines).strip()
        if not content:
            raise ValueError(f"{path.name}: section '{current_heading}' is empty.")
        section_id = _slug(f"{policy_key}-{current_heading}")
        sections.append(
            {
                "section_id": section_id,
                "policy_title": title,
                "heading": current_heading,
                "content": content,
            }
        )

    for line in lines:
        if line.startswith("## "):
            save_section()
            current_heading = line[3:].strip()
            current_lines = []
        elif current_heading is not None:
            current_lines.append(line)
    save_section()

    if not sections:
        raise ValueError(f"{path.name} must contain at least one level-two section.")
    if len({section["section_id"] for section in sections}) != len(sections):
        raise ValueError(f"{path.name} contains duplicate section headings.")
    return sections


def load_policies(connection, policy_dir):
    """Upsert all Markdown sections; return the number of loaded sections."""
    paths = sorted(Path(policy_dir).glob("*.md"))
    if not paths:
        raise ValueError(f"No Markdown policies found in {policy_dir}.")

    sections = []
    for path in paths:
        sections.extend(parse_policy(path))

    create_schema(connection)
    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO policy_sections
                (section_id, policy_title, heading, content)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (section_id) DO UPDATE SET
                policy_title = EXCLUDED.policy_title,
                heading = EXCLUDED.heading,
                content = EXCLUDED.content
            """,
            [
                (
                    section["section_id"],
                    section["policy_title"],
                    section["heading"],
                    section["content"],
                )
                for section in sections
            ],
        )
    return len(sections)
