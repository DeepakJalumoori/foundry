from datetime import UTC, datetime

from app.core.config import Settings
from app.providers.http_client import HttpSourceError, PoliteHttpClient
from app.providers.m4_base import (
    CompanyIdentityDTO,
    CompanyResearchDTO,
    CompanyResearchProvider,
    DiscoveredStartupDTO,
    DiscoveryQuery,
    FounderDTO,
    FounderProvider,
    FundingEventDTO,
    FundingProvider,
    HiringIntelligenceDTO,
    HiringSignalProvider,
    M4ProviderError,
    StartupDiscoveryProvider,
)
from app.providers.real.job_boards import RealJobBoardsAdapter
from app.providers.real.official_site import OfficialSiteAdapter, OfficialSiteSnapshot
from app.providers.real.rss_funding import ParsedRssFundingItem, RssFundingAdapter
from app.providers.real.sec_edgar import SecEdgarAdapter
from app.providers.real.yc_oss import YCOSSAdapter
from app.schemas.m4 import SourceEvidenceInput


class RealProviderBundle:
    """Shared per-run bundle of real-world adapters with in-run caching."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.http = PoliteHttpClient(
            user_agent=settings.http_user_agent,
            timeout_seconds=settings.provider_timeout_seconds,
            max_retries=settings.provider_max_retries,
            rate_limit_seconds=settings.http_rate_limit_seconds,
        )
        self.yc_oss = YCOSSAdapter(self.http)
        self.rss_funding = RssFundingAdapter(self.http)
        self.sec_edgar = SecEdgarAdapter(self.http)
        self.job_boards = RealJobBoardsAdapter(self.http)
        self.official_site = OfficialSiteAdapter(self.http)

        self.site_cache: dict[str, OfficialSiteSnapshot] = {}
        self.rss_items_by_company: dict[str, list[ParsedRssFundingItem]] = {}
        self.funding_window_days: int = settings.default_funding_window_days
        self.source_outcomes: list[tuple[str, bool, str | None, bool]] = []

    def record_outcome(
        self,
        source_id: str,
        *,
        success: bool,
        error: str | None = None,
        blocked: bool = False,
    ) -> None:
        self.source_outcomes.append((source_id, success, error, blocked))

    def get_site_snapshot(self, website_url: str | None) -> OfficialSiteSnapshot | None:
        if not website_url:
            return None
        if website_url in self.site_cache:
            return self.site_cache[website_url]
        try:
            snap = self.official_site.inspect_company_site(website_url)
            self.site_cache[website_url] = snap
            self.record_outcome("official_website", success=True)
            return snap
        except HttpSourceError as exc:
            self.record_outcome(
                "official_website",
                success=False,
                error=exc.detail,
                blocked=(exc.code == "SOURCE_FORBIDDEN"),
            )
            return None


class RealStartupDiscoveryProvider(StartupDiscoveryProvider):
    """Discovers real startups from YC OSS and recent funding RSS feeds (never falls back to demo)."""

    def __init__(self, bundle: RealProviderBundle) -> None:
        self.bundle = bundle

    def discover_startups(self, query: DiscoveryQuery) -> list[DiscoveredStartupDTO]:
        self.bundle.funding_window_days = query.funding_window_days
        discovered: list[DiscoveredStartupDTO] = []
        any_succeeded = False
        last_error: str | None = None

        # 1. Recent Funding RSS Feeds (TechCrunch, EU-Startups, GeekWire, Inc42)
        rss_items, rss_errors = self.bundle.rss_funding.fetch_recent_funding_news(
            window_days=query.funding_window_days,
            max_items=max(4, query.max_companies),
        )
        if rss_items or len(rss_errors) < 4:
            any_succeeded = True
            for sid in ("techcrunch_rss", "eu_startups_rss", "geekwire_rss", "inc42_rss"):
                err = next((msg for esid, msg in rss_errors if esid == sid), None)
                self.bundle.record_outcome(sid, success=(err is None), error=err)
        for esid, msg in rss_errors:
            last_error = msg
            self.bundle.record_outcome(esid, success=False, error=msg)

        # 2. YC OSS Community Dataset
        yc_items: list[DiscoveredStartupDTO] = []
        try:
            yc_items = self.bundle.yc_oss.discover(query)
            self.bundle.record_outcome("yc_oss", success=True)
            any_succeeded = True
        except HttpSourceError as exc:
            last_error = exc.detail
            self.bundle.record_outcome("yc_oss", success=False, error=exc.detail, blocked=(exc.code == "SOURCE_FORBIDDEN"))

        # Reserve up to half of max_companies for recent RSS funding news, rest from YC OSS
        rss_quota = min(len(rss_items), max(2, query.max_companies // 2)) if yc_items else query.max_companies
        for item in rss_items:
            key = item.company_name.strip().lower()
            self.bundle.rss_items_by_company.setdefault(key, []).append(item)
            if len(discovered) < rss_quota:
                discovered.append(self.bundle.rss_funding.to_discovered_startup(item))

        for yc_dto in yc_items:
            if len(discovered) >= query.max_companies:
                break
            discovered.append(yc_dto)

        if not any_succeeded:
            raise M4ProviderError(
                "REAL_DISCOVERY_UNAVAILABLE",
                f"All configured real discovery providers failed: {last_error or 'network unavailable'}",
                status_code=502,
            )

        return discovered[: query.max_companies]


class RealCompanyResearchProvider(CompanyResearchProvider):
    """Researches real companies via their official public websites."""

    def __init__(self, bundle: RealProviderBundle) -> None:
        self.bundle = bundle

    def research_company(self, company: CompanyIdentityDTO) -> CompanyResearchDTO:
        snap = self.bundle.get_site_snapshot(company.official_website)
        if snap is None:
            return CompanyResearchDTO(
                summary=f"Official website inspection unavailable or not provided for {company.name}.",
                status="completed_with_warnings",
                data_origin="real",
                warnings=["Official website could not be inspected; relying on discovery evidence."],
                evidence=[],
            )
        return CompanyResearchDTO(
            description=snap.description,
            company_contact_email=snap.company_contact_emails[0] if snap.company_contact_emails else None,
            summary=snap.description or snap.title or f"Inspected official website for {company.name}.",
            status="completed",
            data_origin="real",
            evidence=snap.evidence,
        )


class RealFundingProvider(FundingProvider):
    """Collects real funding evidence from RSS news reports and official SEC EDGAR Form D filings."""

    def __init__(self, bundle: RealProviderBundle) -> None:
        self.bundle = bundle

    def get_funding_events(self, company: CompanyIdentityDTO) -> list[FundingEventDTO]:
        events: list[FundingEventDTO] = []

        # 1. RSS funding items matched during discovery
        for item in self.bundle.rss_items_by_company.get(company.name.strip().lower(), []):
            events.append(self.bundle.rss_funding.to_funding_event(item))

        # 2. SEC EDGAR Form D official filings
        try:
            sec_events = self.bundle.sec_edgar.search_form_d(
                company.name,
                window_days=max(self.bundle.funding_window_days, 180),
            )
            events.extend(sec_events)
            self.bundle.record_outcome("sec_edgar", success=True)
        except HttpSourceError as exc:
            self.bundle.record_outcome(
                "sec_edgar",
                success=False,
                error=exc.detail,
                blocked=(exc.code == "SOURCE_FORBIDDEN"),
            )

        return events


class RealHiringSignalProvider(HiringSignalProvider):
    """Collects verified public job postings from Greenhouse, Lever, Ashby, Remotive, and Remote OK."""

    def __init__(self, bundle: RealProviderBundle) -> None:
        self.bundle = bundle

    def get_hiring_signals(self, company: CompanyIdentityDTO) -> HiringIntelligenceDTO:
        snap = self.bundle.get_site_snapshot(company.official_website)
        ats_tokens = snap.ats_tokens if snap else {}
        intel, errors = self.bundle.job_boards.collect_for_company(company, ats_tokens=ats_tokens)
        for sid, msg in errors:
            self.bundle.record_outcome(sid, success=False, error=msg)
        for sid in ("remotive", "remoteok"):
            if not any(esid == sid for esid, _ in errors):
                self.bundle.record_outcome(sid, success=True)
        return intel


class RealFounderProvider(FounderProvider):
    """Discovers founders and explicitly published official business emails (never guesses)."""

    def __init__(self, bundle: RealProviderBundle) -> None:
        self.bundle = bundle

    def discover_founders(self, company: CompanyIdentityDTO) -> list[FounderDTO]:
        snap = self.bundle.get_site_snapshot(company.official_website)
        if snap is None or not snap.founders:
            return []

        now = datetime.now(UTC)
        founders: list[FounderDTO] = []
        for full_name, role_title, src_url in snap.founders:
            # Never attribute generic company emails (support@, info@, etc.) to an individual founder
            pub_email = snap.founder_emails.get(full_name.lower())
            contact_status = "published_on_official_source" if pub_email else "not_found"

            ev = SourceEvidenceInput(
                source_url=src_url,  # type: ignore[arg-type]
                source_title=f"{company.name} — Official Page",
                source_domain=snap.domain,
                source_type="official_website",
                retrieved_at=now,
                excerpt=f"{full_name}, {role_title} (observed on official website).",
                source_provider="official_website",
                verification_status="verified",
                data_origin="real",
            )
            founders.append(
                FounderDTO(
                    full_name=full_name,
                    role_title=role_title,
                    public_profile_url=src_url,
                    public_email=pub_email,
                    verification_status="verified",
                    contact_verification_status=contact_status,
                    data_origin="real",
                    evidence=[ev],
                )
            )
        return founders
