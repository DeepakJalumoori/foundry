from datetime import UTC, datetime, timedelta
import re
from urllib.parse import urlsplit

from app.providers.http_client import HttpSourceError, PoliteHttpClient
from app.providers.m4_base import CompanyIdentityDTO, HiringIntelligenceDTO, HiringSignalDTO, JobPostingDTO
from app.schemas.m4 import SourceEvidenceInput

REMOTIVE_API_URL = "https://remotive.com/api/remote-jobs"
REMOTEOK_API_URL = "https://remoteok.com/api"
STALE_JOB_DAYS = 90

_GREENHOUSE_RE = re.compile(r"https?://boards\.greenhouse\.io/([a-zA-Z0-9_-]+)", re.IGNORECASE)
_LEVER_RE = re.compile(r"https?://jobs\.lever\.co/([a-zA-Z0-9_.-]+)", re.IGNORECASE)
_ASHBY_RE = re.compile(r"https?://jobs\.ashbyhq\.com/([a-zA-Z0-9_.-]+)", re.IGNORECASE)


def detect_ats_tokens(urls_or_html: str) -> dict[str, str]:
    """Extract Greenhouse, Lever, or Ashby board tokens if explicitly linked."""
    tokens: dict[str, str] = {}
    if m := _GREENHOUSE_RE.search(urls_or_html):
        tokens["greenhouse"] = m.group(1)
    if m := _LEVER_RE.search(urls_or_html):
        tokens["lever"] = m.group(1)
    if m := _ASHBY_RE.search(urls_or_html):
        tokens["ashby"] = m.group(1)
    return tokens


def _parse_iso_dt(raw: str | None) -> datetime | None:
    if not raw or not raw.strip():
        return None
    cleaned = raw.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(cleaned)
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except ValueError:
        return None


def _is_recent(dt: datetime | None, now: datetime) -> bool:
    if dt is None:
        return True
    return (now - dt) <= timedelta(days=STALE_JOB_DAYS)


