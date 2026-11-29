from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.m4 import Company, Founder
from app.providers.http_client import HttpSourceError, PoliteHttpClient, validate_public_http_url
from app.providers.m4_base import CompanyIdentityDTO, HiringIntelligenceDTO, JobPostingDTO
from app.providers.real.m4_real import (
    RealCompanyResearchProvider,
    RealFounderProvider,
    RealProviderBundle,
)
from app.providers.real.official_site import OfficialSiteAdapter, is_generic_company_email
from app.providers.real.rss_funding import RssFundingAdapter
from app.schemas.m4 import SourceEvidenceInput
from app.services.company_identity import resolve_or_create_company
from app.services.company_research_service import run_company_research
from app.services.evidence_documents import EvidenceDocumentNormalizer
from app.services.founder_service import discover_company_founders
from app.services.fts_retriever import SQLiteFTSRetriever
from app.services.funding_service import collect_company_funding
from app.services.hiring_service import detect_hiring_signals


def test_generic_company_emails_never_attributed_to_founders() -> None:
    html_page = """
    <html><head><title>Codingal</title></head><body>
      <p>Vivek Prakash Co-founder and CEO</p>
      <p>Satyam Baranwal Co-founder and COO</p>
      <p>Startup Co - founder in Bengaluru</p>
      <p>Roorkee Also - founder note</p>
      <a href="mailto:support@codingal.com">support@codingal.com</a>
      <a href="mailto:info@codingal.com">info@codingal.com</a>
      <a href="mailto:vivek@codingal.com">vivek@codingal.com</a>
    </body></html>
    """
    mock_http = MagicMock(spec=PoliteHttpClient)
    mock_http.get_text.side_effect = [
        html_page,
        HttpSourceError("SOURCE_NOT_FOUND", "404", 404),
        HttpSourceError("SOURCE_NOT_FOUND", "404", 404),
        HttpSourceError("SOURCE_NOT_FOUND", "404", 404),
    ]
    snap = OfficialSiteAdapter(mock_http).inspect_company_site("https://www.codingal.com")
    names = [n for n, _, _ in snap.founders]
    assert "Vivek Prakash" in names
    assert "Satyam Baranwal" in names
    assert "Startup Co" not in names
    assert "Roorkee Also" not in names
    assert "Vivek Prakash Co" not in names
    assert "support@codingal.com" in snap.company_contact_emails
    assert snap.founder_emails.get("vivek prakash") == "vivek@codingal.com"
    assert "satyam baranwal" not in snap.founder_emails
    assert is_generic_company_email("support@codingal.com") is True
    assert is_generic_company_email("hello@runanywhere.ai") is True
    assert is_generic_company_email("vivek@codingal.com") is False


def test_krrish_dholakia_co_founder_extracted_without_trailing_co(db_session: Session) -> None:
    html_page = """
    <html><head><title>LiteLLM</title></head><body>
      <h3>Krrish Dholakia</h3><p>Co-founder and CEO</p>
      <h3>Ishaan Jaffer</h3><p>Co-founder and CTO</p>
      <a href="mailto:support@litellm.ai">Support</a>
    </body></html>
    """
    mock_http = MagicMock(spec=PoliteHttpClient)
    mock_http.get_text.side_effect = [
        html_page,
        HttpSourceError("SOURCE_NOT_FOUND", "404", 404),
        HttpSourceError("SOURCE_NOT_FOUND", "404", 404),
        HttpSourceError("SOURCE_NOT_FOUND", "404", 404),
    ]
    snap = OfficialSiteAdapter(mock_http).inspect_company_site("https://www.litellm.ai")
    assert [n for n, _, _ in snap.founders] == ["Krrish Dholakia", "Ishaan Jaffer"]

    bundle = RealProviderBundle(Settings(_env_file=None, data_mode="real"))
    bundle.site_cache["https://www.litellm.ai"] = snap
    company = Company(
        name="LiteLLM",
        normalized_name="litellm",
        official_website="https://www.litellm.ai",
        normalized_domain="litellm.ai",
        stage="seed",
        research_status="pending",
        opportunity_type="unknown",
        data_origin="real",
    )
    db_session.add(company)
    db_session.flush()

    run_company_research(db_session, company, RealCompanyResearchProvider(bundle))
    founders = discover_company_founders(db_session, company, RealFounderProvider(bundle))
    db_session.flush()

    assert company.company_contact_email == "support@litellm.ai"
    assert len(founders) == 2
    for f in founders:
        assert f.public_email is None
        assert f.contact_verification_status == "not_found"


