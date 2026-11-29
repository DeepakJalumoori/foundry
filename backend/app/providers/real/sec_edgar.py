from datetime import UTC, datetime, timedelta

from app.providers.http_client import HttpSourceError, PoliteHttpClient
from app.providers.m4_base import FundingEventDTO
from app.schemas.m4 import SourceEvidenceInput

SEC_EFTS_SEARCH_URL = "https://efts.sec.gov/LATEST/search-index"


class SecEdgarAdapter:
    """Adapter for official US SEC EDGAR Form D filings via efts.sec.gov."""

    source_id = "sec_edgar"

    def __init__(self, http_client: PoliteHttpClient) -> None:
        self.http = http_client

    def search_form_d(self, company_name: str, *, window_days: int = 180) -> list[FundingEventDTO]:
        """Search SEC EDGAR Form D filings matching company_name."""
        if not company_name or not company_name.strip():
            return []

        start_date = (datetime.now(UTC) - timedelta(days=window_days)).date().isoformat()
        end_date = datetime.now(UTC).date().isoformat()
        payload = self.http.get_json(
            SEC_EFTS_SEARCH_URL,
            params={
                "q": f'"{company_name.strip()}"',
                "forms": "D",
                "dateRange": "custom",
                "startdt": start_date,
                "enddt": end_date,
            },
        )
        if not isinstance(payload, dict):
            raise HttpSourceError("MALFORMED_SOURCE_JSON", "SEC EDGAR returned non-object JSON.")

        hits = payload.get("hits", {}).get("hits", [])
        if not isinstance(hits, list):
            return []

        now = datetime.now(UTC)
        events: list[FundingEventDTO] = []
        clean_target = company_name.strip().lower()

        for hit in hits[:5]:
            src = hit.get("_source") if isinstance(hit, dict) else None
            if not isinstance(src, dict):
                continue
            display_names = src.get("display_names") or []
            if not any(clean_target in str(n).lower() for n in display_names):
                continue

            file_date_raw = str(src.get("file_date") or "").strip()
            adsh = str(src.get("adsh") or "").strip()
            ciks = src.get("ciks") or []
            cik = str(ciks[0]).lstrip("0") if ciks else ""
            announced_dt: datetime | None = None
            if file_date_raw:
                try:
                    announced_dt = datetime.fromisoformat(file_date_raw).replace(tzinfo=UTC)
                except ValueError:
                    announced_dt = None

            if cik and adsh:
                adsh_nodash = adsh.replace("-", "")
                filing_url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh_nodash}/{adsh}-index.htm"
            else:
                filing_url = "https://www.sec.gov/edgar/searchedgar/companysearch"

            entity_label = str(display_names[0]) if display_names else company_name
            ev = SourceEvidenceInput(
                source_url=filing_url,  # type: ignore[arg-type]
                source_title=f"SEC Form D Filing — {entity_label} ({file_date_raw or 'undated'})",
                source_domain="www.sec.gov",
                source_type="public_registry",
                publication_date=announced_dt,
                retrieved_at=now,
                excerpt=f"Official SEC Form D notice of exempt offering filed by {entity_label} on {file_date_raw}.",
                source_provider=self.source_id,
                verification_status="verified",
                data_origin="real",
            )
            events.append(
                FundingEventDTO(
                    round_type="other",
                    funding_state="confirmed",
                    amount=None,
                    currency=None,
                    announced_date=announced_dt,
                    publication_date=announced_dt,
                    retrieved_at=now,
                    original_claim=f"SEC Form D filing ({adsh or 'EDGAR'}) on {file_date_raw or 'unknown date'}",
                    confirmed=True,
                    data_origin="real",
                    evidence=[ev],
                )
            )
        return events
