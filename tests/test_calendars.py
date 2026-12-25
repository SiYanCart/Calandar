"""Automated validation tests for calendar accuracy and RFC 5545 compliance."""

from __future__ import annotations

import datetime as dt
import re
import sys
import unittest
from pathlib import Path
from typing import Dict, List, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from scripts.astronomy import compute_sanfu_for_year, get_solar_terms_for_year  # noqa: E402
from scripts.chinese_lunar import lunar_to_solar, solar_to_lunar  # noqa: E402

CALENDARS_DIR = ROOT_DIR / "calendars"


def unfold_ics(raw_bytes: bytes) -> List[str]:
    """Verify CRLF, <=75 octet lines, UTF-8 validity, and return unfolded logical lines."""
    text = raw_bytes.decode("utf-8")
    assert "\r\n" in text, "ICS file must use CRLF line endings"
    # Ensure no bare LF without preceding CR
    stripped = text.replace("\r\n", "")
    assert "\n" not in stripped and "\r" not in stripped, "ICS file contains bare CR or LF"

    physical_lines = text.split("\r\n")
    assert physical_lines[-1] == "", "ICS file must end with CRLF"
    physical_lines = physical_lines[:-1]

    for idx, pline in enumerate(physical_lines, start=1):
        octets = len(pline.encode("utf-8"))
        assert octets <= 75, f"Line {idx} exceeds 75 UTF-8 octets ({octets}): {pline!r}"

    unfolded: List[str] = []
    for pline in physical_lines:
        if pline.startswith((" ", "\t")):
            assert unfolded, "Continuation line without preceding line"
            unfolded[-1] += pline[1:]
        else:
            unfolded.append(pline)
    return unfolded


def parse_events(ics_path: Path) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    lines = unfold_ics(ics_path.read_bytes())
    assert lines[0] == "BEGIN:VCALENDAR"
    assert lines[-1] == "END:VCALENDAR"

    header: Dict[str, str] = {}
    events: List[Dict[str, str]] = []
    current: Dict[str, str] | None = None

    for line in lines[1:-1]:
        if line == "BEGIN:VEVENT":
            assert current is None, "Nested VEVENT"
            current = {}
            continue
        if line == "END:VEVENT":
            assert current is not None, "Unmatched END:VEVENT"
            events.append(current)
            current = None
            continue
        key, sep, val = line.partition(":")
        assert sep == ":", f"Malformed ICS line: {line!r}"
        if current is None:
            header[key] = val
        else:
            current[key] = val

    assert current is None, "Unclosed VEVENT"
    return header, events


