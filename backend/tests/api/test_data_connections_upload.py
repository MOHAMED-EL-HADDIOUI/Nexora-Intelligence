import pytest
import os
import tempfile
from unittest.mock import patch

from sqlalchemy.ext.asyncio import AsyncSession


@patch("app.services.storage.LocalStorageService.save_file")
@patch("app.services.data_connections.DataConnectionService.discover_schema")
def test_upload_csv_file(mock_discover_schema, mock_save_file, client, test_user, test_workspace_member, auth_headers):
    mock_save_file.return_value = {
        "path": "/fake/path/test.csv",
        "size": 1024,
        "checksum": "abc123",
        "original_filename": "test.csv",
    }

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp_file:
        tmp_file.write(b"name,age\nJohn,30\nJane,25")
        tmp_file_path = tmp_file.name

    try:
        with open(tmp_file_path, "rb") as f:
            response = client.post(
                "/api/v1/data-connections/upload",
                files={"file": ("test.csv", f, "text/csv")},
                data={"name": "Test CSV", "file_type": "csv"},
                headers=auth_headers,
            )

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test CSV"
        assert data["type"] == "csv"
        assert data["owner_id"] == str(test_user.id)
        assert data["workspace_id"] == str(test_workspace_member.workspace_id)
        assert data["config"]["original_filename"] == "test.csv"
        assert data["config"]["size"] == 1024

        mock_discover_schema.assert_called_once()
    finally:
        if os.path.exists(tmp_file_path):
            os.unlink(tmp_file_path)


@patch("app.services.storage.LocalStorageService.save_file")
@patch("app.services.data_connections.DataConnectionService.discover_schema")
def test_upload_excel_file(mock_discover_schema, mock_save_file, client, test_user, test_workspace_member, auth_headers):
    mock_save_file.return_value = {
        "path": "/fake/path/test.xlsx",
        "size": 2048,
        "checksum": "def456",
        "original_filename": "test.xlsx",
    }

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp_file:
        tmp_file.write(b"Excel file content")
        tmp_file_path = tmp_file.name

    try:
        with open(tmp_file_path, "rb") as f:
            response = client.post(
                "/api/v1/data-connections/upload",
                files={"file": ("test.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                data={"name": "Test Excel", "file_type": "excel"},
                headers=auth_headers,
            )

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Excel"
        assert data["type"] == "excel"
        assert data["owner_id"] == str(test_user.id)
        assert data["workspace_id"] == str(test_workspace_member.workspace_id)
        assert data["config"]["original_filename"] == "test.xlsx"
        assert data["config"]["size"] == 2048

        mock_discover_schema.assert_called_once()
    finally:
        if os.path.exists(tmp_file_path):
            os.unlink(tmp_file_path)


def test_upload_invalid_extension(client, test_user, test_workspace_member, auth_headers):
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp_file:
        tmp_file.write(b"This is a text file")
        tmp_file_path = tmp_file.name

    try:
        with open(tmp_file_path, "rb") as f:
            response = client.post(
                "/api/v1/data-connections/upload",
                files={"file": ("test.txt", f, "text/plain")},
                data={"name": "Test Text", "file_type": "csv"},
                headers=auth_headers,
            )

        assert response.status_code == 400
        assert "Invalid file extension" in response.json()["detail"]
    finally:
        if os.path.exists(tmp_file_path):
            os.unlink(tmp_file_path)


@patch("app.services.storage.LocalStorageService.save_file")
@patch("app.services.data_connections.DataConnectionService.discover_schema")
def test_upload_invalid_mime_type(mock_discover_schema, mock_save_file, client, test_user, test_workspace_member, auth_headers):
    mock_save_file.return_value = {
        "path": "/fake/path/test.csv",
        "size": 1024,
        "checksum": "abc123",
        "original_filename": "test.csv",
    }

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp_file:
        tmp_file.write(b"name,age\nJohn,30\nJane,25")
        tmp_file_path = tmp_file.name

    try:
        with open(tmp_file_path, "rb") as f:
            response = client.post(
                "/api/v1/data-connections/upload",
                files={"file": ("test.csv", f, "application/json")},
                data={"name": "Test CSV", "file_type": "csv"},
                headers=auth_headers,
            )

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test CSV"
        assert data["type"] == "csv"
    finally:
        if os.path.exists(tmp_file_path):
            os.unlink(tmp_file_path)


@patch("app.services.storage.LocalStorageService.save_file")
@patch("app.services.data_connections.DataConnectionService.discover_schema")
def test_upload_empty_file(mock_discover_schema, mock_save_file, client, test_user, test_workspace_member, auth_headers):
    mock_save_file.return_value = {
        "path": "/fake/path/empty.csv",
        "size": 0,
        "checksum": "d41d8cd98f00b204e9800998ecf8427e",
        "original_filename": "empty.csv",
    }

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp_file:
        tmp_file_path = tmp_file.name

    try:
        with open(tmp_file_path, "rb") as f:
            response = client.post(
                "/api/v1/data-connections/upload",
                files={"file": ("empty.csv", f, "text/csv")},
                data={"name": "Empty CSV", "file_type": "csv"},
                headers=auth_headers,
            )

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test CSV"
        assert data["type"] == "csv"
    finally:
        if os.path.exists(tmp_file_path):
            os.unlink(tmp_file_path)


def test_upload_unauthorized(client):
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp_file:
        tmp_file.write(b"name,age\nJohn,30\nJane,25")
        tmp_file_path = tmp_file.name

    try:
        with open(tmp_file_path, "rb") as f:
            response = client.post(
                "/api/v1/data-connections/upload",
                files={"file": ("test.csv", f, "text/csv")},
                data={"name": "Test CSV", "file_type": "csv"},
            )

        assert response.status_code == 401
    finally:
        if os.path.exists(tmp_file_path):
            os.unlink(tmp_file_path)


def test_upload_no_workspace(client, test_user, auth_headers):
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp_file:
        tmp_file.write(b"name,age\nJohn,30\nJane,25")
        tmp_file_path = tmp_file.name

    try:
        with open(tmp_file_path, "rb") as f:
            response = client.post(
                "/api/v1/data-connections/upload",
                files={"file": ("test.csv", f, "text/csv")},
                data={"name": "Test CSV", "file_type": "csv"},
                headers=auth_headers,
            )

        assert response.status_code == 400
        assert "User must be part of a workspace" in response.json()["detail"]
    finally:
        if os.path.exists(tmp_file_path):
            os.unlink(tmp_file_path)


@patch("app.services.storage.LocalStorageService.save_file")
@patch("app.services.data_connections.DataConnectionService.discover_schema")
def test_upload_schema_discovery_failure(mock_discover_schema, mock_save_file, client, test_user, test_workspace_member, auth_headers):
    mock_save_file.return_value = {
        "path": "/fake/path/test.csv",
        "size": 1024,
        "checksum": "abc123",
        "original_filename": "test.csv",
    }
    mock_discover_schema.side_effect = Exception("Schema discovery failed")

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp_file:
        tmp_file.write(b"name,age\nJohn,30\nJane,25")
        tmp_file_path = tmp_file.name

    try:
        with open(tmp_file_path, "rb") as f:
            response = client.post(
                "/api/v1/data-connections/upload",
                files={"file": ("test.csv", f, "text/csv")},
                data={"name": "Test CSV", "file_type": "csv"},
                headers=auth_headers,
            )

        assert response.status_code == 201
        data = response.json()
        assert data["last_test_status"] == "failed"
        assert "Schema discovery failed" in data["last_test_error"]
    finally:
        if os.path.exists(tmp_file_path):
            os.unlink(tmp_file_path)
