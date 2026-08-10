"""Quick check: what keys does the upload endpoint return?"""
import sys, os, uuid, tempfile
from unittest.mock import patch

os.environ["TESTING"] = "1"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key-for-testing-only-1234"

import sqlalchemy.ext.asyncio as _sa
_orig = _sa.create_async_engine
def _safe(url, **kw):
    if "sqlite" in str(url):
        kw.pop("pool_size", None); kw.pop("max_overflow", None); kw.pop("pool_pre_ping", None)
    return _orig(url, **kw)
_sa.create_async_engine = _safe

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import app.db.base as _db_mod
_sa.create_async_engine = _orig

import asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import String as SAString, text
from sqlalchemy.dialects import postgresql
from app.models.base import Base as ModelsBase

for t in ModelsBase.metadata.sorted_tables:
    for c in t.columns:
        if isinstance(c.type, postgresql.UUID):
            c.type = SAString(36)

import sqlite3
sqlite3.register_adapter(uuid.UUID, lambda u: str(u))

engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

_loop = asyncio.new_event_loop()
async def _create():
    async with engine.begin() as conn:
        await conn.run_sync(ModelsBase.metadata.create_all)
_loop.run_until_complete(_create())

from app.models.user import User, Workspace, WorkspaceMember
from app.core.security import create_access_token

async def _setup():
    async with SessionLocal() as s:
        user = User(id=uuid.uuid4(), email="t@t.com", hashed_password="x", full_name="T", is_active=True)
        s.add(user); await s.commit(); await s.refresh(user)
        ws = Workspace(id=uuid.uuid4(), name="W", slug="w", owner_id=user.id, is_active=True)
        s.add(ws); await s.commit(); await s.refresh(ws)
        wm = WorkspaceMember(id=uuid.uuid4(), user_id=user.id, workspace_id=ws.id, role="owner")
        s.add(wm); await s.commit()
        return user.id

user_id = _loop.run_until_complete(_setup())

# Patch app modules
_db_mod.engine = engine
_db_mod.AsyncSessionLocal = SessionLocal
import app.main as _main_mod
async def _noop(): pass
_main_mod.init_db = _noop
_main_mod.close_db = _noop

from app.main import app
from app.api.deps import get_db as _orig_get_db, get_current_user as _orig_get_current_user
from starlette.testclient import TestClient

async def _get_db():
    async with SessionLocal() as s:
        yield s

async def _get_user():
    async with SessionLocal() as s:
        from sqlalchemy import select
        r = await s.execute(select(User).limit(1))
        return r.scalar_one_or_none()

app.dependency_overrides[_orig_get_db] = _get_db
app.dependency_overrides[_orig_get_current_user] = _get_user

token = create_access_token(str(user_id))
headers = {"Authorization": f"Bearer {token}"}

with patch("app.services.storage.LocalStorageService.save_file") as mock_save, \
     patch("app.services.data_connections.DataConnectionService.discover_schema"):
    mock_save.return_value = {"path": "/f/t.csv", "size": 10, "checksum": "x", "original_filename": "t.csv"}
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tf:
        tf.write(b"a,b\n1,2")
        tf.flush()
        with open(tf.name, "rb") as f:
            with TestClient(app, raise_server_exceptions=False) as c:
                resp = c.post("/api/v1/data-connections/upload",
                    files={"file": ("t.csv", f, "text/csv")},
                    data={"name": "T", "file_type": "csv"},
                    headers=headers)
                print("STATUS:", resp.status_code)
                j = resp.json()
                print("KEYS:", sorted(j.keys()))
                print("JSON:", j)
