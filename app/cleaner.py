"""Utilities for cleaning pasted link text."""

import re


# Matches lines like:
#   gemini 18m 0.6$, [May 5, 2026 at 10:09 AM]
#   anyusername, [May 5, 2026 at 10:09 AM]
#   some text [Jan 12, 2025 at 3:45 PM]
# Covers arbitrary usernames / labels followed by an optional comma and a
# bracketed date-time stamp, as well as standalone date lines.
_LABEL_DATE_RE = re.compile(
    r"^\s*[^\n\[]*?\[.*?\d{4}.*?\]\s*$",
    re.MULTILINE,
)

# Matches any URL starting with http:// or https://
_URL_RE = re.compile(r"https?://\S+")


def extract_and_clean(raw_text: str) -> list[str]:
    """Return a de-duplicated, ordered list of URLs from *raw_text*.

    All non-URL text (usernames, dates, blank lines, labels) is stripped.
    """
    urls: list[str] = _URL_RE.findall(raw_text)
    # Preserve insertion order while removing duplicates
    seen: set[str] = set()
    unique: list[str] = []
    for url in urls:
        url = url.strip()
        if url and url not in seen:
            seen.add(url)
            unique.append(url)
    return unique


def build_download_text(urls: list[str], spacing: int = 3) -> str:
    """Join *urls* with *spacing* newlines between each link."""
    separator = "\n" * spacing
    return separator.join(urls) + "\n"
