#!/usr/bin/env python3
"""Generate four iOS-compatible .ics calendars and GitHub Pages index from data/*.json."""

from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
from collections import OrderedDict
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from scripts.astronomy import (  # noqa: E402
    compute_sanfu_for_year,
    compute_shujiu_for_year,
    day_ganzhi_name,
    get_solar_terms_for_year,
)
from scripts.chinese_lunar import (  # noqa: E402
    get_shuo_wang_for_gregorian_year,
    get_traditional_festivals_for_year,
    solar_to_lunar,
)
from scripts.ics_writer import CalendarEvent, CalendarMetadata, render_ics  # noqa: E402

DATA_DIR = ROOT_DIR / "data"
CALENDARS_DIR = ROOT_DIR / "calendars"
DOCS_DIR = ROOT_DIR / "docs"
DOCS_CALENDARS_DIR = DOCS_DIR / "calendars"

REPO_OWNER = "SiYanCart"
REPO_NAME = "Calandar"
REPO_BRANCH = "main"


def _parse_date(value: str) -> dt.date:
    return dt.date.fromisoformat(value)


def _load_json(filename: str) -> Dict[str, Any]:
    with (DATA_DIR / filename).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _dtstamp_from_last_updated(last_updated: str) -> str:
    d = _parse_date(last_updated)
    return d.strftime("%Y%m%dT000000Z")


def _nth_weekday_of_month(year: int, month: int, weekday: int, nth: int) -> dt.date:
    """Return the n-th occurrence of `weekday` (Mon=0..Sun=6) in (year, month)."""
    first = dt.date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + dt.timedelta(days=offset + (nth - 1) * 7)


def build_china_holidays() -> Tuple[CalendarMetadata, List[CalendarEvent], Dict[str, Any]]:
    data = _load_json("china_holidays.json")
    cal = data["calendar"]
    meta = CalendarMetadata(
        cal_id=cal["id"],
        name=cal["name"],
        description=cal["description"],
        color=cal["color"],
        dtstamp_utc=_dtstamp_from_last_updated(data["last_updated"]),
    )

    events: List[CalendarEvent] = []
    years_sorted = sorted(data["years"].keys())
    total_rest_days = 0
    rest_blocks = 0
    festival_days = 0
    work_days_count = 0

    for year_str in years_sorted:
        year_cfg = data["years"][year_str]
        source = year_cfg.get("source", "国务院办公厅节假日安排通知")
        for item in year_cfg["holidays"]:
            name = item["name"]
            start = _parse_date(item["rest_start"])
            end = _parse_date(item["rest_end"])
            total_days = (end - start).days + 1
            total_rest_days += total_days
            main_days: Dict[str, str] = item.get("main_days", {})
            note = item.get("note", "")

            # 1. Continuous holiday span bar: e.g. "春节(休)" spanning Feb 15–23
            rest_desc_lines = [
                f"{year_str}年{name}法定放假安排（{start.isoformat()} 至 {end.isoformat()}，共{total_days}天）",
            ]
            if note:
                rest_desc_lines.append(note)
            rest_desc_lines.append(f"依据：{source}")

            events.append(
                CalendarEvent(
                    uid_key=f"rest-span-{year_str}-{start.isoformat()}-{name}",
                    summary=f"{name}(休)",
                    start_date=start,
                    end_date_inclusive=end,
                    description="\n".join(rest_desc_lines),
                    categories=("法定节假日", "休"),
                    extra_props=(("X-APPLE-SPECIAL-DAY", "WORK-HOLIDAY"),),
                )
            )
            rest_blocks += 1

            # 2. Individual single-day festival markers on the actual festival date(s)
            # For 1-day holidays where the single rest day IS the sole main day, skip duplicating the same title.
            for main_iso, main_name in sorted(main_days.items()):
                mdate = _parse_date(main_iso)
                if total_days == 1 and mdate == start and main_name == name:
                    continue
                m_lunar = solar_to_lunar(mdate)
                f_desc_lines = [
                    f"{year_str}年{main_name}（农历{m_lunar.full_name}）",
                ]
                if note:
                    f_desc_lines.append(f"放假安排：{note}")
                f_desc_lines.append(f"依据：{source}")

                events.append(
                    CalendarEvent(
                        uid_key=f"festival-{main_iso}-{main_name}",
                        summary=main_name,
                        start_date=mdate,
                        end_date_inclusive=mdate,
                        description="\n".join(f_desc_lines),
                        categories=("法定节假日", "节日"),
                    )
                )
                festival_days += 1

            # 3. Swapped workdays: e.g. "春节(班)"
            for work_iso in item.get("work_days", []):
                wdate = _parse_date(work_iso)
                desc_lines = [
                    f"{year_str}年{name}调休补班（正常上班日）",
                ]
                if note:
                    desc_lines.append(note)
                desc_lines.append(f"依据：{source}")

                events.append(
                    CalendarEvent(
                        uid_key=f"work-{work_iso}-{name}",
                        summary=f"{name}(班)",
                        start_date=wdate,
                        end_date_inclusive=wdate,
                        description="\n".join(desc_lines),
                        categories=("调休补班", "班"),
                        extra_props=(("X-APPLE-SPECIAL-DAY", "ALTERNATE-WORKDAY"),),
                    )
                )
                work_days_count += 1

    stats = {
        "years": years_sorted,
        "rest_blocks": rest_blocks,
        "rest_days": total_rest_days,
        "festival_days": festival_days,
        "work_days": work_days_count,
        "total_events": len(events),
    }
    return meta, events, stats


