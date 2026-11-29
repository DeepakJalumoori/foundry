from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
import html
import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

from app.providers.http_client import HttpSourceError, PoliteHttpClient
from app.providers.m4_base import DiscoveredStartupDTO, FundingEventDTO
from app.schemas.m4 import CompanyStage, SourceEvidenceInput

RSS_FEEDS: tuple[tuple[str, str, str], ...] = (
    ("techcrunch_rss", "TechCrunch Startups", "https://techcrunch.com/category/startups/feed/"),
    ("eu_startups_rss", "EU-Startups", "https://www.eu-startups.com/feed/"),
    ("geekwire_rss", "GeekWire", "https://www.geekwire.com/feed/"),
    ("inc42_rss", "Inc42", "https://inc42.com/feed/"),
)

_AMOUNT_RE = re.compile(
    r"(?P<curr>[\$€£₹])\s*(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>billion|million|bn|mn|cr|crore|m|b|k)?\b",
    re.IGNORECASE,
)
_ROUND_PATTERNS: tuple[tuple[str, CompanyStage], ...] = (
    ("pre-seed", "pre_seed"),
    ("pre seed", "pre_seed"),
    ("seed", "seed"),
    ("series a", "series_a"),
    ("series b", "series_b"),
    ("series c", "series_c"),
)
_FUNDRAISING_INTENT_MARKERS = (
    "seeking to raise",
    "in talks to raise",
    "plans to raise",
    "looking to raise",
    "targets $",
    "eyes $",
)
_FUNDING_ACTION_MARKERS = (
    "raises",
    "raised",
    "secures",
    "secured",
    "closes",
    "closed",
    "lands",
    "bags",
    "funding",
    "financing",
    "seed round",
    "series a",
    "series b",
    "series c",
)
_CURRENCY_MAP = {"$": "USD", "€": "EUR", "£": "GBP", "₹": "INR"}


@dataclass(frozen=True, slots=True)
class ParsedRssFundingItem:
    source_id: str
    source_name: str
    company_name: str
    article_title: str
    article_url: str
    publication_date: datetime | None
    summary: str
    round_type: CompanyStage
    funding_state: str
    amount: float | None
    currency: str | None