class RealJobBoardsAdapter:
    """Queries legitimate public job board APIs (Greenhouse, Lever, Ashby, Remotive, Remote OK)."""

    def __init__(self, http_client: PoliteHttpClient) -> None:
        self.http = http_client
        self._remotive_cache: list[dict] | None = None
        self._remoteok_cache: list[dict] | None = None

    def _get_remotive_jobs(self) -> list[dict]:
        if self._remotive_cache is None:
            payload = self.http.get_json(REMOTIVE_API_URL, params={"limit": 100})
            jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
            self._remotive_cache = [j for j in jobs if isinstance(j, dict)]
        return self._remotive_cache

    def _get_remoteok_jobs(self) -> list[dict]:
        if self._remoteok_cache is None:
            payload = self.http.get_json(REMOTEOK_API_URL)
            if isinstance(payload, list):
                self._remoteok_cache = [j for j in payload if isinstance(j, dict) and j.get("position")]
            else:
                self._remoteok_cache = []
        return self._remoteok_cache

    def fetch_greenhouse(self, token: str, company_name: str) -> list[JobPostingDTO]:
        url = f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs"
        payload = self.http.get_json(url)
        jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
        now = datetime.now(UTC)
        postings: list[JobPostingDTO] = []
        for job in jobs[:15]:
            if not isinstance(job, dict):
                continue
            title = str(job.get("title") or "").strip()
            job_url = str(job.get("absolute_url") or "").strip()
            if not title or not job_url.startswith(("http://", "https://")):
                continue
            loc = job.get("location", {}).get("name") if isinstance(job.get("location"), dict) else None
            updated = _parse_iso_dt(job.get("updated_at"))
            ev = SourceEvidenceInput(
                source_url=job_url,  # type: ignore[arg-type]
                source_title=f"{company_name} — {title} (Greenhouse)",
                source_domain=urlsplit(job_url).netloc.lower(),
                source_type="job_board",
                publication_date=updated,
                retrieved_at=now,
                excerpt=f"Active Greenhouse posting for {title} ({loc or 'Location unspecified'}).",
                source_provider="greenhouse",
                verification_status="verified",
                data_origin="real",
            )
            postings.append(
                JobPostingDTO(
                    title=title,
                    job_url=job_url,
                    location=str(loc).strip() if loc else None,
                    posting_date=updated,
                    is_currently_confirmed=_is_recent(updated, now),
                    data_origin="real",
                    evidence=[ev],
                )
            )
        return postings

    def fetch_lever(self, handle: str, company_name: str) -> list[JobPostingDTO]:
        url = f"https://api.lever.co/v0/postings/{handle}"
        payload = self.http.get_json(url, params={"mode": "json"})
        if not isinstance(payload, list):
            return []
        now = datetime.now(UTC)
        postings: list[JobPostingDTO] = []
        for job in payload[:15]:
            if not isinstance(job, dict):
                continue
            title = str(job.get("text") or "").strip()
            job_url = str(job.get("hostedUrl") or "").strip()
            if not title or not job_url.startswith(("http://", "https://")):
                continue
            cats = job.get("categories") if isinstance(job.get("categories"), dict) else {}
            loc = cats.get("location")
            emp_type = cats.get("commitment")
            created_ms = job.get("createdAt")
            posted_dt = datetime.fromtimestamp(created_ms / 1000, tz=UTC) if isinstance(created_ms, (int, float)) else None
            ev = SourceEvidenceInput(
                source_url=job_url,  # type: ignore[arg-type]
                source_title=f"{company_name} — {title} (Lever)",
                source_domain=urlsplit(job_url).netloc.lower(),
                source_type="job_board",
                publication_date=posted_dt,
                retrieved_at=now,
                excerpt=f"Active Lever posting for {title} ({loc or 'Location unspecified'}).",
                source_provider="lever",
                verification_status="verified",
                data_origin="real",
            )
            postings.append(
                JobPostingDTO(
                    title=title,
                    job_url=job_url,
                    location=str(loc).strip() if loc else None,
                    employment_type=str(emp_type).strip() if emp_type else None,
                    posting_date=posted_dt,
                    is_currently_confirmed=_is_recent(posted_dt, now),
                    data_origin="real",
                    evidence=[ev],
                )
            )
        return postings

    def fetch_ashby(self, board: str, company_name: str) -> list[JobPostingDTO]:
        url = f"https://api.ashbyhq.com/posting-api/job-board/{board}"
        payload = self.http.get_json(url)
        jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
        now = datetime.now(UTC)
        postings: list[JobPostingDTO] = []
        for job in jobs[:15]:
            if not isinstance(job, dict):
                continue
            title = str(job.get("title") or "").strip()
            job_url = str(job.get("jobUrl") or "").strip()
            if not title or not job_url.startswith(("http://", "https://")):
                continue
            loc = job.get("location")
            posted_dt = _parse_iso_dt(job.get("publishedAt"))
            ev = SourceEvidenceInput(
                source_url=job_url,  # type: ignore[arg-type]
                source_title=f"{company_name} — {title} (Ashby)",
                source_domain=urlsplit(job_url).netloc.lower(),
                source_type="job_board",
                publication_date=posted_dt,
                retrieved_at=now,
                excerpt=f"Active Ashby posting for {title} ({loc or 'Location unspecified'}).",
                source_provider="ashby",
                verification_status="verified",
                data_origin="real",
            )
            postings.append(
                JobPostingDTO(
                    title=title,
                    job_url=job_url,
                    location=str(loc).strip() if loc else None,
                    employment_type=str(job.get("employmentType") or "").strip() or None,
                    posting_date=posted_dt,
                    is_currently_confirmed=_is_recent(posted_dt, now),
                    data_origin="real",
                    evidence=[ev],
                )
            )
        return postings

    def collect_for_company(
        self,
        company: CompanyIdentityDTO,
        *,
        ats_tokens: dict[str, str] | None = None,
    ) -> tuple[HiringIntelligenceDTO, list[tuple[str, str]]]:
        """Collect verified public job openings from ATS APIs and public remote job boards."""
        postings: list[JobPostingDTO] = []
        signals: list[HiringSignalDTO] = []
        errors: list[tuple[str, str]] = []
        tokens = ats_tokens or {}
        now = datetime.now(UTC)

        if "greenhouse" in tokens:
            try:
                postings.extend(self.fetch_greenhouse(tokens["greenhouse"], company.name))
            except HttpSourceError as exc:
                errors.append(("greenhouse", exc.detail))

        if "lever" in tokens:
            try:
                postings.extend(self.fetch_lever(tokens["lever"], company.name))
            except HttpSourceError as exc:
                errors.append(("lever", exc.detail))

        if "ashby" in tokens:
            try:
                postings.extend(self.fetch_ashby(tokens["ashby"], company.name))
            except HttpSourceError as exc:
                errors.append(("ashby", exc.detail))

        target_name = company.name.strip().lower()
        try:
            for job in self._get_remotive_jobs():
                comp = str(job.get("company_name") or "").strip().lower()
                if comp and (comp == target_name or target_name in comp):
                    job_url = str(job.get("url") or "").strip()
                    title = str(job.get("title") or "").strip()
                    if not job_url.startswith(("http://", "https://")) or not title:
                        continue
                    pub = _parse_iso_dt(job.get("publication_date"))
                    ev = SourceEvidenceInput(
                        source_url=job_url,  # type: ignore[arg-type]
                        source_title=f"{company.name} — {title} (Remotive)",
                        source_domain="remotive.com",
                        source_type="job_board",
                        publication_date=pub,
                        retrieved_at=now,
                        excerpt=f"Public Remotive job listing: {title}.",
                        source_provider="remotive",
                        verification_status="verified",
                        data_origin="real",
                    )
                    postings.append(
                        JobPostingDTO(
                            title=title,
                            job_url=job_url,
                            location=str(job.get("candidate_required_location") or "").strip() or None,
                            employment_type=str(job.get("job_type") or "").strip() or None,
                            posting_date=pub,
                            is_currently_confirmed=_is_recent(pub, now),
                            data_origin="real",
                            evidence=[ev],
                        )
                    )
        except HttpSourceError as exc:
            errors.append(("remotive", exc.detail))

        try:
            for job in self._get_remoteok_jobs():
                comp = str(job.get("company") or "").strip().lower()
                if comp and (comp == target_name or target_name in comp):
                    job_url = str(job.get("url") or job.get("apply_url") or "").strip()
                    title = str(job.get("position") or "").strip()
                    if not job_url.startswith(("http://", "https://")) or not title:
                        continue
                    pub = _parse_iso_dt(job.get("date"))
                    ev = SourceEvidenceInput(
                        source_url=job_url,  # type: ignore[arg-type]
                        source_title=f"{company.name} — {title} (Remote OK)",
                        source_domain="remoteok.com",
                        source_type="job_board",
                        publication_date=pub,
                        retrieved_at=now,
                        excerpt=f"Public Remote OK job listing: {title}.",
                        source_provider="remoteok",
                        verification_status="verified",
                        data_origin="real",
                    )
                    postings.append(
                        JobPostingDTO(
                            title=title,
                            job_url=job_url,
                            location=str(job.get("location") or "").strip() or None,
                            posting_date=pub,
                            is_currently_confirmed=_is_recent(pub, now),
                            data_origin="real",
                            evidence=[ev],
                        )
                    )
        except HttpSourceError as exc:
            errors.append(("remoteok", exc.detail))

        active_postings = [p for p in postings if p.is_currently_confirmed]
        if active_postings:
            first = active_postings[0]
            signals.append(
                HiringSignalDTO(
                    signal_type="public_job_posting",
                    title=f"{len(active_postings)} active public job posting(s) found",
                    observed_fact=f"Verified {len(active_postings)} recent public job opening(s) for {company.name}.",
                    role_titles=[p.title for p in active_postings[:5]],
                    location=first.location,
                    job_posting_url=first.job_url,
                    publication_date=first.posting_date,
                    has_confirmed_open_role=True,
                    data_origin="real",
                    evidence=first.evidence,
                )
            )

        return HiringIntelligenceDTO(signals=signals, job_postings=postings), errors
