from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.providers.http_client import HttpSourceError, PoliteHttpClient
from app.providers.m4_base import CompanyIdentityDTO, DiscoveryQuery, M4ProviderError
from app.providers.m4_demo import build_m4_provider_set, resolve_effective_data_mode
from app.providers.real.job_boards import RealJobBoardsAdapter, detect_ats_tokens
from app.providers.real.m4_real import (
    RealFounderProvider,
    RealProviderBundle,
    RealStartupDiscoveryProvider,
)
from app.providers.real.official_site import OfficialSiteAdapter
from app.providers.real.rss_funding import (
    RssFundingAdapter,
    _extract_explicit_amount,
    _extract_round_type,
)
from app.providers.real.sec_edgar import SecEdgarAdapter
from app.providers.real.yc_oss import YCOSSAdapter
from app.providers.source_registry import record_source_outcome, sync_source_registry


def test_http_client_handles_403_429_timeout_and_malformed_json(monkeypatch) -> None:
    client = PoliteHttpClient(timeout_seconds=1.0, max_retries=0, rate_limit_seconds=0.0)

    def _mock_403(*_args, **_kwargs):
        return httpx.Response(403, request=httpx.Request("GET", "https://example.com"))

    monkeypatch.setattr(httpx.Client, "get", _mock_403)
    with pytest.raises(HttpSourceError) as exc_403:
        client.get("https://example.com/feed")
    assert exc_403.value.code == "SOURCE_FORBIDDEN"

    def _mock_429(*_args, **_kwargs):
        return httpx.Response(429, request=httpx.Request("GET", "https://example.com"))

    monkeypatch.setattr(httpx.Client, "get", _mock_429)
    with pytest.raises(HttpSourceError) as exc_429:
        client.get("https://example.com/feed")
    assert exc_429.value.code == "RATE_LIMITED"

    def _mock_timeout(*_args, **_kwargs):
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx.Client, "get", _mock_timeout)
    with pytest.raises(HttpSourceError) as exc_to:
        client.get("https://example.com/feed")
    assert exc_to.value.code == "SOURCE_TIMEOUT"

    def _mock_bad_json(*_args, **_kwargs):
        return httpx.Response(200, text="not-json", request=httpx.Request("GET", "https://example.com"))

    monkeypatch.setattr(httpx.Client, "get", _mock_bad_json)
    with pytest.raises(HttpSourceError) as exc_json:
        client.get_json("https://example.com/api")
    assert exc_json.value.code == "MALFORMED_SOURCE_JSON"


def test_yc_oss_adapter_parses_and_labels_unofficial_real_data() -> None:
    mock_http = MagicMock(spec=PoliteHttpClient)
    mock_http.get_json.return_value = [
        {
            "id": 1,
            "name": "Acme Vector",
            "slug": "acme-vector",
            "website": "https://acmevector.example",
            "one_liner": "Python and SQLite vector engine",
            "industry": "Developer Tools",
            "all_locations": "San Francisco, CA",
            "team_size": 12,
            "stage": "Seed",
            "status": "Active",
            "isHiring": True,
            "batch": "W25",
            "tags": ["Python", "SQLite"],
            "url": "https://www.ycombinator.com/companies/acme-vector",
        }
    ]
    adapter = YCOSSAdapter(mock_http)
    results = adapter.discover(DiscoveryQuery(candidate_skills=["Python"], max_companies=5))
    assert len(results) == 1
    assert results[0].name == "Acme Vector"
    assert results[0].data_origin == "real"
    assert "Unofficial" in results[0].evidence[0].source_title
    assert results[0].evidence[0].source_provider == "yc_oss"


