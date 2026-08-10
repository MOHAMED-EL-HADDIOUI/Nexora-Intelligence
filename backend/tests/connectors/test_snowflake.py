import unittest
from unittest.mock import patch, MagicMock
from app.services.connectors import SnowflakeConnector, ConnectionConfig

class TestSnowflakeConnector(unittest.TestCase):
    def setUp(self):
        self.config = ConnectionConfig(
            username="test_user",
            password="test_password",
            connection_options={
                "account": "test_account",
                "warehouse": "test_warehouse",
                "database": "test_database",
                "schema": "test_schema",
                "role": "test_role"
            }
        )
        self.connector = SnowflakeConnector(self.config)

    def test_get_connection_url(self):
        url = self.connector.get_connection_url()
        self.assertIn("snowflake://test_user:test_password@test_account", url)
        self.assertIn("test_database", url)
        self.assertIn("warehouse=test_warehouse", url)
        self.assertIn("role=test_role", url)

    def test_get_engine(self):
        mock_engine = MagicMock()
        with patch('app.services.connectors.create_engine', return_value=mock_engine) as mock_create_engine, \
             patch('app.services.connectors.SNOWFLAKE_AVAILABLE', True):
            engine = self.connector.get_engine()
            mock_create_engine.assert_called_once()
            self.assertEqual(engine, mock_engine)

    def test_test_connection_success(self):
        mock_engine = MagicMock()
        mock_connection = MagicMock()
        mock_engine.connect.return_value.__enter__.return_value = mock_connection
        mock_connection.execute.return_value = None

        with patch('app.services.connectors.create_engine', return_value=mock_engine), \
             patch('app.services.connectors.SNOWFLAKE_AVAILABLE', True):
            result = self.connector.test_connection()
            self.assertTrue(result["success"])
            self.assertEqual(result["message"], "Connection successful")
            self.assertGreaterEqual(result["latency_ms"], 0)

    def test_test_connection_failure(self):
        with patch('app.services.connectors.create_engine', side_effect=Exception("Connection failed")), \
             patch('app.services.connectors.SNOWFLAKE_AVAILABLE', True):
            result = self.connector.test_connection()
            self.assertFalse(result["success"])
            self.assertIn("Connection failed", result["message"])
            self.assertEqual(result["latency_ms"], 0)

    def test_get_schemas(self):
        mock_engine = MagicMock()
        mock_inspector = MagicMock()
        mock_inspector.get_schema_names.return_value = ["PUBLIC", "INFORMATION_SCHEMA", "TEST_SCHEMA"]
        with patch('app.services.connectors.create_engine', return_value=mock_engine), \
             patch('app.services.connectors.inspect', return_value=mock_inspector), \
             patch('app.services.connectors.SNOWFLAKE_AVAILABLE', True):
            schemas = self.connector.get_schemas()
            self.assertEqual(schemas, ["PUBLIC", "TEST_SCHEMA"])

    def test_get_tables(self):
        mock_engine = MagicMock()
        mock_inspector = MagicMock()
        mock_inspector.get_table_names.return_value = ["test_table"]
        mock_inspector.get_view_names.return_value = ["test_view"]
        mock_inspector.get_pk_constraint.return_value = {'constrained_columns': ['id']}
        mock_inspector.get_foreign_keys.return_value = []
        mock_inspector.get_columns.return_value = [
            {'name': 'id', 'type': 'INTEGER', 'nullable': False, 'default': None},
            {'name': 'name', 'type': 'VARCHAR', 'nullable': True, 'default': None},
        ]
        with patch('app.services.connectors.create_engine', return_value=mock_engine), \
             patch('app.services.connectors.inspect', return_value=mock_inspector), \
             patch('app.services.connectors.SNOWFLAKE_AVAILABLE', True):
            tables = self.connector.get_tables()
            self.assertEqual(len(tables), 2)
            self.assertEqual(tables[0].name, "test_table")
            self.assertEqual(tables[0].table_type, "BASE TABLE")
            self.assertEqual(tables[1].name, "test_view")
            self.assertEqual(tables[1].table_type, "VIEW")
            self.assertEqual(len(tables[0].columns), 2)

    def test_get_columns(self):
        mock_engine = MagicMock()
        mock_inspector = MagicMock()
        mock_inspector.get_pk_constraint.return_value = {'constrained_columns': ['id']}
        mock_inspector.get_foreign_keys.return_value = []
        mock_inspector.get_columns.return_value = [
            {'name': 'id', 'type': 'INTEGER', 'nullable': False, 'default': None},
            {'name': 'name', 'type': 'VARCHAR', 'nullable': True, 'default': None},
        ]
        with patch('app.services.connectors.create_engine', return_value=mock_engine), \
             patch('app.services.connectors.inspect', return_value=mock_inspector), \
             patch('app.services.connectors.SNOWFLAKE_AVAILABLE', True):
            columns = self.connector.get_columns("test_table")
            self.assertEqual(len(columns), 2)
            self.assertEqual(columns[0].name, "id")
            self.assertEqual(columns[0].data_type, "INTEGER")
            self.assertTrue(columns[0].is_primary_key)
            self.assertFalse(columns[0].is_nullable)
            self.assertEqual(columns[1].name, "name")
            self.assertEqual(columns[1].data_type, "VARCHAR")
            self.assertFalse(columns[1].is_primary_key)
            self.assertTrue(columns[1].is_nullable)

    def test_execute_query(self):
        mock_engine = MagicMock()
        mock_connection = MagicMock()
        mock_result = MagicMock()
        mock_result.keys.return_value = ['id', 'name']
        mock_result.fetchall.return_value = [(1, 'test'), (2, 'test2')]
        mock_connection.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_connection

        with patch('app.services.connectors.create_engine', return_value=mock_engine), \
             patch('app.services.connectors.SNOWFLAKE_AVAILABLE', True):
            result = self.connector.execute_query("SELECT * FROM test_table")
            self.assertEqual(result["columns"], ["id", "name"])
            self.assertEqual(result["rows"], [[1, 'test'], [2, 'test2']])
            self.assertEqual(result["row_count"], 2)

    def test_preview_table(self):
        mock_engine = MagicMock()
        mock_connection = MagicMock()
        mock_result = MagicMock()
        mock_result.keys.return_value = ['id', 'name']
        mock_result.fetchall.return_value = [(1, 'test'), (2, 'test2')]
        mock_connection.execute.return_value = mock_result
        mock_engine.connect.return_value.__enter__.return_value = mock_connection

        with patch('app.services.connectors.create_engine', return_value=mock_engine), \
             patch('app.services.connectors.SNOWFLAKE_AVAILABLE', True):
            result = self.connector.preview_table("test_table")
            self.assertEqual(result["columns"], ["id", "name"])
            self.assertEqual(result["rows"], [[1, 'test'], [2, 'test2']])
            self.assertEqual(result["row_count"], 2)

if __name__ == '__main__':
    unittest.main()
