"""AI service layer — Claude-powered NL-to-SQL, narration, and anomaly explanation.

All AI calls are schema-aware: relevant table/column metadata is injected into
the prompt context. Every generated answer "shows its work" by returning the
SQL, the raw result set, and the narrative summary.

The NL→SQL path supports an agentic tool-use loop: Claude can iteratively
request schema metadata and run read-only test queries against the live
connection before committing to a final SQL statement.
"""

import json
import logging
import re
from typing import Any, Callable, Dict, List, Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

try:
    import anthropic

    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

DEFAULT_MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 2048
# Safety bound for the agentic tool-use loop.
MAX_AGENT_ITERATIONS = 8


class AIServiceError(Exception):
    """Raised when the AI layer cannot fulfil a request."""


def _get_client():
    """Return an Anthropic client or raise a clear error."""
    if not ANTHROPIC_AVAILABLE:
        raise AIServiceError("anthropic package is not installed")
    if not settings.ANTHROPIC_API_KEY:
        raise AIServiceError("ANTHROPIC_API_KEY is not configured")
    return anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)


def _extract_json(text: str) -> Dict[str, Any]:
    """Extract the first JSON object from a model response."""
    # Try fenced code block first
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    else:
        # Fall back to the first {...} block
        brace = re.search(r"\{.*\}", text, re.DOTALL)
        if brace:
            text = brace.group(0)
    return json.loads(text)


def _format_schema(schema: Dict[str, Any]) -> str:
    """Render cached schema metadata as compact prompt context."""
    lines: List[str] = []
    for table in schema.get("tables", []):
        name = table.get("name")
        schema_name = table.get("schema_name")
        qualified = f"{schema_name}.{name}" if schema_name else name
        cols = ", ".join(
            f"{c['name']} ({c.get('data_type', '?')})" for c in table.get("columns", [])
        )
        row_count = table.get("row_count")
        suffix = f" -- ~{row_count} rows" if row_count else ""
        lines.append(f"Table: {qualified}{suffix}\n  Columns: {cols}")
    return "\n".join(lines) if lines else "No schema metadata available."


def recommend_chart_type(columns: List[str], rows: List[List[Any]]) -> str:
    """Deterministic chart-type recommendation based on result shape.

    Returns one of: metric, table, bar, line, pie, scatter.
    """
    if not rows or not columns:
        return "table"

    n_cols = len(columns)
    n_rows = len(rows)

    # Single value → big metric
    if n_cols == 1 and n_rows == 1:
        return "metric"

    def _is_numeric(v: Any) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool)

    def _is_temporal(v: Any) -> bool:
        if isinstance(v, str):
            return bool(re.match(r"^\d{4}-\d{2}-\d{2}", v))
        import datetime

        return isinstance(v, (datetime.date, datetime.datetime))

    first_row = rows[0]
    col_types = []
    for i in range(n_cols):
        sample = [r[i] for r in rows[:20] if i < len(r) and r[i] is not None]
        if not sample:
            col_types.append("unknown")
        elif all(_is_numeric(v) for v in sample):
            col_types.append("numeric")
        elif all(_is_temporal(v) for v in sample):
            col_types.append("temporal")
        else:
            col_types.append("categorical")

    # Two-column patterns
    if n_cols == 2:
        x, y = col_types
        if x == "temporal" and y == "numeric":
            return "line"
        if x == "categorical" and y == "numeric":
            return "pie" if n_rows <= 8 else "bar"
        if x == "numeric" and y == "numeric":
            return "scatter"

    # 3+ columns with a temporal + numeric → line; else table
    if "temporal" in col_types and "numeric" in col_types:
        return "line"
    if n_cols <= 4 and col_types.count("numeric") >= 1 and "categorical" in col_types:
        return "bar"
    return "table"


