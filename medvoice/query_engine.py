"""Production-style query engine with planning stage."""

import json
import os
import re
from typing import Optional

from .data_loader import execute_query, get_connection, get_schema_summary


# ------------------------------------------------
# OpenAI client
# ------------------------------------------------

def _get_openai_client():
    from openai import OpenAI

    key = os.getenv("OPENAI_API_KEY") or os.getenv("OpenAIAPIKEY")
    if not key:
        raise ValueError("OPENAI_API_KEY not set")

    return OpenAI(api_key=key.strip())


# ------------------------------------------------
# Query planning
# ------------------------------------------------

PLAN_PROMPT = """
You are planning how to answer a user question.

If the question is about the dataset, return a structured query plan.

If the question is casual conversation (greetings, thanks, help requests),
do not generate a query plan and instead return a friendly response.

Return JSON only.

For dataset questions:

{
 "intent": "DATA_QUERY",
 "tables": ["table1","table2"],
 "metrics": ["aggregation or column"],
 "filters": ["conditions"],
 "group_by": ["columns"],
 "order_by": ["columns"],
 "limit": number
}

For conversation:

{
 "intent": "CHAT",
 "message": "natural friendly reply"
}

Rules:
- Use only tables/columns from the schema
- Keep responses conversational and helpful
"""


def _create_plan(question: str, schema: str, client):

    r = client.chat.completions.create(
        model="gpt-4o-mini",
        temperature=0,
        messages=[
            {"role": "system", "content": PLAN_PROMPT + "\n\n" + schema},
            {"role": "user", "content": question},
        ],
    )

    raw = (r.choices[0].message.content or "").strip()

    # remove markdown blocks
    if "```" in raw:
        m = re.search(r"```(?:json)?\s*\n?(.*?)```", raw, re.DOTALL)
        if m:
            raw = m.group(1).strip()

    try:
        plan = json.loads(raw)

        # ensure intent exists
        if "intent" not in plan:
            return {"intent": "CHAT", "message": "I'm not sure I understood that."}

        return plan

    except Exception:
        return {
            "intent": "CHAT",
            "message": "Sorry, I didn't quite understand that. Could you try asking again?"
        }


# ------------------------------------------------
# SQL generation from plan
# ------------------------------------------------

SQL_PROMPT = """
Generate DuckDB SQL from the plan.

Rules:
- Only SELECT queries
- Never use SELECT *
- Always use table aliases
- Always qualify columns with alias
- Limit rows when returning lists

Return JSON:

{"sql":"SELECT ..."}
"""


def _generate_sql(plan, schema, client):

    prompt = f"""
Query plan:
{json.dumps(plan, indent=2)}

Schema:
{schema}
"""

    r = client.chat.completions.create(
        model="gpt-4o-mini",
        temperature=0,
        messages=[
            {"role": "system", "content": SQL_PROMPT},
            {"role": "user", "content": prompt},
        ],
    )

    raw = (r.choices[0].message.content or "").strip()

    if "```" in raw:
        m = re.search(r"```(?:json)?\s*\n?(.*?)```", raw, re.DOTALL)
        if m:
            raw = m.group(1)

    try:
        return json.loads(raw).get("sql")
    except Exception:
        return None


# ------------------------------------------------
# SQL validation
# ------------------------------------------------

def _validate_sql(sql: str) -> Optional[str]:

    if not sql:
        return "No SQL generated."

    sql = sql.strip()

    if not sql.upper().startswith("SELECT"):
        return "Only SELECT queries allowed."

    if re.search(r"SELECT\s+\*", sql, re.I):
        return "SELECT * not allowed."

    forbidden = ["INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE"]

    for f in forbidden:
        if f in sql.upper():
            return f"Forbidden SQL keyword {f}"

    return None


# ------------------------------------------------
# SQL repair
# ------------------------------------------------

def _repair_sql(sql, error, schema, client):

    prompt = f"""
Fix the SQL query.

SQL:
{sql}

Error:
{error}

Schema:
{schema}

Return JSON:
{{"sql":"SELECT ..."}}
"""

    r = client.chat.completions.create(
        model="gpt-4o-mini",
        temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = (r.choices[0].message.content or "").strip()

    try:
        return json.loads(raw).get("sql")
    except Exception:
        return None


# ------------------------------------------------
# Result formatting
# ------------------------------------------------

DISPLAY_ROWS = 30


def _format_result(columns, rows):

    if not rows:
        return "No rows returned."

    if len(columns) == 1 and len(rows) == 1:
        return str(rows[0][0])

    rows = rows[:DISPLAY_ROWS]

    widths = [
        max(len(str(c)), max(len(str(r[i])) for r in rows))
        for i, c in enumerate(columns)
    ]

    header = " | ".join(str(c).ljust(widths[i]) for i, c in enumerate(columns))
    sep = "-+-".join("-" * w for w in widths)

    lines = [header, sep]

    for r in rows:
        lines.append(" | ".join(str(v).ljust(widths[i]) for i, v in enumerate(r)))

    return "\n".join(lines)


# ------------------------------------------------
# Human answer
# ------------------------------------------------

EXPLAIN_PROMPT = """
User question:
{question}

Query result:
{result}

Explain the result clearly and naturally.
Do not mention SQL or databases.
"""


def _human_answer(question, result, client):

    r = client.chat.completions.create(
        model="gpt-4o-mini",
        temperature=0.4,
        messages=[
            {"role": "system", "content": "You are a helpful analytics assistant."},
            {"role": "user", "content": EXPLAIN_PROMPT.format(question=question, result=result)},
        ],
    )

    return (r.choices[0].message.content or "").strip()


# ------------------------------------------------
# Public API
# ------------------------------------------------

def answer_question(question: str, data_dir: str | None = None):

    question = question.strip()

    if not question:
        return "Please ask a question."

    client = _get_openai_client()

    conn = get_connection(data_dir)

    schema = get_schema_summary(conn)

    # 1. create plan
    plan = _create_plan(question, schema, client)

    if plan.get("intent") != "DATA_QUERY":
        return plan.get("message", "Happy to help!")

    # 2. generate SQL
    sql = _generate_sql(plan, schema, client)

    err = _validate_sql(sql)

    if err:
        return err

    try:
        cols, rows = execute_query(sql, conn)

    except Exception as e:

        repaired = _repair_sql(sql, str(e), schema, client)

        if not repaired:
            return f"Query failed: {e}"

        err = _validate_sql(repaired)

        if err:
            return err

        cols, rows = execute_query(repaired, conn)

    result = _format_result(cols, rows)

    return _human_answer(question, result, client)
