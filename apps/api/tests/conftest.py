from collections.abc import Generator
import os
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

os.environ["ENVIRONMENT"] = "test"
os.environ["EXECUTION_PROVIDER"] = "local_sandbox"
os.environ["LLM_PROVIDER"] = "heuristic"
os.environ["JWT_SECRET_KEY"] = "test-suite-jwt-secret-key-minimum-32-bytes"
os.environ["EXECUTION_TIMEOUT_SECONDS"] = "2.5"

from app.core.config import get_settings
from app.core.rate_limit import rate_limiter

get_settings.cache_clear()

from app.infrastructure.database.models import Base
from app.infrastructure.database.session import get_db
from app.main import create_app
from app.modules.questions.service import seed_questions_from_directory


@pytest.fixture()
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    rate_limiter.reset()
    external_test_db_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if external_test_db_url:
        test_engine = create_engine(external_test_db_url, pool_pre_ping=True)
        Base.metadata.drop_all(bind=test_engine)
        Base.metadata.create_all(bind=test_engine)
    else:
        db_file = tmp_path / "test_maitreyi.db"
        test_engine = create_engine(
            f"sqlite:///{db_file}",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(bind=test_engine)

    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    settings = get_settings()
    with TestingSessionLocal() as seed_db:
        seed_questions_from_directory(seed_db, settings.datasets_dir / "questions")

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    test_engine.dispose()