def build_china_observances() -> Tuple[CalendarMetadata, List[CalendarEvent], Dict[str, Any]]:
    data = _load_json("china_observances.json")
    cal = data["calendar"]
    meta = CalendarMetadata(
        cal_id=cal["id"],
        name=cal["name"],
        description=cal["description"],
        color=cal["color"],
        dtstamp_utc=_dtstamp_from_last_updated(data["last_updated"]),
    )

    events: List[CalendarEvent] = []
    years: List[int] = sorted(int(y) for y in data["years"])
    official_solar_terms: Dict[str, Dict[str, str]] = data.get("official_solar_terms", {})
    dedup_apple = bool(data.get("deduplicate_apple_cn", False))
    apple_builtin_names = set(data.get("apple_cn_builtin_names", [])) if dedup_apple else set()
    # Lunar (month, day) pairs already shown as festivals in Apple's built-in cn_zh.ics
    apple_builtin_shuo_wang = {(1, 1), (1, 15), (8, 15)} if dedup_apple else set()

    counts = {
        "solar_terms": 0,
        "traditional": 0,
        "shujiu_sanfu": 0,
        "lunar_shuo_wang": 0,
        "observances": 0,
    }

    for year in years:
        # 1. 24 Solar Terms (skipped when deduplicating against Apple built-in cn_zh.ics,
        # which already includes all 24 solar terms; still computed to derive 寒食节).
        overrides = official_solar_terms.get(str(year), {})
        terms = get_solar_terms_for_year(year, official_overrides=overrides)
        term_by_name = {t.name: t for t in terms}

        if not dedup_apple:
            for t in terms:
                ld = solar_to_lunar(t.date)
                desc_parts = [
                    f"{year}年二十四节气：{t.name}（太阳黄经 {t.longitude}°）",
                    f"交节时刻：{t.moment_cst.strftime('%Y-%m-%d %H:%M')}（北京时间 UTC+8）",
                    f"农历：{ld.full_name}",
                    f"节气说明：{t.description}",
                ]
                if t.name == "秋分":
                    desc_parts.append("同日为中国农民丰收节。")
                events.append(
                    CalendarEvent(
                        uid_key=f"solar-term-{year}-{t.longitude}",
                        summary=t.name,
                        start_date=t.date,
                        end_date_inclusive=t.date,
                        description="\n".join(desc_parts),
                        categories=("二十四节气",),
                    )
                )
                counts["solar_terms"] += 1

        # 寒食节 (1 day before 清明, not in Apple built-in calendar)
        hanshi_date = term_by_name["清明"].date - dt.timedelta(days=1)
        hanshi_lunar = solar_to_lunar(hanshi_date)
        events.append(
            CalendarEvent(
                uid_key=f"traditional-{year}-hanshi",
                summary="寒食节",
                start_date=hanshi_date,
                end_date_inclusive=hanshi_date,
                description=f"清明节前一日，中国传统禁烟冷食、祭祖踏青之日。\n农历：{hanshi_lunar.full_name}",
                categories=("传统节日",),
            )
        )
        counts["traditional"] += 1

        # 2. Traditional Chinese Lunar Festivals (deduplicated against Apple built-in)
        trad_by_date = get_traditional_festivals_for_year(year)
        covered_shuo_wang_dates = set()
        for gdate, items in sorted(trad_by_date.items()):
            ld = solar_to_lunar(gdate)
            if ld.day in (1, 15):
                covered_shuo_wang_dates.add(gdate)
            for idx, (fname, fdesc) in enumerate(items):
                if fname in apple_builtin_names:
                    continue
                events.append(
                    CalendarEvent(
                        uid_key=f"traditional-{gdate.isoformat()}-{idx}-{fname}",
                        summary=fname,
                        start_date=gdate,
                        end_date_inclusive=gdate,
                        description=f"{fdesc}\n农历：{ld.full_name}",
                        categories=("传统节日",),
                    )
                )
                counts["traditional"] += 1

        # 3. Shujiu (数九: 一九..九九, not in Apple built-in)
        for label, s_start, s_end in compute_shujiu_for_year(year):
            extra = "（冬至起算，数九寒天开始）" if label == "一九" else ""
            events.append(
                CalendarEvent(
                    uid_key=f"shujiu-{s_start.isoformat()}-{label}",
                    summary=label,
                    start_date=s_start,
                    end_date_inclusive=s_start,
                    description=f"传统数九节令：{label}{extra}\n时段：{s_start.isoformat()} 至 {s_end.isoformat()}（共9天）",
                    categories=("数九",),
                )
            )
            counts["shujiu_sanfu"] += 1

        # 4. Sanfu (三伏天: 初伏/中伏/末伏/出伏, not in Apple built-in)
        sanfu = compute_sanfu_for_year(year)
        total_fu_days = (sanfu["末伏"][1] - sanfu["初伏"][0]).days + 1
        zhongfu_days = (sanfu["中伏"][1] - sanfu["中伏"][0]).days + 1
        sanfu_specs = [
            ("初伏", "初伏"),
            ("中伏", "中伏"),
            ("末伏", "末伏"),
            ("出伏", "出伏"),
        ]
        for key, title in sanfu_specs:
            f_start, f_end = sanfu[key]
            gz = day_ganzhi_name(f_start)
            if key == "出伏":
                desc = (
                    f"{year}年三伏天结束（全年三伏共{total_fu_days}天，其中中伏{zhongfu_days}天）。\n"
                    f"当日干支：{gz}日"
                )
            else:
                dur = (f_end - f_start).days + 1
                label_extra = "（入伏）" if key == "初伏" else ""
                desc = (
                    f"{year}年{key}{label_extra}：{f_start.isoformat()} 至 {f_end.isoformat()}（共{dur}天）。\n"
                    f"全年三伏共{total_fu_days}天（中伏{zhongfu_days}天），开始当日干支：{gz}日。"
                )
            events.append(
                CalendarEvent(
                    uid_key=f"sanfu-{year}-{key}",
                    summary=title,
                    start_date=f_start,
                    end_date_inclusive=f_start,
                    description=desc,
                    categories=("三伏",),
                )
            )
            counts["shujiu_sanfu"] += 1

        # 5. Lunar 初一 (朔) / 十五 (望) (skip dates already covered by festivals or Apple built-in)
        for gdate, ld in get_shuo_wang_for_gregorian_year(year):
            if gdate in covered_shuo_wang_dates:
                continue
            if not ld.is_leap and (ld.month, ld.day) in apple_builtin_shuo_wang:
                continue
            phase = "朔日（新月）" if ld.day == 1 else "望日（满月）"
            events.append(
                CalendarEvent(
                    uid_key=f"lunar-phase-{gdate.isoformat()}",
                    summary=ld.short_name,
                    start_date=gdate,
                    end_date_inclusive=gdate,
                    description=f"{ld.full_name}\n月相节点：{phase}",
                    categories=("农历初一十五",),
                )
            )
            counts["lunar_shuo_wang"] += 1

        # 6. Domestic fixed & nth-weekday observances (skip ones already in Apple built-in)
        for obs in data.get("fixed_observances", []):
            if obs["name"] in apple_builtin_names:
                continue
            odate = dt.date(year, obs["month"], obs["day"])
            events.append(
                CalendarEvent(
                    uid_key=f"obs-fixed-{year}-{obs['month']:02d}-{obs['day']:02d}-{obs['name']}",
                    summary=obs["name"],
                    start_date=odate,
                    end_date_inclusive=odate,
                    description=obs["description"],
                    categories=(obs.get("category", "纪念日"),),
                )
            )
            counts["observances"] += 1

        for obs in data.get("nth_weekday_observances", []):
            if obs["name"] in apple_builtin_names:
                continue
            odate = _nth_weekday_of_month(year, obs["month"], obs["weekday"], obs["nth"])
            events.append(
                CalendarEvent(
                    uid_key=f"obs-nth-{year}-{obs['month']:02d}-{obs['name']}",
                    summary=obs["name"],
                    start_date=odate,
                    end_date_inclusive=odate,
                    description=obs["description"],
                    categories=(obs.get("category", "纪念日"),),
                )
            )
            counts["observances"] += 1

    stats = {
        "years": [str(y) for y in years],
        "deduplicate_apple_cn": dedup_apple,
        **counts,
        "total_events": len(events),
    }
    return meta, events, stats


