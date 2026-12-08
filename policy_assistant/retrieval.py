"""PostgreSQL full-text retrieval for employee policy questions."""


RETRIEVAL_SQL = """
    SELECT section_id, policy_title, heading, content,
           ts_rank_cd(
               search_vector,
               plainto_tsquery('english', %s)
           ) AS relevance
    FROM policy_sections
    WHERE search_vector @@ plainto_tsquery('english', %s)
    ORDER BY relevance DESC, section_id
    LIMIT %s
"""


def retrieve_sections(connection, question, limit=3):
    """Return up to three sections ranked by PostgreSQL full-text relevance."""
    if not 1 <= limit <= 3:
        raise ValueError("limit must be between 1 and 3.")
    with connection.cursor() as cursor:
        cursor.execute(RETRIEVAL_SQL, (question, question, limit))
        rows = cursor.fetchall()
    return [
        {
            "section_id": row[0],
            "policy_title": row[1],
            "heading": row[2],
            "content": row[3],
            "relevance": row[4],
        }
        for row in rows
    ]
