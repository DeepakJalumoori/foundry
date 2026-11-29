from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.m4 import SourceRegistry


@dataclass(frozen=True, slots=True)
class SourceDefinition:
    source_id: str
    source_name: str
    category: str
    base_url: str
    access_method: str
    auth_required: bool
    is_enabled: bool
    rate_limit_note: str
    terms_note: str
    default_health: str


SOURCE_CATALOG: tuple[SourceDefinition, ...] = (
    SourceDefinition(
        source_id="yc_oss",
        source_name="YC OSS Community Dataset",
        category="startup_discovery",
        base_url="https://yc-oss.github.io/api/",
        access_method="public_api",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Static GitHub Pages JSON; cache/limit requests politely.",
        terms_note="Unofficial community-maintained YC directory dataset; must be labelled unofficial.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="sec_edgar",
        source_name="SEC EDGAR Form D Search",
        category="funding",
        base_url="https://efts.sec.gov/LATEST/search-index",
        access_method="public_api",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="SEC Fair Access: max 10 req/sec, descriptive User-Agent required.",
        terms_note="Official US SEC public filings (Form D); no API key required.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="techcrunch_rss",
        source_name="TechCrunch Startups RSS",
        category="funding",
        base_url="https://techcrunch.com/category/startups/feed/",
        access_method="rss_feed",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Standard RSS polling; avoid aggressive bursts.",
        terms_note="Public RSS feed; link back to original article URL.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="eu_startups_rss",
        source_name="EU-Startups RSS",
        category="funding",
        base_url="https://www.eu-startups.com/feed/",
        access_method="rss_feed",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Standard RSS polling.",
        terms_note="Public RSS feed; European startup funding news.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="geekwire_rss",
        source_name="GeekWire RSS",
        category="funding",
        base_url="https://www.geekwire.com/feed/",
        access_method="rss_feed",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Standard RSS polling.",
        terms_note="Public RSS feed; US/Pacific Northwest tech & startup news.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="inc42_rss",
        source_name="Inc42 RSS",
        category="funding",
        base_url="https://inc42.com/feed/",
        access_method="rss_feed",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Standard RSS polling.",
        terms_note="Public RSS feed; Indian startup & funding coverage.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="remotive",
        source_name="Remotive Public Jobs API",
        category="jobs",
        base_url="https://remotive.com/api/remote-jobs",
        access_method="public_api",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Public API; limit polling frequency.",
        terms_note="Public remote jobs JSON API; preserve original Remotive URL.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="remoteok",
        source_name="Remote OK Public API",
        category="jobs",
        base_url="https://remoteok.com/api",
        access_method="public_api",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Public JSON feed; credit Remote OK and link to job URL.",
        terms_note="Public remote jobs JSON API.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="greenhouse",
        source_name="Greenhouse Job Board API",
        category="jobs",
        base_url="https://boards-api.greenhouse.io/v1/boards/",
        access_method="public_api",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Official public job board API per company board token.",
        terms_note="Official Greenhouse public postings API; no auth required for public boards.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="lever",
        source_name="Lever Postings API",
        category="jobs",
        base_url="https://api.lever.co/v0/postings/",
        access_method="public_api",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Official public postings API per company handle.",
        terms_note="Official Lever public postings API.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="ashby",
        source_name="Ashby Public Job Postings API",
        category="jobs",
        base_url="https://api.ashbyhq.com/posting-api/job-board/",
        access_method="public_api",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Official public job board API per company board.",
        terms_note="Official Ashby public postings API.",
        default_health="healthy",
    ),
    SourceDefinition(
        source_id="official_website",
        source_name="Official Company Websites",
        category="company_research",
        base_url="https://",
        access_method="public_html",
        auth_required=False,
        is_enabled=True,
        rate_limit_note="Polite single-pass fetch of /, /about, /team, /careers.",
        terms_note="Public HTML only; respects 403/WAF blocks without bypassing.",
        default_health="healthy",
    ),
    # Documented blocked / paid / unconfigured sources
    SourceDefinition(
        source_id="finsmes_rss",
        source_name="FinSMEs RSS",
        category="funding",
        base_url="https://www.finsmes.com/feed",
        access_method="rss_feed",
        auth_required=False,
        is_enabled=False,
        rate_limit_note="Blocked by upstream WAF (HTTP 403).",
        terms_note="Automated fetch returned HTTP 403; not bypassed per policy.",
        default_health="blocked",
    ),
    SourceDefinition(
        source_id="entrackr_rss",
        source_name="Entrackr RSS",
        category="funding",
        base_url="https://entrackr.com/feed/",
        access_method="rss_feed",
        auth_required=False,
        is_enabled=False,
        rate_limit_note="Feed endpoint returned HTTP 404.",
        terms_note="Public RSS feed unavailable (404) at verification time.",
        default_health="blocked",
    ),
    SourceDefinition(
        source_id="crunchbase",
        source_name="Crunchbase API",
        category="funding",
        base_url="https://api.crunchbase.com/",
        access_method="licensed_api",
        auth_required=True,
        is_enabled=False,
        rate_limit_note="Requires commercial Crunchbase API key.",
        terms_note="Paid/licensed API; configure CRUNCHBASE_API_KEY only with valid license.",
        default_health="unconfigured",
    ),
    SourceDefinition(
        source_id="dealroom",
        source_name="Dealroom API",
        category="startup_discovery",
        base_url="https://api.dealroom.co/",
        access_method="licensed_api",
        auth_required=True,
        is_enabled=False,
        rate_limit_note="Requires commercial Dealroom API subscription.",
        terms_note="Paid/licensed API; no credentials configured.",
        default_health="unconfigured",
    ),
    SourceDefinition(
        source_id="recentfunding",
        source_name="Recent Funding API",
        category="funding",
        base_url="https://recentfunding.com/docs/",
        access_method="licensed_api",
        auth_required=True,
        is_enabled=False,
        rate_limit_note="Requires API key / subscription.",
        terms_note="Configure RECENTFUNDING_API_KEY to enable.",
        default_health="unconfigured",
    ),
    SourceDefinition(
        source_id="wellfound",
        source_name="Wellfound",
        category="jobs",
        base_url="https://wellfound.com/",
        access_method="blocked",
        auth_required=True,
        is_enabled=False,
        rate_limit_note="No unauthenticated public API.",
        terms_note="Anti-bot & login restrictions; not scraped per policy.",
        default_health="blocked",
    ),
    SourceDefinition(
        source_id="linkedin",
        source_name="LinkedIn",
        category="founders",
        base_url="https://www.linkedin.com/",
        access_method="blocked",
        auth_required=True,
        is_enabled=False,
        rate_limit_note="Scraping prohibited.",
        terms_note="No unauthorized LinkedIn scraping permitted.",
        default_health="blocked",
    ),
)


