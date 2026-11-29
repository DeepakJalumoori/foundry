from dataclasses import dataclass, field
from datetime import UTC, datetime
import html
import re
from urllib.parse import urljoin, urlsplit

from app.providers.http_client import HttpSourceError, PoliteHttpClient
from app.providers.real.job_boards import detect_ats_tokens
from app.schemas.m4 import SourceEvidenceInput

_META_DESC_RE = re.compile(
    r'<meta[^>]+(?:name=["\']description["\']|property=["\']og:description["\'])[^>]+content=["\']([^"\']+)["\']',
    re.IGNORECASE,
)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_MAILTO_RE = re.compile(r"mailto:([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", re.IGNORECASE)
_PLAIN_EMAIL_RE = re.compile(r"\b([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b")

# Match "Name - Role" (with spaces around hyphen so Co-founder is never split) or "Name Co-founder/Founder"
_FOUNDER_SEPARATED_RE = re.compile(
    r"(?P<name>[A-Z][a-z]+(?:\s+[A-Z][a-z'-]+){1,2})\s*(?:[,–—|•·:]|\s-\s)\s*(?P<role>(?i:co-?founder|cofounder|founder|chief\s+executive\s+officer|chief\s+technology\s+officer|ceo|cto)\b[^\n.;]{0,60})"
)
_FOUNDER_ADJACENT_RE = re.compile(
    r"(?P<name>[A-Z][a-z]+(?:\s+[A-Z][a-z'-]+){1,2})\s+(?P<role>(?i:co-?founder|cofounder|founder)\b[^\n.;]{0,60})"
)
_STANDALONE_NAME_RE = re.compile(r"^[A-Z][a-z]+(?:\s+[A-Z][a-z'-]+){1,2}$")
_STANDALONE_ROLE_RE = re.compile(
    r"^(?i:co-?founder|cofounder|founder|chief\s+executive\s+officer|chief\s+technology\s+officer)\b[^\n.;]{0,50}$"
)

GENERIC_COMPANY_EMAIL_PREFIXES: frozenset[str] = frozenset(
    {
        "support",
        "info",
        "hello",
        "contact",
        "sales",
        "careers",
        "team",
        "press",
        "help",
        "admin",
        "hr",
        "jobs",
        "billing",
        "legal",
        "privacy",
        "security",
        "noreply",
        "no-reply",
        "office",
        "enquiries",
        "inquiries",
        "feedback",
        "media",
    }
)

_NON_PERSON_TOKENS: frozenset[str] = frozenset(
    {
        "about",
        "also",
        "and",
        "careers",
        "co",
        "company",
        "contact",
        "for",
        "from",
        "get",
        "help",
        "home",
        "inc",
        "join",
        "learn",
        "llc",
        "ltd",
        "meet",
        "more",
        "new",
        "our",
        "read",
        "roorkee",
        "see",
        "startup",
        "support",
        "team",
        "the",
        "view",
        "with",
    }
)


def is_generic_company_email(email: str) -> bool:
    """Return True when an email address is a generic company/role mailbox."""
    local_part = email.strip().lower().split("@", 1)[0]
    return local_part in GENERIC_COMPANY_EMAIL_PREFIXES


def _is_plausible_person_name(name: str) -> bool:
    parts = [p.strip(".,- ") for p in name.split() if p.strip()]
    if not (2 <= len(parts) <= 3):
        return False
    for part in parts:
        if len(part) < 2 or part.lower() in _NON_PERSON_TOKENS:
            return False
    return True


@dataclass(frozen=True, slots=True)
class OfficialSiteSnapshot:
    website_url: str
    domain: str
    title: str | None = None
    description: str | None = None
    ats_tokens: dict[str, str] = field(default_factory=dict)
    careers_url: str | None = None
    founders: list[tuple[str, str, str]] = field(default_factory=list)  # (name, role, source_url)
    company_contact_emails: list[str] = field(default_factory=list)
    founder_emails: dict[str, str] = field(default_factory=dict)  # lower(name) -> email
    evidence: list[SourceEvidenceInput] = field(default_factory=list)