def _strip_html(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _parse_pub_date(raw: str | None) -> datetime | None:
    if not raw or not raw.strip():
        return None
    try:
        dt = parsedate_to_datetime(raw.strip())
        return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    except (TypeError, ValueError):
        return None


def _extract_explicit_amount(text: str) -> tuple[float | None, str | None]:
    """Extract funding amount and currency ONLY when explicitly stated; never infer."""
    match = _AMOUNT_RE.search(text)
    if not match:
        return None, None
    try:
        base = float(match.group("num"))
    except ValueError:
        return None, None
    unit = (match.group("unit") or "").lower()
    if unit in {"billion", "bn", "b"}:
        amount = base * 1_000_000_000
    elif unit in {"million", "mn", "m"}:
        amount = base * 1_000_000
    elif unit in {"cr", "crore"}:
        amount = base * 10_000_000
    elif unit == "k":
        amount = base * 1_000
    else:
        amount = base
    currency = _CURRENCY_MAP.get(match.group("curr"), "USD")
    return amount, currency


def _extract_round_type(text: str) -> CompanyStage:
    lower = text.lower()
    for token, stage in _ROUND_PATTERNS:
        if token in lower:
            return stage
    return "unknown"


def _extract_company_name(title: str) -> str | None:
    """Extract leading startup name from funding headline, returning None if ambiguous."""
    cleaned = title.strip()
    if cleaned.lower().startswith("tech moves:"):
        return None
    for verb in (
        " raises ",
        " raised ",
        " secures ",
        " secured ",
        " closes ",
        " closed ",
        " lands ",
        " bags ",
        " seeking to raise ",
        " in talks to raise ",
    ):
        idx = cleaned.lower().find(verb)
        if idx > 1:
            candidate = cleaned[:idx].strip(" :-–—\"'‘’“”")
            if ":" in candidate:
                candidate = candidate.split(":")[-1].strip()
            # Strip trailing appositive like ", led by ..."
            if "," in candidate:
                candidate = candidate.split(",", 1)[0].strip()
            # Strip possessive prefix like "Former Alibaba exec’s Everful"
            for poss in ("’s ", "'s "):
                if poss in candidate:
                    candidate = candidate.split(poss, 1)[1].strip()
            if 2 <= len(candidate) <= 80 and len(candidate.split()) <= 6:
                return candidate
    return None


class RssFundingAdapter:
    """Adapter for legitimate public startup & funding RSS feeds."""

    def __init__(self, http_client: PoliteHttpClient) -> None:
        self.http = http_client

    def fetch_recent_funding_news(
        self,
        *,
        window_days: int = 30,
        max_items: int = 15,
    ) -> tuple[list[ParsedRssFundingItem], list[tuple[str, str]]]:
        """Fetch RSS feeds, filter by window_days, and return parsed funding items + per-feed errors."""
        cutoff = datetime.now(UTC) - timedelta(days=window_days)
        items: list[ParsedRssFundingItem] = []
        errors: list[tuple[str, str]] = []

        for source_id, source_name, feed_url in RSS_FEEDS:
            try:
                xml_text = self.http.get_text(feed_url)
                root = ET.fromstring(xml_text)
            except HttpSourceError as exc:
                errors.append((source_id, exc.detail))
                continue
            except ET.ParseError as exc:
                errors.append((source_id, f"Malformed RSS XML from {source_name}: {exc}"))
                continue

            for entry in root.findall(".//item"):
                title = (entry.findtext("title") or "").strip()
                link = (entry.findtext("link") or "").strip()
                desc = _strip_html(entry.findtext("description") or "")
                pub_dt = _parse_pub_date(entry.findtext("pubDate"))
                if not title or not link.startswith(("http://", "https://")):
                    continue
                if pub_dt is not None and pub_dt < cutoff:
                    continue

                combined = f"{title} {desc}"
                lower = combined.lower()
                is_intent = any(m in lower for m in _FUNDRAISING_INTENT_MARKERS)
                is_funding = is_intent or any(m in lower for m in _FUNDING_ACTION_MARKERS)
                if not is_funding:
                    continue

                company_name = _extract_company_name(title)
                if not company_name:
                    continue

                amount, currency = _extract_explicit_amount(combined)
                round_type = _extract_round_type(combined)
                funding_state = "fundraising_intent" if is_intent else "reported"

                items.append(
                    ParsedRssFundingItem(
                        source_id=source_id,
                        source_name=source_name,
                        company_name=company_name,
                        article_title=title,
                        article_url=link,
                        publication_date=pub_dt,
                        summary=desc[:400],
                        round_type=round_type,
                        funding_state=funding_state,
                        amount=amount,
                        currency=currency,
                    )
                )
                if len(items) >= max_items:
                    return items, errors

        return items, errors

    @staticmethod
    def to_discovered_startup(item: ParsedRssFundingItem) -> DiscoveredStartupDTO:
        now = datetime.now(UTC)
        domain = urlsplit(item.article_url).netloc.lower()
        ev = SourceEvidenceInput(
            source_url=item.article_url,  # type: ignore[arg-type]
            source_title=item.article_title[:500],
            source_domain=domain,
            source_type="news_article",
            publication_date=item.publication_date,
            retrieved_at=now,
            excerpt=item.summary or item.article_title,
            source_provider=item.source_id,
            verification_status="verified",
            data_origin="real",
        )
        return DiscoveredStartupDTO(
            name=item.company_name,
            official_website=None,
            external_id=f"{item.source_id}:{item.company_name.lower()}",
            description=item.summary or item.article_title,
            stage=item.round_type,
            data_origin="real",
            evidence=[ev],
        )

    @staticmethod
    def to_funding_event(item: ParsedRssFundingItem) -> FundingEventDTO:
        now = datetime.now(UTC)
        domain = urlsplit(item.article_url).netloc.lower()
        ev = SourceEvidenceInput(
            source_url=item.article_url,  # type: ignore[arg-type]
            source_title=item.article_title[:500],
            source_domain=domain,
            source_type="news_article",
            publication_date=item.publication_date,
            retrieved_at=now,
            excerpt=item.summary or item.article_title,
            source_provider=item.source_id,
            verification_status="verified",
            data_origin="real",
        )
        # Never treat article publication_date as announced_date unless explicitly separate
        return FundingEventDTO(
            round_type=item.round_type,
            funding_state=item.funding_state,
            amount=item.amount,
            currency=item.currency,
            announced_date=None,
            publication_date=item.publication_date,
            retrieved_at=now,
            original_claim=item.article_title,
            confirmed=item.funding_state != "fundraising_intent",
            data_origin="real",
            evidence=[ev],
        )
