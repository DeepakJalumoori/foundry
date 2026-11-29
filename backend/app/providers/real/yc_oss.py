from datetime import UTC, datetime
from urllib.parse import urlsplit

from app.providers.http_client import HttpSourceError, PoliteHttpClient
from app.providers.m4_base import DiscoveredStartupDTO, DiscoveryQuery
from app.schemas.m4 import CompanyStage, SourceEvidenceInput

YC_OSS_HIRING_URL = "https://yc-oss.github.io/api/companies/hiring.json"
YC_OSS_TOP_URL = "https://yc-oss.github.io/api/companies/top.json"

_STAGE_MAP: dict[str, CompanyStage] = {
    "early": "seed",
    "growth": "series_b",
    "seed": "seed",
    "series a": "series_a",
    "series b": "series_b",
    "series c": "series_c",
    "pre-seed": "pre_seed",
}


def _map_yc_stage(raw_stage: str | None) -> CompanyStage:
    if not raw_stage:
        return "seed"
    return _STAGE_MAP.get(raw_stage.strip().lower(), "other")


class YCOSSAdapter:
    """Adapter for the unofficial YC OSS community dataset (yc-oss.github.io)."""

    source_id = "yc_oss"

    def __init__(self, http_client: PoliteHttpClient) -> None:
        self.http = http_client

    def discover(self, query: DiscoveryQuery) -> list[DiscoveredStartupDTO]:
        """Fetch active/top YC startups and rank by overlap with candidate skills & industries."""
        try:
            payload = self.http.get_json(YC_OSS_HIRING_URL)
        except HttpSourceError:
            payload = self.http.get_json(YC_OSS_TOP_URL)

        if not isinstance(payload, list):
            raise HttpSourceError("MALFORMED_SOURCE_JSON", "YC OSS dataset did not return a JSON list.")

        terms = {
            t.strip().lower()
            for t in [*query.technologies, *query.candidate_skills, *query.target_industries]
            if t and t.strip()
        }
        now = datetime.now(UTC)
        scored: list[tuple[int, dict]] = []

        for item in payload:
            if not isinstance(item, dict):
                continue
            status = str(item.get("status") or "").lower()
            if status and status not in {"active", ""}:
                continue
            website = str(item.get("website") or "").strip()
            name = str(item.get("name") or "").strip()
            if not name or not website.startswith(("http://", "https://")):
                continue

            haystack = " ".join(
                [
                    name,
                    str(item.get("one_liner") or ""),
                    str(item.get("long_description") or ""),
                    str(item.get("industry") or ""),
                    str(item.get("subindustry") or ""),
                    " ".join(str(t) for t in (item.get("tags") or [])),
                    " ".join(str(i) for i in (item.get("industries") or [])),
                ]
            ).lower()

            score = sum(1 for term in terms if term in haystack) if terms else 1
            if item.get("isHiring"):
                score += 1
            if score > 0:
                scored.append((score, item))

        scored.sort(key=lambda pair: (-pair[0], str(pair[1].get("name") or "")))
        results: list[DiscoveredStartupDTO] = []

        for _score, item in scored[: query.max_companies]:
            name = str(item["name"]).strip()
            website = str(item["website"]).strip()
            slug = str(item.get("slug") or "").strip()
            yc_url = str(item.get("url") or (f"https://www.ycombinator.com/companies/{slug}" if slug else website))
            one_liner = str(item.get("one_liner") or "").strip() or None
            batch = str(item.get("batch") or "").strip()
            team_size = item.get("team_size")
            emp_range = f"~{team_size} employees" if isinstance(team_size, int) and team_size > 0 else None
            tags = [str(t) for t in (item.get("tags") or []) if t][:8]
            domain = urlsplit(yc_url).netloc.lower() or "yc-oss.github.io"

            ev = SourceEvidenceInput(
                source_url=yc_url,  # type: ignore[arg-type]
                source_title=f"{name} — YC OSS Community Dataset (Unofficial, {batch or 'YC'})",
                source_domain=domain,
                source_type="public_registry",
                publication_date=None,
                retrieved_at=now,
                excerpt=(
                    f"[Unofficial YC OSS Dataset] {name} ({batch}): {one_liner or 'YC company'}."
                )[:500],
                source_provider=self.source_id,
                verification_status="verified",
                data_origin="real",
            )

            results.append(
                DiscoveredStartupDTO(
                    name=name,
                    official_website=website,
                    external_id=f"yc_oss:{slug or item.get('id', name)}",
                    description=one_liner,
                    industry=str(item.get("industry") or "").strip() or None,
                    headquarters=str(item.get("all_locations") or "").strip() or None,
                    stage=_map_yc_stage(str(item.get("stage") or "")),
                    employee_range=emp_range,
                    tech_stack=tags,
                    data_origin="real",
                    evidence=[ev],
                )
            )

        return results
