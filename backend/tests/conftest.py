import os
import sys
import uuid
import asyncio
import logging
from pathlib import Path
from unittest.mock import patch

_backend_dir = str(Path(__file__).resolve().parent.parent)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

os.environ["TESTING"] = "1"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key-for-testing-only-1234"

# --- Step 1: Patch create_async_engine BEFORE app.db.base import ---
import sqlalchemy.ext.asyncio as _sa_asyncio
_orig_create_engine = _sa_asyncio.create_async_engine

def _safe_create_engine(url, **kwargs):
    if "sqlite" in str(url):
        kwargs.pop("pool_size", None)
        kwargs.pop("max_overflow", None)
        kwargs.pop("pool_pre_ping", None)
    return _orig_create_engine(url, **kwargs)

_sa_asyncio.create_async_engine = _safe_create_engine

# --- Step 2: Import db.base (creates engine/session at module level) ---
import app.db.base as _db_base_mod  # noqa: E402

_sa_asyncio.create_async_engine = _orig_create_engine

# --- Step 3: Import models to register them with metadata ---
from sqlalchemy import String as SAString, text  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.dialects import postgresql  # noqa: E402

from app.models.base import Base as ModelsBase  # noqa: E402

# --- Step 4: SQLite compat: replace postgresql.UUID columns with String(36) ---
for _table in ModelsBase.metadata.sorted_tables:
    for _col in _table.columns:
        if isinstance(_col.type, postgresql.UUID):
            _col.type = SAString(36)

# --- Step 5: De-duplicate indexes ---
_seen_indexes = set()
for _table in ModelsBase.metadata.sorted_tables:
    _deduped = []
    for _idx in _table.indexes:
        key = (_idx.name, tuple(c.name for c in _idx.columns))
        if _idx.name and _idx.name in _seen_indexes:
            continue
        if key in _seen_indexes:
            continue
        _seen_indexes.add(key)
        if _idx.name:
            _seen_indexes.add(_idx.name)
        _deduped.append(_idx)
    _table.indexes = set(_deduped)

# --- Step 6: UUID adapter for sqlite3 ---
import sqlite3 as _sqlite3  # noqa: E402
_sqlite3.register_adapter(uuid.UUID, lambda u: str(u))

# --- Step 7: Create test engine and patch app.db.base ---
_test_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    echo=False,
)
_TestSessionLocal = async_sessionmaker(
    _test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

_db_base_mod.engine = _test_engine
_db_base_mod.AsyncSessionLocal = _TestSessionLocal

# --- Step 8: Import app.main (lifespan references init_db/close_db) ---
from app.core.config import settings  # noqa: E402
from app.core.security import create_access_token  # noqa: E402
from app.api.deps import get_db as _orig_get_db, get_current_user as _orig_get_current_user  # noqa: E402
from app.models.user import User, Workspace, WorkspaceMember  # noqa: E402
import app.main as _app_main_mod  # noqa: E402
from app.main import app  # noqa: E402

# --- Step 9: Patch lifespan functions (main.py imported them by name) ---
async def _noop_async():
    pass

_app_main_mod.init_db = _noop_async
_app_main_mod.close_db = _noop_async
# Also patch the local ref in db.base in case anything else uses it
_db_base_mod.init_db = _noop_async
_db_base_mod.close_db = _noop_async

import pytest  # noqa: E402

# --- Create tables once at module level ---
_loop = asyncio.new_event_loop()

def _run(coro):
    return _loop.run_until_complete(coro)

async def _init_tables():
    async with _test_engine.begin() as conn:
        await conn.run_sync(ModelsBase.metadata.create_all)

_run(_init_tables())


@pytest.fixture(scope="function")
def db():
    session = _TestSessionLocal()

    yield session

    # Teardown: safe rollback + truncate + close
    try:
        _run(session.rollback())
    except Exception:
        pass

    async def _truncate():
        for table in reversed(ModelsBase.metadata.sorted_tables):
            try:
                await session.execute(text(f"DELETE FROM {table.name}"))
            except Exception:
                pass
        try:
            await session.commit()
        except Exception:
            pass

    try:
        _run(_truncate())
    except Exception:
        pass
    try:
        _run(session.close())
    except Exception:
        pass


@pytest.fixture(scope="function")
def client(db: AsyncSession):
    async def _override_get_db():
        yield db

    async def _override_get_current_user():
        from sqlalchemy import select
        result = await db.execute(select(User).limit(1))
        user = result.scalar_one_or_none()
        if user is None:
            from fastapi import HTTPException
            raise HTTPException(status_code=401, detail="No test user")
        return user

    app.dependency_overrides[_orig_get_db] = _override_get_db
    app.dependency_overrides[_orig_get_current_user] = _override_get_current_user

    from starlette.testclient import TestClient
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db: AsyncSession):
    user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        hashed_password="hashedpassword",
        full_name="Test User",
        is_active=True,
    )
    db.add(user)
    _run(db.commit())
    _run(db.refresh(user))
    return user


@pytest.fixture
def test_workspace(db: AsyncSession, test_user):
    workspace = Workspace(
        id=uuid.uuid4(),
        name="Test Workspace",
        slug="test-workspace",
        description="A test workspace",
        owner_id=test_user.id,
        is_active=True,
    )
    db.add(workspace)
    _run(db.commit())
    _run(db.refresh(workspace))
    return workspace


@pytest.fixture
def test_workspace_member(db: AsyncSession, test_user, test_workspace):
    member = WorkspaceMember(
        id=uuid.uuid4(),
        user_id=test_user.id,
        workspace_id=test_workspace.id,
        role="owner",
    )
    db.add(member)
    _run(db.commit())
    _run(db.refresh(member))
    return member


@pytest.fixture
def auth_headers(test_user):
    token = create_access_token(subject=str(test_user.id))
    return {"Authorization": f"Bearer {token}"}
