"""Load CSV data into DuckDB and expose schema/query helpers."""

from pathlib import Path
from typing import Any

import duckdb

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

_CONN: duckdb.DuckDBPyConnection | None = None


# ---------------------------------------------------------
# Connection / CSV loading
# ---------------------------------------------------------

def get_connection(data_dir: Path | str | None = None) -> duckdb.DuckDBPyConnection:
    """Create or reuse DuckDB connection with CSV tables loaded."""
    global _CONN

    data_dir_resolved = Path(data_dir) if data_dir else DATA_DIR

    if data_dir is None and _CONN is not None:
        return _CONN

    if not data_dir_resolved.is_dir():
        raise FileNotFoundError(f"Data directory not found: {data_dir_resolved}")

    conn = duckdb.connect(":memory:")

    # Faster analytics settings
    conn.execute("PRAGMA threads=4")
    conn.execute("PRAGMA enable_progress_bar=false")

    for path in sorted(data_dir_resolved.glob("*.csv")):
        name = path.stem

        conn.execute(
            f"""
            CREATE OR REPLACE TABLE {name} AS
            SELECT *
            FROM read_csv_auto(
                ?,
                HEADER=TRUE,
                SAMPLE_SIZE=-1
            )
            """,
            [str(path)],
        )

    if data_dir is None:
        _CONN = conn

    return conn


# ---------------------------------------------------------
# Schema description for LLM
# ---------------------------------------------------------

RELATIONSHIPS = [
    "hcp_dim.territory_id = territory_dim.territory_id",
    "fact_rx.hcp_id = hcp_dim.hcp_id",
    "fact_rep_activity.hcp_id = hcp_dim.hcp_id",
    "fact_rep_activity.rep_id = rep_dim.rep_id",
    "fact_rep_activity.account_id = account_dim.account_id",
    "fact_payor_mix.account_id = account_dim.account_id",
    "fact_rx.date_id = date_dim.date_id",
    "fact_rep_activity.date_id = date_dim.date_id",
    "fact_in_metrics.entity_id = hcp_dim.hcp_id when entity_type = 'H'",
]


COLUMN_DESCRIPTIONS = {
    "trx_cnt": "total prescriptions written",
    "nrx_cnt": "new prescriptions written",
    "ln_patient_cnt": "number of patients receiving treatment",
    "est_market_share": "estimated market share percentage",
}


def get_schema_summary(conn: duckdb.DuckDBPyConnection | None = None) -> str:
    """Generate compact schema summary for the LLM."""

    conn = conn or get_connection()

    rows = conn.execute(
        """
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema='main'
        ORDER BY table_name, ordinal_position
        """
    ).fetchall()

    lines = ["## Tables"]

    current = None

    for table, col, dtype in rows:

        if table != current:
            lines.append(f"\n### {table}")
            current = table

        desc = COLUMN_DESCRIPTIONS.get(col, "")
        if desc:
            lines.append(f"- {col} ({dtype}) — {desc}")
        else:
            lines.append(f"- {col} ({dtype})")

    lines.append("\n## Relationships")

    for r in RELATIONSHIPS:
        lines.append(f"- {r}")

    lines.append("\n## Notes")
    lines.append("- date_id: integer YYYYMMDD (example 20240801)")
    lines.append("- quarter_id: string like '2024Q3'")
    lines.append("- entity_type 'H' means entity_id refers to hcp_id")

    return "\n".join(lines)


# ---------------------------------------------------------
# Query execution
# ---------------------------------------------------------

MAX_ROWS = 500


def execute_query(
    sql: str, conn: duckdb.DuckDBPyConnection | None = None
) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Execute read-only SQL safely."""

    conn = conn or get_connection()

    sql = sql.strip()
    upper = sql.upper()

    if not upper.startswith("SELECT"):
        raise ValueError("Only SELECT queries are allowed")

    forbidden = [
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "CREATE",
        "ALTER",
        "TRUNCATE",
    ]

    for word in forbidden:
        if word in upper:
            raise ValueError(f"Query must not contain {word}")

    result = conn.execute(sql)

    columns = [d[0] for d in result.description]

    rows = result.fetchmany(MAX_ROWS)

    return columns, rows