class TestGeneratedCalendars(unittest.TestCase):
    def test_all_four_ics_rfc5545_compliance(self) -> None:
        expected_files = [
            "china-holidays.ics",
            "china-observances.ics",
            "international-holidays.ics",
            "ynu-calendar.ics",
        ]
        for fname in expected_files:
            path = CALENDARS_DIR / fname
            self.assertTrue(path.exists(), f"Missing {fname}")
            header, events = parse_events(path)
            self.assertEqual(header.get("VERSION"), "2.0")
            self.assertEqual(header.get("CALSCALE"), "GREGORIAN")
            self.assertEqual(header.get("METHOD"), "PUBLISH")
            self.assertIn("X-WR-CALNAME", header)
            self.assertIn("X-APPLE-CALENDAR-COLOR", header)
            self.assertGreater(len(events), 20, f"Too few events in {fname}")

            uids = set()
            for ev in events:
                uid = ev.get("UID", "")
                self.assertTrue(uid, f"Missing UID in {fname}")
                self.assertNotIn(uid, uids, f"Duplicate UID {uid} in {fname}")
                uids.add(uid)

                start_s = ev.get("DTSTART;VALUE=DATE", "")
                end_s = ev.get("DTEND;VALUE=DATE", "")
                self.assertRegex(start_s, r"^\d{8}$")
                self.assertRegex(end_s, r"^\d{8}$")
                d_start = dt.datetime.strptime(start_s, "%Y%m%d").date()
                d_end = dt.datetime.strptime(end_s, "%Y%m%d").date()
                self.assertGreater(d_end, d_start, f"DTEND must be > DTSTART for {ev}")
                self.assertEqual(ev.get("TRANSP"), "TRANSPARENT")

    def test_china_holidays_2026_2027_exact(self) -> None:
        _, events = parse_events(CALENDARS_DIR / "china-holidays.ics")
        by_date = {ev["DTSTART;VALUE=DATE"]: ev["SUMMARY"] for ev in events}

        # 2026 verified official counts: 3+9+3+5+3+3+7 = 33 rest days; 1+2+1+2 = 6 work days
        rest_2026 = [d for d, s in by_date.items() if d.startswith("2026") and s.startswith("休·")]
        work_2026 = [d for d, s in by_date.items() if d.startswith("2026") and s.startswith("班·")]
        self.assertEqual(len(rest_2026), 33)
        self.assertEqual(
            sorted(work_2026),
            ["20260104", "20260214", "20260228", "20260509", "20260920", "20261010"],
        )
        self.assertEqual(by_date["20260216"], "休·除夕")
        self.assertEqual(by_date["20260217"], "休·春节（初一）")

        # 2027 verified official counts: 3+9+3+5+1+1+7 = 29 rest days; 2+1+2 = 5 work days
        rest_2027 = [d for d, s in by_date.items() if d.startswith("2027") and s.startswith("休·")]
        work_2027 = [d for d, s in by_date.items() if d.startswith("2027") and s.startswith("班·")]
        self.assertEqual(len(rest_2027), 29)
        self.assertEqual(
            sorted(work_2027),
            ["20270131", "20270214", "20270508", "20270926", "20271009"],
        )
        self.assertEqual(by_date["20270205"], "休·除夕")
        self.assertEqual(by_date["20270206"], "休·春节（初一）")
        self.assertEqual(by_date["20270609"], "休·端午节")
        self.assertEqual(by_date["20270915"], "休·中秋节")

    def test_china_observances_solar_terms_and_sanfu(self) -> None:
        _, events = parse_events(CALENDARS_DIR / "china-observances.ics")
        solar_terms = [ev for ev in events if ev["SUMMARY"].startswith("节气·")]
        self.assertEqual(len(solar_terms), 48)

        summary_by_date: Dict[str, List[str]] = {}
        for ev in events:
            summary_by_date.setdefault(ev["DTSTART;VALUE=DATE"], []).append(ev["SUMMARY"])

        self.assertIn("节气·立春", summary_by_date["20260204"])
        self.assertIn("节气·冬至", summary_by_date["20261222"])
        self.assertIn("节气·立春", summary_by_date["20270204"])
        self.assertIn("节气·春分", summary_by_date["20270321"])
        self.assertIn("传统·元宵节", summary_by_date["20260303"])
        self.assertIn("传统·元宵节", summary_by_date["20270220"])
        self.assertIn("传统·七夕节", summary_by_date["20260819"])
        self.assertIn("传统·重阳节", summary_by_date["20261018"])
        self.assertIn("传统·重阳节", summary_by_date["20271008"])
        self.assertIn("三伏·入伏（初伏）", summary_by_date["20260715"])
        self.assertIn("三伏·入伏（初伏）", summary_by_date["20270720"])

    def test_international_holidays_key_dates(self) -> None:
        _, events = parse_events(CALENDARS_DIR / "international-holidays.ics")
        summary_by_date: Dict[str, List[str]] = {}
        for ev in events:
            summary_by_date.setdefault(ev["DTSTART;VALUE=DATE"], []).append(ev["SUMMARY"])

        # Grouped multi-region New Year & Christmas
        self.assertTrue(any("元旦" in s for s in summary_by_date["20260101"]))
        self.assertTrue(any("圣诞节" in s for s in summary_by_date["20261225"]))
        self.assertTrue(any("圣诞节" in s for s in summary_by_date["20271225"]))
        # Japan Silver Week Citizens' Holiday 2026-09-22
        self.assertTrue(any("国民休日" in s for s in summary_by_date["20260922"]))
        # US Thanksgiving 2026-11-26 & 2027-11-25
        self.assertTrue(any("美国感恩节" in s for s in summary_by_date["20261126"]))
        self.assertTrue(any("美国感恩节" in s for s in summary_by_date["20271125"]))
        # Singapore Deepavali
        self.assertTrue(any("屠妖节" in s for s in summary_by_date["20261108"]))
        self.assertTrue(any("屠妖节" in s for s in summary_by_date["20271028"]))

    def test_ynu_calendar_2026_2027_official(self) -> None:
        _, events = parse_events(CALENDARS_DIR / "ynu-calendar.ics")
        summary_by_date: Dict[str, List[str]] = {}
        for ev in events:
            summary_by_date.setdefault(ev["DTSTART;VALUE=DATE"], []).append(ev["SUMMARY"])

        # 3 semesters * 20 teaching weeks = 60 week markers
        week_events = [ev for ev in events if "第" in ev["SUMMARY"] and "周" in ev["SUMMARY"] and "期末考试周" not in ev["SUMMARY"]]
        self.assertEqual(len(week_events), 60)

        # Official 2026-2027 Fall & Spring checkpoints
        self.assertIn("云大·26秋第1周", summary_by_date["20260831"])
        self.assertIn("云大·26级本科新生军训", summary_by_date["20260831"])
        self.assertIn("云大·运动会暨秋季校园超越赛", summary_by_date["20261029"])
        self.assertIn("云大·寒假开始", summary_by_date["20270118"])
        self.assertIn("云大·27春第1周", summary_by_date["20270222"])
        self.assertIn("云大·春季校园超越赛", summary_by_date["20270416"])
        self.assertIn("云大·暑假开始", summary_by_date["20270712"])


if __name__ == "__main__":
    unittest.main()
