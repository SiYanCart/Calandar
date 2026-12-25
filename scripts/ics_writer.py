"""RFC 5545 & Apple iOS Calendar compliant iCalendar (.ics) generator.

Guarantees:
- CRLF (\\r\\n) line endings per RFC 5545 §3.1
- UTF-8 safe line folding at <= 75 octets (never splits multi-byte characters)
- Proper TEXT escaping (\\, ;, ,, newline)
- Deterministic UIDs so iPhone subscriptions update in place without duplicates
- Apple Calendar metadata (X-WR-CALNAME, X-WR-CALDESC, X-APPLE-CALENDAR-COLOR,
  X-PUBLISHED-TTL, REFRESH-INTERVAL)
"""

from __future__ import annotations

import datetime as dt
import hashlib
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class CalendarEvent:
    uid_key: str
    summary: str
    start_date: dt.date
    end_date_inclusive: dt.date
    description: str = ""
    categories: Tuple[str, ...] = ()
    location: str = ""
    extra_props: Tuple[Tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if self.end_date_inclusive < self.start_date:
            raise ValueError(
                f"Event {self.uid_key}: end_date {self.end_date_inclusive} < start_date {self.start_date}"
            )


@dataclass(frozen=True)
class CalendarMetadata:
    cal_id: str
    name: str
    description: str
    color: str
    timezone: str = "Asia/Shanghai"
    refresh_interval: str = "P1D"
    prodid: str = "-//SiYanCart//iPhone Calendar Suite//ZH"
    domain: str = "siyancart.github.io"
    dtstamp_utc: str = "20261225T000000Z"


def escape_ics_text(value: str) -> str:
    """Escape RFC 5545 TEXT field characters."""
    text = value.replace("\\", "\\\\")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\n", "\\n")
    text = text.replace(";", "\\;")
    text = text.replace(",", "\\,")
    return text


def fold_ics_line(line: str, max_octets: int = 75) -> str:
    """Fold a single logical content line to <= max_octets UTF-8 bytes using CRLF + SPACE."""
    raw = line.encode("utf-8")
    if len(raw) <= max_octets:
        return line

    chunks: List[str] = []
    current = ""
    current_bytes = 0
    limit = max_octets

    for ch in line:
        ch_bytes = len(ch.encode("utf-8"))
        if current_bytes + ch_bytes > limit:
            chunks.append(current)
            current = " " + ch
            current_bytes = 1 + ch_bytes
        else:
            current += ch
            current_bytes += ch_bytes

    if current:
        chunks.append(current)
    return "\r\n".join(chunks)


def make_stable_uid(cal_id: str, uid_key: str, domain: str) -> str:
    """Create a deterministic, ASCII-safe RFC 5545 UID."""
    digest = hashlib.sha1(f"{cal_id}:{uid_key}".encode("utf-8")).hexdigest()[:16]
    safe_prefix = "".join(c if c.isalnum() or c in "-_" else "-" for c in cal_id.lower())
    return f"{safe_prefix}-{digest}@{domain}"


def render_ics(meta: CalendarMetadata, events: Iterable[CalendarEvent]) -> str:
    """Render CalendarMetadata and CalendarEvents into an RFC 5545 ICS string (CRLF)."""
    lines: List[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{meta.prodid}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape_ics_text(meta.name)}",
        f"X-WR-CALDESC:{escape_ics_text(meta.description)}",
        f"X-WR-TIMEZONE:{meta.timezone}",
        f"X-APPLE-CALENDAR-COLOR:{meta.color}",
        f"X-PUBLISHED-TTL:{meta.refresh_interval}",
        f"REFRESH-INTERVAL;VALUE=DURATION:{meta.refresh_interval}",
    ]

    sorted_events = sorted(
        events,
        key=lambda e: (e.start_date, -((e.end_date_inclusive - e.start_date).days), e.summary, e.uid_key),
    )

    seen_uids = set()
    for ev in sorted_events:
        uid = make_stable_uid(meta.cal_id, ev.uid_key, meta.domain)
        if uid in seen_uids:
            raise ValueError(f"Duplicate UID generated for {ev.uid_key}: {uid}")
        seen_uids.add(uid)

        dtstart = ev.start_date.strftime("%Y%m%d")
        dtend = (ev.end_date_inclusive + dt.timedelta(days=1)).strftime("%Y%m%d")

        lines.append("BEGIN:VEVENT")
        lines.append(f"UID:{uid}")
        lines.append(f"DTSTAMP:{meta.dtstamp_utc}")
        lines.append(f"DTSTART;VALUE=DATE:{dtstart}")
        lines.append(f"DTEND;VALUE=DATE:{dtend}")
        lines.append(f"SUMMARY:{escape_ics_text(ev.summary)}")
        if ev.description:
            lines.append(f"DESCRIPTION:{escape_ics_text(ev.description)}")
        if ev.location:
            lines.append(f"LOCATION:{escape_ics_text(ev.location)}")
        if ev.categories:
            escaped_cats = ",".join(escape_ics_text(c) for c in ev.categories)
            lines.append(f"CATEGORIES:{escaped_cats}")
        for prop_name, prop_val in ev.extra_props:
            lines.append(f"{prop_name}:{prop_val}")
        lines.append("TRANSP:TRANSPARENT")
        lines.append("STATUS:CONFIRMED")
        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")

    folded = [fold_ics_line(line) for line in lines]
    return "\r\n".join(folded) + "\r\n"