class AIService:
    """Claude-backed AI operations for the BI platform."""

    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = _get_client()
        return self._client

    def _complete(self, system: str, user: str, max_tokens: int = MAX_TOKENS) -> str:
        resp = self.client.messages.create(
            model=DEFAULT_MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(block.text for block in resp.content if hasattr(block, "text"))

    # ------------------------------------------------------------------
    # NL → SQL
    # ------------------------------------------------------------------
    def generate_sql(
        self,
        question: str,
        schema: Dict[str, Any],
        dialect: str = "postgresql",
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Generate SQL from a natural-language question.

        Returns dict with keys: sql, explanation, chart_type (suggested),
        tables_used. Raises AIServiceError on failure.
        """
        schema_text = _format_schema(schema)
        history_text = ""
        if history:
            history_text = "\n".join(
                f"Q: {h.get('question')}\nSQL: {h.get('sql')}" for h in history[-5:]
            )

        system = (
            f"You are a senior data analyst generating {dialect} SQL for a "
            "business intelligence platform. Rules:\n"
            "- Output ONLY a JSON object, no prose outside it.\n"
            "- The JSON must have keys: sql (string), explanation (string), "
            "chart_type (one of bar|line|pie|scatter|table|metric), "
            "tables_used (array of strings).\n"
            "- Generate a single read-only SELECT statement. Never generate "
            "INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE, GRANT, "
            "REVOKE, EXEC, or any DDL/DML.\n"
            "- Always add a LIMIT clause (max 1000) unless the query already "
            "has one or is an aggregate returning few rows.\n"
            "- Use only tables and columns present in the provided schema.\n"
            "- If the question cannot be answered from the schema, set sql to "
            "an empty string and explain why in explanation."
        )
        user = f"Schema:\n{schema_text}\n\n"
        if history_text:
            user += f"Recent conversation:\n{history_text}\n\n"
        user += f"Question: {question}\n\nRespond with the JSON object only."

        raw = self._complete(system, user)
        try:
            parsed = _extract_json(raw)
        except (json.JSONDecodeError, ValueError) as e:
            raise AIServiceError(f"Failed to parse AI response as JSON: {e}")

        sql = (parsed.get("sql") or "").strip()
        return {
            "sql": sql,
            "explanation": parsed.get("explanation", ""),
            "chart_type": parsed.get("chart_type", "table"),
            "tables_used": parsed.get("tables_used", []),
        }

    # ------------------------------------------------------------------
    # Agentic NL → SQL (tool-use loop)
    # ------------------------------------------------------------------
    def generate_sql_agentic(
        self,
        question: str,
        schema: Dict[str, Any],
        dialect: str = "postgresql",
        history: Optional[List[Dict[str, str]]] = None,
        run_query: Optional[Callable[[str], Dict[str, Any]]] = None,
        max_iterations: int = MAX_AGENT_ITERATIONS,
    ) -> Dict[str, Any]:
        """Generate SQL via an agentic tool-use loop.

        Claude can iteratively call tools before answering:
          - ``get_schema_info``: re-read the available schema metadata.
          - ``run_test_query``: execute a read-only query against the live
            connection (via the injected ``run_query`` callable) and inspect
            a small sample of results to validate column names / values.

        The loop terminates when Claude produces a final answer (no tool
        calls) or when ``max_iterations`` is reached. The final answer must be
        the same JSON contract as :meth:`generate_sql`.

        ``run_query`` must be a synchronous callable accepting a SQL string and
        returning ``{"columns": [...], "rows": [[...]], "error": str|None}``.
        If ``run_query`` is None, the ``run_test_query`` tool is disabled and
        Claude is told to answer from schema alone.
        """
        schema_text = _format_schema(schema)
        history_text = ""
        if history:
            history_text = "\n".join(
                f"Q: {h.get('question')}\nSQL: {h.get('sql')}" for h in history[-5:]
            )

        tools: List[Dict[str, Any]] = [
            {
                "name": "get_schema_info",
                "description": (
                    "Return the full schema metadata (tables, columns, data "
                    "types, approximate row counts) available for this "
                    "connection. Call this if you need to re-check exact table "
                    "or column names."
                ),
                "input_schema": {"type": "object", "properties": {}},
            }
        ]
        if run_query is not None:
            tools.append(
                {
                    "name": "run_test_query",
                    "description": (
                        "Execute a read-only SELECT query against the live "
                        "connection and return a small sample of results "
                        "(columns + up to 20 rows). Use this to validate that "
                        "column names exist and to inspect representative "
                        "values before writing the final query. Only SELECT "
                        "statements are allowed."
                    ),
                    "input_schema": {
                        "type": "object",
                        "properties": {
                            "sql": {
                                "type": "string",
                                "description": "A single read-only SELECT statement.",
                            }
                        },
                        "required": ["sql"],
                    },
                }
            )

        system = (
            f"You are a senior data analyst generating {dialect} SQL for a "
            "business intelligence platform. You work iteratively: use the "
            "available tools to inspect the schema and (optionally) run small "
            "read-only test queries to validate your assumptions before "
            "committing to a final answer.\n"
            "When you are confident, respond with ONLY a JSON object (no "
            "prose, no tool calls) with keys: sql (string), explanation "
            "(string), chart_type (one of bar|line|pie|scatter|table|metric), "
            "tables_used (array of strings).\n"
            "Rules for the final SQL:\n"
            "- A single read-only SELECT statement. Never generate INSERT, "
            "UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE, GRANT, REVOKE, "
            "EXEC, or any DDL/DML.\n"
            "- Always add a LIMIT clause (max 1000) unless the query already "
            "has one or is an aggregate returning few rows.\n"
            "- Use only tables and columns present in the schema.\n"
            "- If the question cannot be answered from the schema, set sql to "
            "an empty string and explain why in explanation."
        )

        user = f"Schema:\n{schema_text}\n\n"
        if history_text:
            user += f"Recent conversation:\n{history_text}\n\n"
        user += (
            f"Question: {question}\n\n"
            "Use tools as needed, then respond with the final JSON object only."
        )

        messages: List[Dict[str, Any]] = [{"role": "user", "content": user}]

        for _ in range(max_iterations):
            resp = self.client.messages.create(
                model=DEFAULT_MODEL,
                max_tokens=MAX_TOKENS,
                system=system,
                tools=tools,
                messages=messages,
            )

            # Collect any tool-use blocks; if none, this is the final answer.
            tool_uses = [
                b for b in resp.content if getattr(b, "type", None) == "tool_use"
            ]

            # Always append the assistant turn to the conversation.
            messages.append({"role": "assistant", "content": resp.content})

            if not tool_uses:
                text = "".join(
                    b.text for b in resp.content if getattr(b, "type", None) == "text"
                )
                try:
                    parsed = _extract_json(text)
                except (json.JSONDecodeError, ValueError) as e:
                    raise AIServiceError(
                        f"Failed to parse agentic AI response as JSON: {e}"
                    )
                return {
                    "sql": (parsed.get("sql") or "").strip(),
                    "explanation": parsed.get("explanation", ""),
                    "chart_type": parsed.get("chart_type", "table"),
                    "tables_used": parsed.get("tables_used", []),
                }

            # Execute each requested tool and feed results back.
            tool_results: List[Dict[str, Any]] = []
            for tu in tool_uses:
                if tu.name == "get_schema_info":
                    payload: Dict[str, Any] = {"schema": schema_text}
                elif tu.name == "run_test_query" and run_query is not None:
                    test_sql = (tu.input or {}).get("sql", "")
                    try:
                        outcome = run_query(test_sql)
                    except Exception as e:  # surface the error to the model
                        outcome = {"columns": [], "rows": [], "error": str(e)}
                    payload = {
                        "columns": outcome.get("columns", []),
                        "rows": outcome.get("rows", [])[:20],
                        "error": outcome.get("error"),
                    }
                else:
                    payload = {"error": f"Tool '{tu.name}' is not available."}
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": tu.id,
                        "content": json.dumps(payload, default=str),
                    }
                )

            messages.append({"role": "user", "content": tool_results})

            # If the model wants to stop after tool use, the next loop
            # iteration will produce a text-only final answer.

        raise AIServiceError(
            f"Agentic SQL generation did not converge within {max_iterations} iterations"
        )

    # ------------------------------------------------------------------
    # Narration
    # ------------------------------------------------------------------
    def narrate_results(
        self,
        question: str,
        sql: str,
        columns: List[str],
        rows: List[List[Any]],
        max_rows_in_prompt: int = 50,
    ) -> str:
        """Generate a short narrative explaining query results."""
        preview = rows[:max_rows_in_prompt]
        data_text = json.dumps({"columns": columns, "rows": preview}, default=str)
        system = (
            "You are a business analyst writing concise narrative summaries of "
            "query results for non-technical stakeholders. Write 2-4 sentences: "
            "state the key finding, note any trend or outlier, and avoid jargon. "
            "Do not invent numbers that are not in the data."
        )
        user = (
            f"Question: {question}\nSQL: {sql}\n"
            f"Result ({len(rows)} rows, showing first {len(preview)}):\n{data_text}\n\n"
            "Write the narrative summary."
        )
        return self._complete(system, user, max_tokens=512)

    def explain_chart(
        self,
        title: str,
        chart_type: str,
        columns: List[str],
        rows: List[List[Any]],
    ) -> str:
        """Generate an 'explain this chart' narrative for a widget."""
        return self.narrate_results(
            question=f"Explain the chart titled '{title}' (type: {chart_type})",
            sql="",
            columns=columns,
            rows=rows,
        )

    # ------------------------------------------------------------------
    # Anomaly explanation
    # ------------------------------------------------------------------
    def explain_anomaly(
        self,
        metric_name: str,
        anomalies: List[Dict[str, Any]],
        context: Optional[str] = None,
    ) -> str:
        """Generate an AI explanation for detected anomalies."""
        system = (
            "You are a data analyst explaining anomalies in business metrics. "
            "For each anomaly, give a plausible business explanation and a "
            "suggested follow-up question to investigate. Be concise."
        )
        user = (
            f"Metric: {metric_name}\n"
            f"Detected anomalies:\n{json.dumps(anomalies, default=str, indent=2)}\n"
        )
        if context:
            user += f"\nAdditional context: {context}\n"
        user += "\nExplain what likely happened and what to check next."
        return self._complete(system, user, max_tokens=768)