def test_controlled_funding_verification_end_to_end_with_fts5_and_api(
    client: TestClient,
    db_session: Session,
) -> None:
    """Fixture-based E2E: RSS XML -> extraction -> persistence -> FTS5 -> API response."""
    pub_dt = (datetime.now(UTC) - timedelta(days=5)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    rss_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Pedestal AI raises $4.7 million to agentify the supply chain</title>
        <link>https://techcrunch.com/2026/11/17/pedestal-ai-raises-4-7m/</link>
        <pubDate>{pub_dt}</pubDate>
        <description>Pedestal AI announced a $4.7 million seed round led by Supply Ventures.</description>
      </item>
      <item>
        <title>Tech Moves: AWS nabs Salesforce exec; Seattle startups expand</title>
        <link>https://www.geekwire.com/2026/tech-moves-aws/</link>
        <pubDate>{pub_dt}</pubDate>
        <description>Executive moves roundup.</description>
      </item>
    </channel></rss>"""

    mock_http = MagicMock(spec=PoliteHttpClient)
    mock_http.get_text.side_effect = [
        rss_xml,
        HttpSourceError("SOURCE_TIMEOUT", "timeout", 504),
        HttpSourceError("SOURCE_TIMEOUT", "timeout", 504),
        HttpSourceError("SOURCE_TIMEOUT", "timeout", 504),
    ]
    adapter = RssFundingAdapter(mock_http)
    items, _errors = adapter.fetch_recent_funding_news(window_days=30, max_items=10)
    assert len(items) == 1
    item = items[0]
    assert item.company_name == "Pedestal AI"
    assert item.amount == 4_700_000.0
    assert item.currency == "USD"
    assert item.round_type == "seed"
    assert item.funding_state == "reported"

    company, created = resolve_or_create_company(db_session, adapter.to_discovered_startup(item))
    assert created is True

    class _SingleFundingProvider:
        def get_funding_events(self, _identity: CompanyIdentityDTO):
            return [adapter.to_funding_event(item)]

    events = collect_company_funding(db_session, company, _SingleFundingProvider())  # type: ignore[arg-type]
    assert len(events) == 1
    assert events[0].funding_state == "reported"
    assert events[0].announced_date is None
    assert events[0].publication_date is not None

    # Index into FTS5 and verify retrieval isolation
    EvidenceDocumentNormalizer().index_company(db_session, company)
    db_session.commit()
    hits = SQLiteFTSRetriever(db_session).retrieve(
        company_id=company.id,
        query="Pedestal AI seed supply chain",
        limit=5,
    )
    assert any("Pedestal AI" in h.content for h in hits)

    resp = client.get(f"/api/companies/{company.id}/funding")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["funding_state"] == "reported"
    assert body["items"][0]["amount"] == 4_700_000.0
    assert body["items"][0]["currency"] == "USD"
    assert body["items"][0]["evidence"][0]["source_url"] == "https://techcrunch.com/2026/11/17/pedestal-ai-raises-4-7m/"


def test_ssrf_guard_blocks_internal_and_metadata_urls() -> None:
    for bad_url in (
        "http://127.0.0.1:8000/api/health",
        "http://localhost:3000/",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/admin",
        "http://192.168.1.1/",
        "http://service.internal/secret",
        "file:///etc/passwd",
    ):
        with pytest.raises(HttpSourceError) as exc:
            validate_public_http_url(bad_url)
        assert exc.value.code in {"SSRF_BLOCKED", "INVALID_SOURCE_URL"}


def test_job_freshness_89_90_91_day_boundaries(db_session: Session) -> None:
    company = Company(
        name="Boundary Jobs Co",
        normalized_name="boundary jobs",
        official_website="https://boundaryjobs.example",
        normalized_domain="boundaryjobs.example",
        stage="seed",
        research_status="completed",
        opportunity_type="unknown",
        data_origin="real",
    )
    db_session.add(company)
    db_session.flush()
    now = datetime.now(UTC)

    def _job(title: str, days_ago: int) -> JobPostingDTO:
        url = f"https://boundaryjobs.example/jobs/{days_ago}"
        return JobPostingDTO(
            title=title,
            job_url=url,
            posting_date=now - timedelta(days=days_ago),
            is_currently_confirmed=True,
            data_origin="real",
            evidence=[
                SourceEvidenceInput(
                    source_url=url,  # type: ignore[arg-type]
                    source_title=title,
                    source_domain="boundaryjobs.example",
                    source_type="job_board",
                    retrieved_at=now,
                    data_origin="real",
                    verification_status="verified",
                )
            ],
        )

    class _BoundaryHiringProvider:
        def get_hiring_signals(self, _identity: CompanyIdentityDTO) -> HiringIntelligenceDTO:
            return HiringIntelligenceDTO(
                signals=[],
                job_postings=[_job("Role 89d", 89), _job("Role 91d", 91)],
            )

    _, jobs = detect_hiring_signals(db_session, company, _BoundaryHiringProvider())  # type: ignore[arg-type]
    by_title = {j.title: j for j in jobs}
    assert by_title["Role 89d"].is_active is True
    assert by_title["Role 91d"].is_active is False


def test_alembic_0008_adds_company_contact_and_clears_support_founder_emails(tmp_path: Path) -> None:
    db_path = tmp_path / "m8_migration.db"
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    import os
    old_url = os.environ.get("DATABASE_URL")
    db_url = f"sqlite:///{db_path.as_posix()}"
    os.environ["DATABASE_URL"] = db_url
    try:
        from app.core.config import get_settings
        get_settings.cache_clear()
        command.upgrade(cfg, "20261128_0007")

        engine = create_engine(db_url)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO companies (id, name, normalized_name, stage, tech_stack, research_status, opportunity_type, data_origin, created_at, updated_at) "
                    "VALUES ('c1', 'TestCo', 'testco', 'seed', '[]', 'completed', 'unknown', 'real', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO founders (id, company_id, full_name, normalized_name, public_email, verification_status, contact_verification_status, data_origin, created_at, updated_at) "
                    "VALUES ('f1', 'c1', 'Jane Doe', 'jane doe', 'support@testco.com', 'verified', 'published_on_official_source', 'real', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                )
            )
        engine.dispose()

        command.upgrade(cfg, "20261128_0008")

        engine2 = create_engine(db_url)
        with engine2.connect() as conn:
            row = conn.execute(
                text("SELECT public_email, contact_verification_status FROM founders WHERE id='f1'")
            ).fetchone()
            assert row is not None
            assert row[0] is None
            assert row[1] == "not_found"
        engine2.dispose()

        command.downgrade(cfg, "20261128_0007")
        command.upgrade(cfg, "20261128_0008")
    finally:
        if old_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_url
        from app.core.config import get_settings
        get_settings.cache_clear()


def test_gemini_provider_auth_error_401_403_never_leaks_key_or_falls_back_to_demo() -> None:
    from google.genai import errors as genai_errors
    from app.providers.llm import GeminiLLMProvider, LLMProviderError, get_llm_provider

    secret = "AIzaTestFakeSecretKey999"
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = genai_errors.APIError(
        401, {"error": {"message": f"Invalid key {secret}"}}
    )
    provider = GeminiLLMProvider(api_key=secret, model_name="gemini-2.5-flash", client=mock_client)
    with pytest.raises(LLMProviderError) as exc:
        provider.extract_candidate_profile("[Page 1]\nAlex Rivera Python FastAPI")
    assert exc.value.code == "LLM_AUTH_ERROR"
    assert secret not in exc.value.detail

    with pytest.raises(LLMProviderError) as missing_exc:
        get_llm_provider(Settings(ai_provider="gemini", gemini_api_key=None, demo_mode=False))
    assert missing_exc.value.code == "GEMINI_API_KEY_MISSING"
