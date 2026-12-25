"""Automated validation tests for calendar accuracy and RFC 5545 compliance."""

from __future__ import annotations

import datetime as dt
import sys
import unittest
from pathlib import Path
from typing import Dict, List, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

CALENDARS_DIR = ROOT_DIR / "calendars"


def unfold_ics(raw_bytes: bytes) -> List[str]:
    """Verify CRLF, <=75 octet lines, UTF-8 validity, and return unfolded logical lines."""
    text = raw_bytes.decode("utf-8")
    assert "\r\n" in text, "ICS file must use CRLF line endings"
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

    def test_china_holidays_continuous_spans_and_main_days(self) -> None:
        _, events = parse_events(CALENDARS_DIR / "china-holidays.ics")

        rest_spans = [ev for ev in events if ev["SUMMARY"].endswith("(休)")]
        work_days = [ev for ev in events if ev["SUMMARY"].endswith("(班)")]
        festivals = [ev for ev in events if not ev["SUMMARY"].endswith(("(休)", "(班)"))]

        # 7 holidays per year * 2 years = 14 holiday spans
        self.assertEqual(len(rest_spans), 14)

        # Verify total rest days across continuous spans: 2026 = 33 days, 2027 = 29 days
        def span_days(ev: Dict[str, str]) -> int:
            s = dt.datetime.strptime(ev["DTSTART;VALUE=DATE"], "%Y%m%d").date()
            e = dt.datetime.strptime(ev["DTEND;VALUE=DATE"], "%Y%m%d").date()
            return (e - s).days

        days_2026 = sum(span_days(ev) for ev in rest_spans if ev["DTSTART;VALUE=DATE"].startswith("2026"))
        days_2027 = sum(span_days(ev) for ev in rest_spans if ev["DTSTART;VALUE=DATE"].startswith("2027"))
        self.assertEqual(days_2026, 33)
        self.assertEqual(days_2027, 29)

        # Every rest span has Apple WORK-HOLIDAY tag; every workday has ALTERNATE-WORKDAY tag
        for ev in rest_spans:
            self.assertEqual(ev.get("X-APPLE-SPECIAL-DAY"), "WORK-HOLIDAY")
        for ev in work_days:
            self.assertEqual(ev.get("X-APPLE-SPECIAL-DAY"), "ALTERNATE-WORKDAY")

        # Verify exact continuous Spring Festival bars
        span_map = {(ev["DTSTART;VALUE=DATE"], ev["DTEND;VALUE=DATE"]): ev["SUMMARY"] for ev in rest_spans}
        self.assertEqual(span_map[("20260215", "20260224")], "春节(休)")
        self.assertEqual(span_map[("20270205", "20270214")], "春节(休)")
        self.assertEqual(span_map[("20270609", "20270610")], "端午节(休)")
        self.assertEqual(span_map[("20270915", "20270916")], "中秋节(休)")

        # Verify individual festival days are marked separately on multi-day holidays
        fest_map = {(ev["DTSTART;VALUE=DATE"], ev["SUMMARY"]) for ev in festivals}
        self.assertIn(("20260101", "元旦"), fest_map)
        self.assertIn(("20260216", "除夕"), fest_map)
        self.assertIn(("20260217", "春节"), fest_map)
        self.assertIn(("20260405", "清明节"), fest_map)
        self.assertIn(("20261001", "国庆节"), fest_map)
        self.assertIn(("20270205", "除夕"), fest_map)
        self.assertIn(("20270206", "春节"), fest_map)

        # Verify swapped workdays
        work_2026 = sorted(ev["DTSTART;VALUE=DATE"] for ev in work_days if ev["DTSTART;VALUE=DATE"].startswith("2026"))
        work_2027 = sorted(ev["DTSTART;VALUE=DATE"] for ev in work_days if ev["DTSTART;VALUE=DATE"].startswith("2027"))
        self.assertEqual(work_2026, ["20260104", "20260214", "20260228", "20260509", "20260920", "20261010"])
        self.assertEqual(work_2027, ["20270131", "20270214", "20270508", "20270926", "20271009"])

    def test_china_observances_deduplicated_against_apple_builtin(self) -> None:
        _, events = parse_events(CALENDARS_DIR / "china-observances.ics")

        forbidden_prefixes = ("节气·", "传统·", "数九·", "三伏·", "农历·", "休·", "班·")
        apple_builtin_items = {
            # 24 solar terms
            "小寒", "大寒", "立春", "雨水", "惊蛰", "春分", "清明", "谷雨",
            "立夏", "小满", "芒种", "夏至", "小暑", "大暑", "立秋", "处暑",
            "白露", "秋分", "寒露", "霜降", "立冬", "小雪", "大雪", "冬至",
            # 8 Gregorian + 9 lunar festivals in Apple's cn_zh.ics + overlapping lunar phase names
            "元旦", "妇女节", "劳动节", "青年节", "儿童节", "建党节", "建军节", "国庆节",
            "除夕", "春节", "正月初一", "正月初二", "正月初三", "正月十五",
            "元宵节", "端午节", "七夕节", "中秋节", "八月十五", "重阳节",
        }
        for ev in events:
            for prefix in forbidden_prefixes:
                self.assertFalse(
                    ev["SUMMARY"].startswith(prefix),
                    f"Unexpected prefix {prefix!r} in {ev['SUMMARY']!r}",
                )
            self.assertNotIn(
                ev["SUMMARY"],
                apple_builtin_items,
                f"Overlaps with Apple built-in cn_zh.ics: {ev['SUMMARY']!r}",
            )

        summary_by_date: Dict[str, List[str]] = {}
        for ev in events:
            summary_by_date.setdefault(ev["DTSTART;VALUE=DATE"], []).append(ev["SUMMARY"])

        # Complementary traditional festivals, Sanfu, Shujiu, and domestic observances remain present
        self.assertIn("腊八节", summary_by_date["20260126"])
        self.assertIn("北方小年", summary_by_date["20260210"])
        self.assertIn("南方小年", summary_by_date["20270131"])
        self.assertIn("龙抬头", summary_by_date["20260320"])
        self.assertIn("寒食节", summary_by_date["20260404"])
        self.assertIn("中元节", summary_by_date["20260827"])
        self.assertIn("初伏", summary_by_date["20260715"])
        self.assertIn("初伏", summary_by_date["20270720"])
        self.assertIn("七九", summary_by_date["20270214"])
        self.assertIn("教师节", summary_by_date["20260910"])
        self.assertIn("国家公祭日", summary_by_date["20271213"])

    def test_international_holidays_key_dates(self) -> None:
        _, events = parse_events(CALENDARS_DIR / "international-holidays.ics")
        # Curated famous holidays only (keep compact & high-signal)
        self.assertLessEqual(len(events), 90)
        summary_by_date: Dict[str, List[str]] = {}
        for ev in events:
            summary_by_date.setdefault(ev["DTSTART;VALUE=DATE"], []).append(ev["SUMMARY"])

        self.assertIn("情人节", summary_by_date["20260214"])
        self.assertIn("情人节", summary_by_date["20270214"])
        self.assertIn("复活节", summary_by_date["20260405"])
        self.assertIn("复活节", summary_by_date["20270328"])
        self.assertIn("独立日(美)", summary_by_date["20260704"])
        self.assertIn("法国国庆日(法)", summary_by_date["20260714"])
        self.assertIn("德国统一日(德)", summary_by_date["20261003"])
        self.assertIn("万圣节", summary_by_date["20261031"])
        self.assertIn("感恩节(美)", summary_by_date["20261126"])
        self.assertIn("感恩节(美)", summary_by_date["20271125"])
        self.assertIn("圣诞节", summary_by_date["20261225"])
        self.assertIn("圣诞节", summary_by_date["20271225"])
        self.assertIn("排灯节", summary_by_date["20261108"])
        self.assertIn("排灯节", summary_by_date["20271028"])

    def test_ynu_calendar_2026_2027_official(self) -> None:
        _, events = parse_events(CALENDARS_DIR / "ynu-calendar.ics")
        summary_by_date: Dict[str, List[str]] = {}
        for ev in events:
            summary_by_date.setdefault(ev["DTSTART;VALUE=DATE"], []).append(ev["SUMMARY"])

        # Long multi-week final exam banners must be excluded
        for ev in events:
            self.assertNotIn("期末考试周", ev["SUMMARY"])

        week_events = [
            ev
            for ev in events
            if "第" in ev["SUMMARY"] and "周" in ev["SUMMARY"]
        ]
        self.assertEqual(len(week_events), 60)

        self.assertIn("云大·26秋第1周", summary_by_date["20260831"])
        self.assertIn("云大·26级本科新生军训", summary_by_date["20260831"])
        self.assertIn("云大·运动会暨秋季校园超越赛", summary_by_date["20261029"])
        self.assertIn("云大·26秋第19周（期末考）", summary_by_date["20270104"])
        self.assertIn("云大·寒假开始", summary_by_date["20270118"])
        self.assertIn("云大·27春第1周", summary_by_date["20270222"])
        self.assertIn("云大·春季校园超越赛", summary_by_date["20270416"])
        self.assertIn("云大·27春第19周（期末考）", summary_by_date["20270628"])
        self.assertIn("云大·暑假开始", summary_by_date["20270712"])


if __name__ == "__main__":
    unittest.main()
