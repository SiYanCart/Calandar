#!/usr/bin/env python3
"""Optional helper to check and import newly announced future China statutory holidays.

Used by GitHub Actions on a periodic schedule: fetches NateScarlet/holiday-cn
JSON files for future years (e.g., 2028+) once published after State Council notices,
and merges them into data/china_holidays.json and data/china_observances.json
without modifying existing verified years.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"

HOLIDAY_CN_URL = "https://raw.githubusercontent.com/NateScarlet/holiday-cn/master/{year}.json"


def _fetch_year_json(year: int) -> Dict[str, Any] | None:
    url = HOLIDAY_CN_URL.format(year=year)
    req = urllib.request.Request(url, headers={"User-Agent": "SiYanCart-Calandar-Updater/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status != 200:
                return None
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return None


def _convert_holiday_cn_year(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Group flat NateScarlet/holiday-cn days into our structured holiday blocks."""
    days = payload.get("days", [])
    by_name: Dict[str, Dict[str, List[str]]] = {}
    for entry in days:
        name = entry["name"]
        date_str = entry["date"]
        is_off = bool(entry["isOffDay"])
        bucket = by_name.setdefault(name, {"rest": [], "work": []})
        if is_off:
            bucket["rest"].append(date_str)
        else:
            bucket["work"].append(date_str)

    holidays: List[Dict[str, Any]] = []
    for name, bucket in by_name.items():
        rest_sorted = sorted(bucket["rest"])
        work_sorted = sorted(bucket["work"])
        if not rest_sorted:
            continue
        holidays.append(
            {
                "name": name,
                "rest_start": rest_sorted[0],
                "rest_end": rest_sorted[-1],
                "main_days": {},
                "work_days": work_sorted,
                "note": f"自动同步自 holiday-cn（共放假{len(rest_sorted)}天"
                + (f"，调休补班{len(work_sorted)}天" if work_sorted else "")
                + "），请以国务院办公厅正式通知为准。",
            }
        )

    holidays.sort(key=lambda h: h["rest_start"])
    return {
        "source": f"国务院办公厅《关于{payload.get('year')}年部分节假日安排的通知》（同步自 holiday-cn）",
        "source_url": payload.get("papers", [""])[0] if payload.get("papers") else "",
        "holidays": holidays,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Check for newly published future China holiday schedules.")
    parser.add_argument(
        "--years",
        nargs="*",
        type=int,
        help="Specific future years to check (defaults to current_year+1 .. current_year+2).",
    )
    args = parser.parse_args()

    holidays_path = DATA_DIR / "china_holidays.json"
    observances_path = DATA_DIR / "china_observances.json"

    holidays_data = json.loads(holidays_path.read_text(encoding="utf-8"))
    observances_data = json.loads(observances_path.read_text(encoding="utf-8"))

    today_year = dt.date.today().year
    target_years = args.years or [today_year + 1, today_year + 2]

    changed = False
    for year in target_years:
        y_str = str(year)
        if y_str in holidays_data["years"]:
            print(f"[SKIP] {year} already exists in china_holidays.json")
            continue
        payload = _fetch_year_json(year)
        if not payload or not payload.get("days"):
            print(f"[INFO] {year} not yet published upstream")
            continue

        converted = _convert_holiday_cn_year(payload)
        if not converted["holidays"]:
            continue

        holidays_data["years"][y_str] = converted
        holidays_data["last_updated"] = dt.date.today().isoformat()
        if year not in observances_data["years"]:
            observances_data["years"].append(year)
            observances_data["years"].sort()
            observances_data["last_updated"] = dt.date.today().isoformat()
        changed = True
        print(f"[ADDED] Imported official holiday schedule for {year} ({len(converted['holidays'])} holidays)")

    if changed:
        holidays_path.write_text(json.dumps(holidays_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        observances_path.write_text(json.dumps(observances_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        print("[INFO] No new holiday years to import.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