def build_international_holidays() -> Tuple[CalendarMetadata, List[CalendarEvent], Dict[str, Any]]:
    data = _load_json("international_holidays.json")
    cal = data["calendar"]
    meta = CalendarMetadata(
        cal_id=cal["id"],
        name=cal["name"],
        description=cal["description"],
        color=cal["color"],
        dtstamp_utc=_dtstamp_from_last_updated(data["last_updated"]),
    )

    short_labels: Dict[str, str] = data["region_labels"]
    full_names: Dict[str, str] = data["region_full_names"]
    region_tag_name: Dict[str, str] = {
        "GLOBAL": "国际",
        "US": "美国",
        "UK": "英国",
        "JP": "日本",
        "KR": "韩国",
        "SG": "新加坡",
        "HK": "香港",
        "TW": "台湾",
        "DE": "德国",
        "FR": "法国",
        "EU": "欧洲",
        "CA": "加拿大",
        "AU": "澳大利亚",
    }

    events: List[CalendarEvent] = []
    years_sorted = sorted(data["years"].keys())

    for year_str in years_sorted:
        entries = data["years"][year_str]
        grouped: "OrderedDict[Tuple[str, str], List[Dict[str, Any]]]" = OrderedDict()

        for idx, entry in enumerate(entries):
            gkey = entry.get("group")
            if gkey:
                key = (entry["date"], f"grp:{gkey}")
            else:
                key = (entry["date"], f"single:{idx}:{entry['region']}:{entry['name']}")
            grouped.setdefault(key, []).append(entry)

        for (date_str, key_id), items in grouped.items():
            ev_date = _parse_date(date_str)
            first = items[0]
            raw_name: str = first["name"]
            concise_name = raw_name.split("（")[0].split(" / ")[0].strip()

            if len(items) == 1 and "regions_override" not in first:
                region = first["region"]
                if region == "GLOBAL":
                    summary = concise_name
                    desc = f"{raw_name}\n{first['detail']}" if raw_name != concise_name else first["detail"]
                    cats = ("国际通用",)
                else:
                    rtag = region_tag_name.get(region, region)
                    rshort = short_labels.get(region, rtag)
                    summary = f"{concise_name}({rshort})"
                    desc = (
                        f"节日：{raw_name}\n"
                        f"国家/地区：{full_names.get(region, rtag)}\n"
                        f"说明：{first['detail']}"
                    )
                    cats = (rtag,)
                uid_key = f"intl-{date_str}-{region}-{raw_name}"
            else:
                # Merged multi-region holiday on the same date
                if "regions_override" in first:
                    regions = list(first["regions_override"])
                    detail_lines = [f"节日：{raw_name}", first["detail"]]
                    region_names = [full_names.get(r, r) for r in regions]
                    detail_lines.append("涵盖国家/地区：" + "、".join(region_names))
                else:
                    regions = []
                    detail_lines = [f"节日：{raw_name}"]
                    for it in items:
                        r = it["region"]
                        if r not in regions:
                            regions.append(r)
                        detail_lines.append(f"• {full_names.get(r, r)}：{it['detail']}")

                compact_tags = "/".join(short_labels.get(r, r) for r in regions)
                summary = f"{concise_name}({compact_tags})"
                desc = "\n".join(detail_lines)
                cats = tuple(region_tag_name.get(r, r) for r in regions[:5])
                uid_key = f"intl-group-{date_str}-{key_id}"

            events.append(
                CalendarEvent(
                    uid_key=uid_key,
                    summary=summary,
                    start_date=ev_date,
                    end_date_inclusive=ev_date,
                    description=desc,
                    categories=cats,
                )
            )

    stats = {
        "years": years_sorted,
        "regions": len(short_labels) - 1,
        "total_events": len(events),
    }
    return meta, events, stats