def _is_source_configured(defn: SourceDefinition, settings: Settings) -> bool:
    if defn.source_id == "crunchbase":
        return bool(settings.crunchbase_api_key and settings.crunchbase_api_key.strip())
    if defn.source_id == "recentfunding":
        return bool(settings.recentfunding_api_key and settings.recentfunding_api_key.strip())
    return not defn.auth_required


def sync_source_registry(db: Session, settings: Settings) -> list[SourceRegistry]:
    """Ensure all evaluated sources exist in source_registry without storing secrets."""
    rows: list[SourceRegistry] = []
    for defn in SOURCE_CATALOG:
        configured = _is_source_configured(defn, settings)
        existing = db.scalar(select(SourceRegistry).where(SourceRegistry.source_id == defn.source_id))
        if existing is None:
            row = SourceRegistry(
                source_id=defn.source_id,
                source_name=defn.source_name,
                category=defn.category,
                base_url=defn.base_url,
                access_method=defn.access_method,
                auth_required=defn.auth_required,
                is_configured=configured,
                is_enabled=defn.is_enabled and configured,
                rate_limit_note=defn.rate_limit_note,
                terms_note=defn.terms_note,
                health_status=(
                    "blocked"
                    if defn.default_health == "blocked"
                    else (defn.default_health if configured else "unconfigured")
                ),
            )
            try:
                with db.begin_nested():
                    db.add(row)
                    db.flush()
                rows.append(row)
            except IntegrityError:
                existing_after = db.scalar(
                    select(SourceRegistry).where(SourceRegistry.source_id == defn.source_id)
                )
                if existing_after is not None:
                    rows.append(existing_after)
        else:
            existing.is_configured = configured
            existing.source_name = defn.source_name
            existing.base_url = defn.base_url
            existing.access_method = defn.access_method
            existing.rate_limit_note = defn.rate_limit_note
            existing.terms_note = defn.terms_note
            rows.append(existing)
    db.flush()
    return rows


def record_source_outcome(
    db: Session,
    source_id: str,
    *,
    success: bool,
    error_message: str | None = None,
    blocked: bool = False,
) -> None:
    """Update source health and last_success_at / last_error after a real fetch."""
    row = db.scalar(select(SourceRegistry).where(SourceRegistry.source_id == source_id))
    if row is None:
        return
    if success:
        row.last_success_at = datetime.now(UTC)
        row.last_error = None
        row.health_status = "healthy"
    else:
        row.last_error = (error_message or "Unknown error")[:500]
        row.health_status = "blocked" if blocked else "degraded"
    db.flush()
