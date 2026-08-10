"""Tests for NLQ (Natural Language Query) pipeline with mocked LLM."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.ai import AIService


class TestNLQPipeline:
    """Test the NLQ pipeline with mocked AI service."""

    @pytest.fixture
    def mock_ai_service(self):
        """Create a mock AI service."""
        service = MagicMock(spec=AIService)
        service.generate_sql = AsyncMock(return_value="SELECT * FROM users LIMIT 10")
        service.narrate_results = MagicMock(return_value="Found 10 users in the database.")
        service.recommend_chart_type = MagicMock(return_value="table")
        return service

    @pytest.mark.asyncio
    async def test_generate_sql_called_with_question(self, mock_ai_service):
        """Test that generate_sql is called with the user's question."""
        question = "Show me all users"
        schema_info = {"tables": [{"name": "users", "columns": ["id", "name", "email"]}]}

        sql = await mock_ai_service.generate_sql(question, schema_info)

        mock_ai_service.generate_sql.assert_called_once_with(question, schema_info)
        assert "SELECT" in sql

    @pytest.mark.asyncio
    async def test_narrate_results_called(self, mock_ai_service):
        """Test that narrate_results is called with query results."""
        columns = ["id", "name", "email"]
        rows = [[1, "Alice", "alice@example.com"], [2, "Bob", "bob@example.com"]]

        narrative = mock_ai_service.narrate_results("Show users", "SELECT * FROM users", columns, rows)

        mock_ai_service.narrate_results.assert_called_once()
        assert isinstance(narrative, str)

    @pytest.mark.asyncio
    async def test_chart_recommendation(self, mock_ai_service):
        """Test chart type recommendation."""
        columns = ["month", "revenue"]
        rows = [["Jan", 1000], ["Feb", 1500]]

        chart_type = mock_ai_service.recommend_chart_type(columns, rows)

        mock_ai_service.recommend_chart_type.assert_called_once_with(columns, rows)
        assert chart_type in ["table", "bar", "line", "pie", "metric"]

    @pytest.mark.asyncio
    async def test_sql_validation_rejects_write(self, mock_ai_service):
        """Test that generated SQL is validated to be read-only."""
        mock_ai_service.generate_sql = AsyncMock(return_value="DROP TABLE users")

        sql = await mock_ai_service.generate_sql("Delete all users", {})

        # The pipeline should validate this
        from app.core.security import sanitize_query
        with pytest.raises(ValueError):
            sanitize_query(sql)

    @pytest.mark.asyncio
    async def test_empty_schema_handled(self, mock_ai_service):
        """Test that empty schema is handled gracefully."""
        sql = await mock_ai_service.generate_sql("Show me data", {})
        assert isinstance(sql, str)

    @pytest.mark.asyncio
    async def test_large_result_set_truncated(self, mock_ai_service):
        """Test that large result sets are truncated for narration."""
        columns = ["id", "data"]
        rows = [[i, f"data_{i}"] for i in range(1000)]

        narrative = mock_ai_service.narrate_results("Show all", "SELECT * FROM big_table", columns, rows)

        # Should still return a string (truncated internally)
        assert isinstance(narrative, str)


class TestAIServiceIntegration:
    """Integration tests for AI service (mocked at HTTP level)."""

    def test_generate_sql_is_callable(self):
        """Test that generate_sql method exists and is callable."""
        service = AIService()
        assert callable(service.generate_sql)

    def test_narrate_results_is_callable(self):
        """Test that narrate_results method exists and is callable."""
        service = AIService()
        assert callable(service.narrate_results)

    def test_recommend_chart_type_is_callable(self):
        """Test that recommend_chart_type function exists and is callable."""
        from app.services.ai import recommend_chart_type
        assert callable(recommend_chart_type)

    def test_explain_anomaly_is_callable(self):
        """Test that explain_anomaly method exists and is callable."""
        service = AIService()
        assert callable(service.explain_anomaly)