def build_ynu_calendar() -> Tuple[CalendarMetadata, List[CalendarEvent], Dict[str, Any]]:
    data = _load_json("ynu_calendar.json")
    cal = data["calendar"]
    meta = CalendarMetadata(
        cal_id=cal["id"],
        name=cal["name"],
        description=cal["description"],
        color=cal["color"],
        dtstamp_utc=_dtstamp_from_last_updated(data["last_updated"]),
    )

    bell_lines = ["云南大学作息时间参考："]
    for campus, periods in data.get("bell_schedule", {}).items():
        bell_lines.append(f"• {campus}：" + " / ".join(periods[:4]) + " | " + " / ".join(periods[4:8]) + " | " + " / ".join(periods[8:]))
    bell_footer = "\n".join(bell_lines)

    events: List[CalendarEvent] = []
    week_count = 0
    milestone_count = 0

    for sem in data["semesters"]:
        sem_id = sem["id"]
        sem_label = sem["label"]
        prefix = sem["short_prefix"]
        source = sem["source"]
        week1_mon = _parse_date(sem["week1_monday"])
        total_weeks = int(sem["total_weeks"])
        exam_weeks = set(int(w) for w in sem.get("exam_weeks", []))

        # Generate crisp Monday week markers
        for w in range(1, total_weeks + 1):
            w_start = week1_mon + dt.timedelta(days=(w - 1) * 7)
            w_end = w_start + dt.timedelta(days=6)
            if w in exam_weeks:
                summary = f"{prefix}第{w}周（期末考）"
                cats = ("教学周", "期末考试")
            else:
                summary = f"{prefix}第{w}周"
                cats = ("教学周",)

            desc = (
                f"{sem_label}｜第{w}周（共{total_weeks}周）\n"
                f"本周范围：{w_start.isoformat()}（周一）至 {w_end.isoformat()}（周日）\n"
                f"来源：{source}\n\n"
                f"{bell_footer}"
            )
            events.append(
                CalendarEvent(
                    uid_key=f"ynu-week-{sem_id}-w{w:02d}",
                    summary=summary,
                    start_date=w_start,
                    end_date_inclusive=w_start,
                    description=desc,
                    categories=cats,
                    location="云南大学（呈贡校区 / 东陆校区）",
                )
            )
            week_count += 1

        # Academic milestones
        for item in sem["events"]:
            start = _parse_date(item["start"])
            end = _parse_date(item["end"])
            desc = f"{sem_label}\n{item['description']}\n来源：{source}"
            events.append(
                CalendarEvent(
                    uid_key=f"ynu-event-{item['uid']}",
                    summary=item["summary"],
                    start_date=start,
                    end_date_inclusive=end,
                    description=desc,
                    categories=(item.get("category", "校历节点"),),
                    location="云南大学",
                )
            )
            milestone_count += 1

    stats = {
        "semesters": [s["label"] for s in data["semesters"]],
        "teaching_weeks": week_count,
        "milestones": milestone_count,
        "total_events": len(events),
    }
    return meta, events, stats