def test_rss_funding_adapter_window_amount_and_intent_rules() -> None:
    recent_date = (datetime.now(UTC) - timedelta(days=3)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    old_date = (datetime.now(UTC) - timedelta(days=60)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    rss_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>NovaGrid raises $12M Series A for grid AI</title>
        <link>https://techcrunch.com/2026/11/novagrid-series-a/</link>
        <pubDate>{recent_date}</pubDate>
        <description>NovaGrid secured $12M led by Example Ventures.</description>
      </item>
      <item>
        <title>StealthCo seeking to raise seed funding</title>
        <link>https://techcrunch.com/2026/11/stealthco-talks/</link>
        <pubDate>{recent_date}</pubDate>
        <description>StealthCo is in talks with investors.</description>
      </item>
      <item>
        <title>OldStartup raises $5M seed</title>
        <link>https://techcrunch.com/2026/09/oldstartup/</link>
        <pubDate>{old_date}</pubDate>
        <description>Old announcement outside 30-day window.</description>
      </item>
    </channel></rss>"""

    mock_http = MagicMock(spec=PoliteHttpClient)
    mock_http.get_text.side_effect = [
        rss_xml,
        HttpSourceError("SOURCE_FORBIDDEN", "403 blocked", 403),
        "<not-xml",
        rss_xml,
    ]
    adapter = RssFundingAdapter(mock_http)
    items, errors = adapter.fetch_recent_funding_news(window_days=30, max_items=10)
    assert len(errors) == 2
    assert any(i.company_name == "NovaGrid" and i.amount == 12_000_000 and i.currency == "USD" and i.funding_state == "reported" for i in items)
    assert any(i.company_name == "StealthCo" and i.amount is None and i.funding_state == "fundraising_intent" for i in items)
    assert not any(i.company_name == "OldStartup" for i in items)
    assert _extract_explicit_amount("undisclosed seed round") == (None, None)
    assert _extract_round_type("Series B extension") == "series_b"


def test_sec_edgar_adapter_parses_form_d() -> None:
    mock_http = MagicMock(spec=PoliteHttpClient)
    mock_http.get_json.return_value = {
        "hits": {
            "hits": [
                {
                    "_source": {
                        "display_names": ["NovaGrid Inc."],
                        "file_date": "2026-11-10",
                        "adsh": "0001234567-26-000001",
                        "ciks": ["0001234567"],
                    }
                }
            ]
        }
    }
    adapter = SecEdgarAdapter(mock_http)
    events = adapter.search_form_d("NovaGrid")
    assert len(events) == 1
    assert events[0].funding_state == "confirmed"
    assert events[0].amount is None
    assert "sec.gov/Archives/edgar/data/1234567" in str(events[0].evidence[0].source_url)


def test_job_boards_and_freshness_policy() -> None:
    tokens = detect_ats_tokens('Visit <a href="https://boards.greenhouse.io/novagrid">Careers</a>')
    assert tokens == {"greenhouse": "novagrid"}

    recent_iso = (datetime.now(UTC) - timedelta(days=5)).isoformat()
    stale_iso = (datetime.now(UTC) - timedelta(days=120)).isoformat()

    mock_http = MagicMock(spec=PoliteHttpClient)
    mock_http.get_json.side_effect = [
        {
            "jobs": [
                {
                    "title": "Backend Engineer",
                    "absolute_url": "https://boards.greenhouse.io/novagrid/jobs/1",
                    "location": {"name": "Remote"},
                    "updated_at": recent_iso,
                },
                {
                    "title": "Old Role",
                    "absolute_url": "https://boards.greenhouse.io/novagrid/jobs/2",
                    "location": {"name": "NYC"},
                    "updated_at": stale_iso,
                },
            ]
        },
        {"jobs": []},  # remotive
        [],  # remoteok
    ]
    adapter = RealJobBoardsAdapter(mock_http)
    intel, errors = adapter.collect_for_company(
        CompanyIdentityDTO(company_id="c1", name="NovaGrid"),
        ats_tokens=tokens,
    )
    assert errors == []
    assert len(intel.job_postings) == 2
    assert intel.job_postings[0].is_currently_confirmed is True
    assert intel.job_postings[1].is_currently_confirmed is False
    assert len(intel.signals) == 1
    assert intel.signals[0].has_confirmed_open_role is True


def test_official_site_extracts_explicit_email_only_never_guesses() -> None:
    html_with_email = """
    <html><head><title>NovaGrid</title><meta name="description" content="Grid AI platform"></head>
    <body>
      <p>Ada Lovelace - Co-founder &amp; CEO (ada@novagrid.com)</p>
      <a href="mailto:info@novagrid.com">Contact us</a>
      <a href="https://jobs.lever.co/novagrid">Jobs</a>
    </body></html>
    """
    mock_http = MagicMock(spec=PoliteHttpClient)
    mock_http.get_text.side_effect = [
        html_with_email,
        HttpSourceError("SOURCE_NOT_FOUND", "404", 404),
        HttpSourceError("SOURCE_NOT_FOUND", "404", 404),
        HttpSourceError("SOURCE_NOT_FOUND", "404", 404),
    ]
    adapter = OfficialSiteAdapter(mock_http)
    snap = adapter.inspect_company_site("https://novagrid.com")
    assert snap.company_contact_emails == ["info@novagrid.com"]
    assert snap.founder_emails == {"ada lovelace": "ada@novagrid.com"}
    assert snap.ats_tokens == {"lever": "novagrid"}
    assert snap.founders[0][0] == "Ada Lovelace"

    bundle = RealProviderBundle(Settings(_env_file=None, data_mode="real"))
    bundle.site_cache["https://novagrid.com"] = snap
    founders = RealFounderProvider(bundle).discover_founders(
        CompanyIdentityDTO(company_id="c1", name="NovaGrid", official_website="https://novagrid.com")
    )
    assert len(founders) == 1
    assert founders[0].public_email == "ada@novagrid.com"
    assert founders[0].contact_verification_status == "published_on_official_source"


def test_real_mode_never_silently_falls_back_to_demo() -> None:
    settings = Settings(_env_file=None, data_mode="real")
    assert resolve_effective_data_mode(settings) == "real"
    disc, *_ = build_m4_provider_set(settings)
    assert isinstance(disc, RealStartupDiscoveryProvider)

    bundle = RealProviderBundle(settings)
    bundle.yc_oss = MagicMock()
    bundle.yc_oss.discover.side_effect = HttpSourceError("SOURCE_UNAVAILABLE", "offline", 502)
    bundle.rss_funding = MagicMock()
    bundle.rss_funding.fetch_recent_funding_news.return_value = (
        [],
        [
            ("techcrunch_rss", "offline"),
            ("eu_startups_rss", "offline"),
            ("geekwire_rss", "offline"),
            ("inc42_rss", "offline"),
        ],
    )
    provider = RealStartupDiscoveryProvider(bundle)
    with pytest.raises(M4ProviderError) as exc_info:
        provider.discover_startups(DiscoveryQuery())
    assert exc_info.value.code == "REAL_DISCOVERY_UNAVAILABLE"


def test_sources_endpoint_and_registry_sync(client: TestClient, db_session: Session) -> None:
    settings = Settings(_env_file=None, data_mode="real")
    sync_source_registry(db_session, settings)
    record_source_outcome(db_session, "yc_oss", success=True)
    db_session.commit()

    resp = client.get("/api/sources")
    assert resp.status_code == 200
    payload = resp.json()
    ids = {item["source_id"]: item for item in payload["items"]}
    assert "yc_oss" in ids
    assert ids["crunchbase"]["is_configured"] is False
    assert ids["linkedin"]["health_status"] == "blocked"
    assert "gemini_api_key" not in resp.text.lower()
    assert "secret" not in resp.text.lower()


def test_alembic_0006_to_0007_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "m7_migration.db"
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    import os
    old_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    try:
        from app.core.config import get_settings
        get_settings.cache_clear()
        command.upgrade(cfg, "20261127_0006")
        command.upgrade(cfg, "20261128_0007")
        command.downgrade(cfg, "20261127_0006")
        command.upgrade(cfg, "20261128_0007")
    finally:
        if old_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = old_url
        from app.core.config import get_settings
        get_settings.cache_clear()