def _clean_text(raw: str) -> str:
    text = re.sub(r"<head[^>]*>.*?</head>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<script[^>]*>.*?</script>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"</?(?:p|div|li|br|h[1-6]|tr)[^>]*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    lines = [re.sub(r"[ \t]+", " ", html.unescape(line)).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


class OfficialSiteAdapter:
    """Polite public HTML inspector for official company websites (/ , /about, /team, /careers)."""

    source_id = "official_website"

    def __init__(self, http_client: PoliteHttpClient) -> None:
        self.http = http_client

    def inspect_company_site(self, website_url: str) -> OfficialSiteSnapshot:
        """Fetch official homepage and public team/careers pages; never guesses or misattributes emails."""
        parsed = urlsplit(website_url.strip())
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        domain = parsed.netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]

        now = datetime.now(UTC)
        title: str | None = None
        description: str | None = None
        ats_tokens: dict[str, str] = {}
        careers_url: str | None = None
        founders: list[tuple[str, str, str]] = []
        company_emails: list[str] = []
        founder_emails: dict[str, str] = {}
        evidence: list[SourceEvidenceInput] = []

        pages_to_check = [website_url]
        for suffix in ("/about", "/team", "/careers"):
            pages_to_check.append(urljoin(base_url, suffix))

        for idx, page_url in enumerate(pages_to_check):
            try:
                raw_html = self.http.get_text(page_url)
            except HttpSourceError:
                if idx == 0:
                    raise
                continue

            if idx == 0:
                if m := _TITLE_RE.search(raw_html):
                    title = html.unescape(m.group(1)).strip()[:200]
                if m := _META_DESC_RE.search(raw_html):
                    description = html.unescape(m.group(1)).strip()[:500]
                evidence.append(
                    SourceEvidenceInput(
                        source_url=page_url,  # type: ignore[arg-type]
                        source_title=title or f"{domain} — Official Website",
                        source_domain=domain,
                        source_type="official_website",
                        retrieved_at=now,
                        excerpt=description or _clean_text(raw_html)[:400],
                        source_provider=self.source_id,
                        verification_status="verified",
                        data_origin="real",
                    )
                )

            ats_tokens.update(detect_ats_tokens(raw_html))
            if "/careers" in page_url and len(raw_html) > 200:
                careers_url = page_url

            # Collect official-domain emails and classify generic company mailboxes separately
            page_personal_emails: list[str] = []
            for email_match in [*_MAILTO_RE.findall(raw_html), *_PLAIN_EMAIL_RE.findall(raw_html)]:
                em = email_match.strip().lower()
                if not em.endswith(f"@{domain}"):
                    continue
                if is_generic_company_email(em):
                    if em not in company_emails:
                        company_emails.append(em)
                elif em not in page_personal_emails:
                    page_personal_emails.append(em)

            plain = _clean_text(raw_html)
            lines = plain.splitlines()
            for idx_line, line in enumerate(lines):
                matched_on_line: list[tuple[str, str]] = []
                for pattern in (_FOUNDER_SEPARATED_RE, _FOUNDER_ADJACENT_RE):
                    for fm in pattern.finditer(line):
                        name = fm.group("name").strip()
                        role = fm.group("role").strip(" ,.-")
                        if not _is_plausible_person_name(name):
                            continue
                        if all(existing.lower() != name.lower() for existing, _, _ in founders):
                            founders.append((name, role, page_url))
                            matched_on_line.append((name, line))

                # Also handle two-line founder cards: e.g. <h3>Krrish Dholakia</h3>\n<p>Co-founder and CEO</p>
                if (
                    idx_line + 1 < len(lines)
                    and _STANDALONE_NAME_RE.match(line)
                    and _STANDALONE_ROLE_RE.match(lines[idx_line + 1])
                    and _is_plausible_person_name(line)
                ):
                    name = line.strip()
                    role = lines[idx_line + 1].strip(" ,.-")
                    if all(existing.lower() != name.lower() for existing, _, _ in founders):
                        founders.append((name, role, page_url))
                        matched_on_line.append((name, f"{line} {lines[idx_line + 1]}"))

                # Attribute a non-generic email ONLY when explicitly on the same line or local-part matches founder name
                for name, src_line in matched_on_line:
                    name_tokens = [t.lower() for t in name.split() if len(t) >= 3]
                    for em in page_personal_emails:
                        local_part = em.split("@", 1)[0]
                        if em in src_line.lower() or any(tok in local_part for tok in name_tokens):
                            founder_emails[name.lower()] = em
                            break

        return OfficialSiteSnapshot(
            website_url=website_url,
            domain=domain,
            title=title,
            description=description,
            ats_tokens=ats_tokens,
            careers_url=careers_url,
            founders=founders[:6],
            company_contact_emails=company_emails[:5],
            founder_emails=founder_emails,
            evidence=evidence,
        )