def render_docs_index(summary_records: List[Dict[str, Any]]) -> str:
    """Render a clean mobile-friendly GitHub Pages subscription page for iPhone Safari."""
    cards_html: List[str] = []
    for rec in summary_records:
        raw_https = f"https://raw.githubusercontent.com/{REPO_OWNER}/{REPO_NAME}/{REPO_BRANCH}/calendars/{rec['filename']}"
        raw_webcal = f"webcal://raw.githubusercontent.com/{REPO_OWNER}/{REPO_NAME}/{REPO_BRANCH}/calendars/{rec['filename']}"
        pages_webcal = f"webcal://{REPO_OWNER.lower()}.github.io/{REPO_NAME}/calendars/{rec['filename']}"
        cards_html.append(
            f"""
      <article class="card" style="--accent: {rec['color']}">
        <div class="card-head">
          <span class="dot"></span>
          <h2>{rec['name']}</h2>
          <span class="badge">{rec['total_events']} 条日程</span>
        </div>
        <p class="desc">{rec['description']}</p>
        <div class="actions">
          <a class="btn primary" href="{raw_webcal}">iPhone 一键订阅（Raw）</a>
          <a class="btn secondary" href="{pages_webcal}">Pages 订阅</a>
          <button class="btn ghost" type="button" data-copy="{raw_https}">复制链接</button>
        </div>
        <code class="url">{raw_https}</code>
      </article>"""
        )

    cards_joined = "\n".join(cards_html)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>iPhone 日历订阅中心 · {REPO_OWNER}/{REPO_NAME}</title>
  <style>
    :root {{
      --bg: #f6f7fb;
      --surface: #ffffff;
      --text: #1c1f26;
      --muted: #5d6472;
      --border: #e5e8f0;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: #0f1218;
        --surface: #181c25;
        --text: #eef1f7;
        --muted: #9aa3b5;
        --border: #2a3140;
      }}
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro SC", "PingFang SC", "Helvetica Neue", sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.6;
      padding: 24px 16px 48px;
    }}
    .wrap {{ max-width: 820px; margin: 0 auto; }}
    header {{ margin-bottom: 24px; }}
    header h1 {{ margin: 0 0 8px; font-size: 1.75rem; }}
    header p {{ margin: 0; color: var(--muted); }}
    .grid {{ display: grid; gap: 16px; }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      border-radius: 14px;
      padding: 18px;
      box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04);
    }}
    .card-head {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
    .dot {{ width: 10px; height: 10px; border-radius: 50%; background: var(--accent); flex-shrink: 0; }}
    .card h2 {{ margin: 0; font-size: 1.12rem; flex: 1; }}
    .badge {{
      font-size: 0.78rem;
      color: var(--muted);
      background: var(--bg);
      border: 1px solid var(--border);
      padding: 2px 9px;
      border-radius: 999px;
    }}
    .desc {{ margin: 10px 0 14px; color: var(--muted); font-size: 0.94rem; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }}
    .btn {{
      display: inline-flex; align-items: center; justify-content: center;
      padding: 8px 14px; border-radius: 10px; font-size: 0.88rem; font-weight: 600;
      text-decoration: none; cursor: pointer; border: 1px solid transparent;
    }}
    .btn.primary {{ background: var(--accent); color: #fff; }}
    .btn.secondary {{ background: transparent; color: var(--text); border-color: var(--border); }}
    .btn.ghost {{ background: var(--bg); color: var(--text); border-color: var(--border); }}
    .url {{
      display: block; font-size: 0.78rem; color: var(--muted);
      word-break: break-all; background: var(--bg);
      padding: 8px 10px; border-radius: 8px;
    }}
    .guide {{
      margin-top: 24px; padding: 18px; background: var(--surface);
      border: 1px solid var(--border); border-radius: 14px;
    }}
    .guide h3 {{ margin: 0 0 8px; font-size: 1rem; }}
    .guide ol {{ margin: 0; padding-left: 20px; color: var(--muted); }}
    footer {{ margin-top: 24px; text-align: center; color: var(--muted); font-size: 0.84rem; }}
    footer a {{ color: inherit; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>iPhone 日历订阅中心</h1>
      <p>拆分为 4 个独立 <code>.ics</code> 订阅源（2026–2027），可在 iPhone「日历」中自由开关并设置独立颜色，仓库更新后自动同步。</p>
    </header>
    <main class="grid">{cards_joined}
    </main>
    <section class="guide">
      <h3>iPhone 手动订阅方法</h3>
      <ol>
        <li>在 iPhone 上用 Safari 打开本页，直接点击 <strong>「iPhone 一键订阅」</strong>，弹出提示后点击 <strong>订阅</strong> 即可。</li>
        <li>如需手动添加：打开 <strong>日历</strong> App → 底部 <strong>日历</strong> → <strong>添加日历</strong> → <strong>添加订阅日历</strong> → 粘贴上方 <code>https://raw.githubusercontent.com/...</code> 链接。</li>
        <li>分别订阅 4 个日历后，可点击每个日历右侧的 <code>ⓘ</code> 自定义颜色与提醒设置。</li>
      </ol>
    </section>
    <footer>
      维护仓库：<a href="https://github.com/{REPO_OWNER}/{REPO_NAME}">github.com/{REPO_OWNER}/{REPO_NAME}</a>
    </footer>
  </div>
  <script>
    document.querySelectorAll('[data-copy]').forEach(btn => {{
      btn.addEventListener('click', async () => {{
        const url = btn.getAttribute('data-copy');
        try {{
          await navigator.clipboard.writeText(url);
          const old = btn.textContent;
          btn.textContent = '已复制 ✓';
          setTimeout(() => btn.textContent = old, 1600);
        }} catch {{
          window.prompt('请手动复制订阅链接：', url);
        }}
      }});
    }});
  </script>
</body>
</html>
"""


def main() -> int:
    CALENDARS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_CALENDARS_DIR.mkdir(parents=True, exist_ok=True)

    builders = [
        ("china-holidays.ics", build_china_holidays),
        ("china-observances.ics", build_china_observances),
        ("international-holidays.ics", build_international_holidays),
        ("ynu-calendar.ics", build_ynu_calendar),
    ]

    summary_records: List[Dict[str, Any]] = []
    for filename, builder in builders:
        meta, events, stats = builder()
        ics_content = render_ics(meta, events)

        out_path = CALENDARS_DIR / filename
        out_path.write_bytes(ics_content.encode("utf-8"))

        docs_copy = DOCS_CALENDARS_DIR / filename
        shutil.copyfile(out_path, docs_copy)

        summary_records.append(
            {
                "filename": filename,
                "name": meta.name,
                "description": meta.description,
                "color": meta.color,
                **stats,
            }
        )
        print(f"[OK] {filename}: {stats['total_events']} events ({stats})")

    index_html = render_docs_index(summary_records)
    (DOCS_DIR / "index.html").write_text(index_html, encoding="utf-8")
    print(f"[OK] docs/index.html generated ({len(summary_records)} calendars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
