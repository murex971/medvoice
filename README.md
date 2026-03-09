# AI-Powered Medical Analytics Assistant

An AI-driven natural language interface for querying structured healthcare analytics datasets.
This tool enables users to ask **conversational questions** about medical analytics data and receive **accurate, data-grounded answers** powered by an LLM + SQL execution pipeline.

The system converts natural language questions into **safe, deterministic DuckDB queries**, executes them on structured datasets, and returns results explained in **human-readable language**.

# Screenshots

![](images/img1.png)

---

![](images/img2.png)

---


# Overview

Healthcare analytics datasets often require domain expertise and SQL knowledge to explore effectively.
This project provides a **natural language analytics interface** that allows users to query complex relational datasets without writing SQL.

The assistant understands questions about:

* prescription trends
* healthcare providers (HCPs)
* territories
* sales representative activity
* payor mix
* market share metrics

Example queries:

* *Which HCP has the highest number of prescriptions?*
* *Which territory has the most prescriptions?*
* *Show prescription trends for Dr Blake Garcia.*
* *Which sales rep completed the most activities?*

---

# Architecture

The system follows a **multi-stage AI analytics pipeline** designed for reliability and deterministic execution.

```
User Question
      ↓
Query Planning (LLM)
      ↓
Table Selection
      ↓
SQL Generation
      ↓
SQL Validation
      ↓
DuckDB Execution
      ↓
Result Formatting
      ↓
Natural Language Explanation
```

This layered architecture separates **reasoning from execution**, ensuring the assistant never fabricates analytical results.

---

# System Components

## 1. Query Planner

The planner analyzes the user question and determines:

* whether the query relates to the dataset
* relevant tables
* filters
* aggregation metrics
* grouping and sorting logic

Output format:

```
{
  "intent": "DATA_QUERY",
  "tables": ["fact_rx", "hcp_dim"],
  "metrics": ["SUM(trx_cnt)"],
  "group_by": ["hcp_dim.full_name"],
  "order_by": ["SUM(trx_cnt) DESC"],
  "limit": 5
}
```

This step reduces reasoning complexity for the SQL generator.

---

## 2. SQL Generation

Based on the structured query plan, the system generates **DuckDB SQL** while enforcing strict guardrails:

* only `SELECT` queries allowed
* no `SELECT *`
* table aliases enforced
* explicit column qualification
* row limits applied to large result sets

Example generated query:

```
SELECT
    h.full_name,
    SUM(f.trx_cnt) AS total_prescriptions
FROM fact_rx f
JOIN hcp_dim h
    ON f.hcp_id = h.hcp_id
GROUP BY h.full_name
ORDER BY total_prescriptions DESC
LIMIT 5
```

---

## 3. Query Execution Engine

All queries run against an **in-memory DuckDB warehouse** loaded directly from CSV files.

Advantages of DuckDB:

* high-performance analytical SQL engine
* vectorized execution
* zero ETL overhead
* ideal for interactive analytics workloads

---

## 4. SQL Safety Layer

The execution engine enforces several safety checks:

* only `SELECT` queries permitted
* destructive SQL operations blocked
* ambiguous column detection
* automatic query repair on execution failure

---

## 5. Result Interpretation

After query execution, the system converts structured results into **human-readable insights**.

Example output:

> Dr Blake Garcia shows an increasing prescription trend from August to October 2024, peaking at 30 prescriptions in October before declining slightly in November.

This step ensures the assistant behaves like a **data analyst rather than a SQL terminal**.

---

# Dataset Schema

The system operates on a structured medical analytics dataset containing:

### Dimension Tables

| Table         | Description                    |
| ------------- | ------------------------------ |
| territory_dim | geographic territory hierarchy |
| rep_dim       | sales representatives          |
| hcp_dim       | healthcare providers           |
| account_dim   | healthcare institutions        |
| date_dim      | calendar date attributes       |

### Fact Tables

| Table             | Description            |
| ----------------- | ---------------------- |
| fact_rx           | prescription counts    |
| fact_rep_activity | sales rep interactions |
| fact_payor_mix    | insurance distribution |
| fact_in_metrics   | market metrics         |

---

# Key Features

## Natural Language Analytics

Users interact with the dataset using conversational language instead of SQL.

## Deterministic Query Execution

All analytical answers are generated from **executed SQL queries**, eliminating hallucinated data.

## Multi-Table Reasoning

The assistant can automatically join tables such as:

```
fact_rx → hcp_dim → territory_dim
fact_rep_activity → rep_dim
fact_payor_mix → account_dim
```

## Safe Query Generation

Strict validation prevents:

* destructive SQL
* ambiguous column usage
* unbounded queries

## Conversational Interaction

The assistant also handles casual interactions:

```
User: thanks
Assistant: You're welcome! Let me know if you'd like help exploring the dataset.
```

---

# Example Workflow

User input:

```
Which territory has the highest number of prescriptions?
```

System pipeline:

```
Question
↓
Query plan
↓
SQL generation
↓
DuckDB execution
↓
Human explanation
```

Final response:

> Territory 1 currently has the highest prescription volume in the dataset.

---


# Design Considerations

Several design principles guided the implementation:

### Separation of Reasoning and Execution

LLM reasoning is isolated from database execution to prevent hallucinated analytics results.

### Deterministic Data Access

All insights originate from executed SQL queries.

### Scalable Query Planning

The system reduces schema complexity by identifying relevant tables before generating SQL.

### Robust Error Recovery

Failed queries are automatically repaired using LLM-guided SQL correction.

---

# Future Improvements

Potential enhancements include:

* semantic metric layer
* query caching
* visualization support
* multi-turn conversational context
* automated schema discovery
* real-time data ingestion

---

# Conclusion

This project demonstrates how large language models can be integrated with analytical databases to create **intelligent natural language data assistants**.

By combining:

* structured query planning
* deterministic SQL execution
* natural language reasoning

the system provides a **powerful yet reliable interface for exploring complex healthcare analytics datasets**.
