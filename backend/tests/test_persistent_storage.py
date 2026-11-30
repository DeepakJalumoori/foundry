from collections.abc import Generator
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, ensure_storage_directories, get_settings, resolve_sqlite_db_path
from app.core.database import create_engine_from_url, get_db
from app.main import create_app


def test_local_default_storage_paths_when_foundry_data_dir_unset() -> None:
    settings = Settings(_env_file=None)
    assert settings.foundry_data_dir is None
    assert settings.database_url == "sqlite:///./foundry.db"
    assert settings.upload_dir == Path("./uploads")

    empty_settings = Settings(_env_file=None, foundry_data_dir="")  # type: ignore[arg-type]
    assert empty_settings.foundry_data_dir is None
    assert empty_settings.database_url == "sqlite:///./foundry.db"
    assert empty_settings.upload_dir == Path("./uploads")


def test_foundry_data_dir_configures_database_and_upload_paths(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "persistent_data"
    monkeypatch.setenv("FOUNDRY_DATA_DIR", str(data_dir))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("UPLOAD_DIR", raising=False)

    settings = Settings(_env_file=None)
    assert settings.foundry_data_dir == data_dir
    assert settings.database_url == f"sqlite:///{(data_dir / 'foundry.db').as_posix()}"
    assert settings.upload_dir == data_dir / "uploads"


def test_foundry_data_dir_unix_mount_produces_four_slash_sqlite_url() -> None:
    settings = Settings(_env_file=None, foundry_data_dir=Path("/data"))
    assert settings.database_url == "sqlite:////data/foundry.db"
    assert settings.upload_dir == Path("/data/uploads")


def test_explicit_database_url_and_upload_dir_override_foundry_data_dir(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    custom_db = tmp_path / "custom" / "app.db"
    custom_uploads = tmp_path / "custom_uploads"

    settings = Settings(
        _env_file=None,
        foundry_data_dir=data_dir,
        database_url=f"sqlite:///{custom_db.as_posix()}",
        upload_dir=custom_uploads,
    )
    assert settings.database_url == f"sqlite:///{custom_db.as_posix()}"
    assert settings.upload_dir == custom_uploads


def test_directory_creation_and_wal_files_alongside_database(tmp_path: Path) -> None:
    data_dir = tmp_path / "nested" / "volume"
    assert not data_dir.exists()

    settings = Settings(_env_file=None, foundry_data_dir=data_dir)
    ensure_storage_directories(settings)

    assert data_dir.is_dir()
    assert (data_dir / "uploads").is_dir()

    db_path = resolve_sqlite_db_path(settings.database_url)
    assert db_path == data_dir / "foundry.db"

    engine = create_engine_from_url(settings.database_url)
    try:
        with engine.begin() as conn:
            journal_mode = conn.execute(text("PRAGMA journal_mode")).scalar_one()
            assert str(journal_mode).lower() == "wal"
            conn.execute(text("CREATE TABLE IF NOT EXISTS _wal_check (id INTEGER PRIMARY KEY)"))
            conn.execute(text("INSERT INTO _wal_check (id) VALUES (1)"))
            assert (data_dir / "foundry.db").exists()
            assert (data_dir / "foundry.db-wal").exists()
            assert (data_dir / "foundry.db-shm").exists()
    finally:
        engine.dispose()


def test_alembic_and_resume_upload_persist_under_foundry_data_dir(tmp_path: Path, monkeypatch) -> None:
    data_dir = tmp_path / "railway_data"
    monkeypatch.setenv("FOUNDRY_DATA_DIR", str(data_dir))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("UPLOAD_DIR", raising=False)
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    try:
        command.upgrade(cfg, "head")

        expected_db = data_dir / "foundry.db"
        expected_uploads = data_dir / "uploads"
        assert expected_db.exists()

        settings = get_settings()
        assert settings.database_url == f"sqlite:///{expected_db.as_posix()}"
        assert settings.upload_dir == expected_uploads

        engine = create_engine_from_url(settings.database_url)
        try:
            tables = set(inspect(engine).get_table_names())
            assert {"candidates", "research_runs", "candidate_profiles", "companies"}.issubset(tables)

            TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
            app = create_app()

            def _override_get_db() -> Generator[Session, None, None]:
                session = TestingSessionLocal()
                try:
                    yield session
                finally:
                    session.close()

            app.dependency_overrides[get_db] = _override_get_db
            app.dependency_overrides[get_settings] = lambda: settings

            with TestClient(app) as test_client:
                health_resp = test_client.get("/api/health")
                assert health_resp.status_code == 200
                assert health_resp.json()["database"] == "ok"

                pdf_bytes = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"
                upload_resp = test_client.post(
                    "/api/runs",
                    files={"resume_file": ("resume.pdf", pdf_bytes, "application/pdf")},
                )
                assert upload_resp.status_code == 201

            stored_pdfs = list(expected_uploads.glob("*.pdf"))
            assert len(stored_pdfs) == 1
        finally:
            engine.dispose()
    finally:
        get_settings.cache_clear()


def test_ensure_storage_directories_validates_writability(tmp_path: Path, monkeypatch) -> None:
    import pytest

    data_dir = tmp_path / "readonly_data"
    settings = Settings(_env_file=None, foundry_data_dir=data_dir)

    def _fail_probe(*_args, **_kwargs):
        raise PermissionError("read-only volume")

    monkeypatch.setattr("app.core.config.tempfile.NamedTemporaryFile", _fail_probe)

    with pytest.raises(RuntimeError, match="is not writable"):
        ensure_storage_directories(settings)


def test_alembic_migrations_set_wal_mode_on_fresh_database(tmp_path: Path, monkeypatch) -> None:
    import sqlite3

    data_dir = tmp_path / "alembic_wal"
    monkeypatch.setenv("FOUNDRY_DATA_DIR", str(data_dir))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("UPLOAD_DIR", raising=False)
    get_settings.cache_clear()

    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    try:
        command.upgrade(cfg, "head")
        db_path = data_dir / "foundry.db"
        assert db_path.exists()

        conn = sqlite3.connect(db_path)
        try:
            mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
            assert str(mode).lower() == "wal"
        finally:
            conn.close()
    finally:
        get_settings.cache_clear()


def test_create_app_switches_existing_delete_mode_db_to_wal_and_preserves_data(
    tmp_path: Path, monkeypatch
) -> None:
    import sqlite3

    data_dir = tmp_path / "existing_delete"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "foundry.db"

    seed_conn = sqlite3.connect(db_path)
    try:
        seed_conn.execute("PRAGMA journal_mode=DELETE")
        seed_conn.execute("CREATE TABLE existing_records (id INTEGER PRIMARY KEY, note TEXT NOT NULL)")
        seed_conn.execute("INSERT INTO existing_records (id, note) VALUES (1, 'keep-me')")
        seed_conn.commit()
        assert str(seed_conn.execute("PRAGMA journal_mode").fetchone()[0]).lower() == "delete"
    finally:
        seed_conn.close()

    monkeypatch.setenv("FOUNDRY_DATA_DIR", str(data_dir))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("UPLOAD_DIR", raising=False)
    get_settings.cache_clear()

    try:
        create_app()

        verify_conn = sqlite3.connect(db_path)
        try:
            mode = verify_conn.execute("PRAGMA journal_mode").fetchone()[0]
            row = verify_conn.execute("SELECT note FROM existing_records WHERE id = 1").fetchone()
            assert str(mode).lower() == "wal"
            assert row == ("keep-me",)
        finally:
            verify_conn.close()
    finally:
        get_settings.cache_clear()


def test_in_memory_sqlite_unaffected_by_wal_configuration() -> None:
    engine = create_engine_from_url("sqlite:///:memory:")
    try:
        with engine.connect() as conn:
            journal_mode = conn.execute(text("PRAGMA journal_mode")).scalar_one()
            foreign_keys = conn.execute(text("PRAGMA foreign_keys")).scalar_one()
            busy_timeout = conn.execute(text("PRAGMA busy_timeout")).scalar_one()
            assert str(journal_mode).lower() == "memory"
            assert foreign_keys == 1
            assert busy_timeout == 15000
    finally:
        engine.dispose()

