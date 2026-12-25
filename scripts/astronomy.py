"""Astronomical 24 solar terms (UTC+8), sexagenary day cycle, Sanfu, and Shujiu calculations.

Uses Jean Meeus's Astronomical Algorithms (solar apparent ecliptic longitude +
Newton-Raphson root finding + polynomial Delta-T correction) to compute the
exact Beijing Time (UTC+8) instant of each of the 24 solar terms for any year.
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

CST = dt.timezone(dt.timedelta(hours=8))

# Ordered by calendar year occurrence (Jan -> Dec):
# (solar_term_name, target_ecliptic_longitude_deg, brief_description)
SOLAR_TERMS_SPEC: List[Tuple[str, int, str]] = [
    ("小寒", 285, "冬季第五个节气，天气渐趋严寒"),
    ("大寒", 300, "二十四节气最后一个节气，岁末最冷时段"),
    ("立春", 315, "二十四节气之首，春季开始"),
    ("雨水", 330, "气温回升、降水渐增"),
    ("惊蛰", 345, "春雷始鸣，蛰虫惊醒"),
    ("春分", 0, "昼夜平分，仲春时节"),
    ("清明", 15, "气清景明，万物皆显，兼传统祭扫节日"),
    ("谷雨", 30, "春季最后一个节气，雨生百谷"),
    ("立夏", 45, "夏季开始，万物繁茂"),
    ("小满", 60, "夏熟作物籽粒开始灌浆饱满"),
    ("芒种", 75, "仲夏时节，有芒作物成熟与夏种"),
    ("夏至", 90, "北半球白昼最长、黑夜最短"),
    ("小暑", 105, "暑热渐盛，即将入伏"),
    ("大暑", 120, "夏季最后一个节气，一年中最炎热时段"),
    ("立秋", 135, "秋季开始，暑去凉来"),
    ("处暑", 150, "出暑之意，炎热天气趋于结束"),
    ("白露", 165, "天气转凉，昼夜温差增大，露凝而白"),
    ("秋分", 180, "昼夜平分，仲秋时节"),
    ("寒露", 195, "露水更凉，寒意渐浓"),
    ("霜降", 210, "秋季最后一个节气，初霜将至"),
    ("立冬", 225, "冬季开始，万物收藏"),
    ("小雪", 240, "气温下降，降水渐转为雪"),
    ("大雪", 255, "仲冬时节，降雪可能性增大"),
    ("冬至", 270, "北半球白昼最短、黑夜最长，进入数九寒天"),
]

HEAVENLY_STEMS = ("甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸")
EARTHLY_BRANCHES = ("子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")

SHUJIU_NAMES = ("一九", "二九", "三九", "四九", "五九", "六九", "七九", "八九", "九九")


@dataclass(frozen=True)
class SolarTermInstant:
    name: str
    longitude: int
    moment_cst: dt.datetime
    description: str

    @property
    def date(self) -> dt.date:
        return self.moment_cst.date()

    @property
    def time_str(self) -> str:
        return self.moment_cst.strftime("%H:%M")


def _delta_t_seconds(year_float: float) -> float:
    """Espenak & Meeus polynomial approximation of Delta-T (TT - UT) in seconds."""
    if 2005 <= year_float < 2050:
        t = year_float - 2000.0
        return 62.92 + 0.32217 * t + 0.005589 * t * t
    if 2050 <= year_float <= 2150:
        u = (year_float - 1820.0) / 100.0
        return -20.0 + 32.0 * u * u - 0.5628 * (2150.0 - year_float)
    t = (year_float - 2000.0) / 100.0
    return 64.0 + 30.0 * t


def _solar_apparent_longitude(jde: float) -> float:
    """Compute Sun's apparent ecliptic longitude in degrees [0, 360) for Julian Ephemeris Day."""
    t = (jde - 2451545.0) / 36525.0
    # Geometric mean longitude of the Sun (deg)
    l0 = (280.46646 + t * (36000.76983 + 0.0003032 * t)) % 360.0
    # Mean anomaly of the Sun (deg)
    m = 357.52911 + t * (35999.05029 - 0.0001537 * t)
    m_rad = math.radians(m)
    # Equation of the center (deg)
    c = (
        (1.914602 - t * (0.004817 + 0.000014 * t)) * math.sin(m_rad)
        + (0.019993 - 0.000101 * t) * math.sin(2.0 * m_rad)
        + 0.000289 * math.sin(3.0 * m_rad)
    )
    true_long = l0 + c
    # Nutation and aberration correction (Meeus Ch. 25)
    omega = math.radians(125.04 - 1934.136 * t)
    apparent = true_long - 0.00569 - 0.00478 * math.sin(omega)
    return apparent % 360.0


def _angle_diff(current_deg: float, target_deg: float) -> float:
    """Signed angular difference (current - target) wrapped to [-180, 180)."""
    diff = (current_deg - target_deg + 180.0) % 360.0 - 180.0
    return diff


def _jd_to_utc_datetime(jd_ut: float) -> dt.datetime:
    """Convert Julian Day (UT) to timezone-aware UTC datetime."""
    unix_seconds = (jd_ut - 2440587.5) * 86400.0
    # Round to nearest minute for clean presentation matching almanac tables
    rounded_seconds = round(unix_seconds / 60.0) * 60.0
    return dt.datetime.fromtimestamp(rounded_seconds, tz=dt.timezone.utc)


def compute_solar_term(year: int, target_longitude: int) -> dt.datetime:
    """Compute Beijing Time (UTC+8) datetime when Sun reaches target_longitude in `year`."""
    # Approximate month/day from longitude (285° ~ Jan 5, 0° ~ Mar 20)
    offset_deg = (target_longitude - 280.0) % 360.0
    approx_day_of_year = offset_deg * (365.2422 / 360.0)
    jan1_jd = 2451544.5 + (dt.date(year, 1, 1) - dt.date(2000, 1, 1)).days
    jde = jan1_jd + approx_day_of_year

    # Newton-Raphson iterations (~0.9856 deg/day mean motion)
    for _ in range(12):
        lon = _solar_apparent_longitude(jde)
        err = _angle_diff(lon, float(target_longitude))
        if abs(err) < 1e-7:
            break
        # Numerical derivative for exact convergence
        dlon = _angle_diff(
            _solar_apparent_longitude(jde + 0.001),
            _solar_apparent_longitude(jde - 0.001),
        ) / 0.002
        jde -= err / dlon

    year_float = year + approx_day_of_year / 365.25
    jd_ut = jde - _delta_t_seconds(year_float) / 86400.0
    return _jd_to_utc_datetime(jd_ut).astimezone(CST)


def get_solar_terms_for_year(
    year: int,
    official_overrides: Optional[Dict[str, str]] = None,
) -> List[SolarTermInstant]:
    """Return all 24 solar terms occurring in Gregorian `year`, sorted chronologically.

    If `official_overrides` maps solar term name -> 'YYYY-MM-DD HH:MM' (CST/UTC+8),
    those authoritative almanac instants take precedence over the astronomical solver.
    """
    overrides = official_overrides or {}
    terms: List[SolarTermInstant] = []
    for name, lon, desc in SOLAR_TERMS_SPEC:
        if name in overrides:
            moment = dt.datetime.strptime(overrides[name], "%Y-%m-%d %H:%M").replace(tzinfo=CST)
        else:
            moment = compute_solar_term(year, lon)
        terms.append(
            SolarTermInstant(
                name=name,
                longitude=lon,
                moment_cst=moment,
                description=desc,
            )
        )
    terms.sort(key=lambda item: item.moment_cst)
    return terms


def day_ganzhi_index(d: dt.date) -> int:
    """Return sexagenary cycle index [0..59] for Gregorian date `d` (0=甲子).

    Reference: 2000-01-01 is 戊午 (index 54: 戊=4, 午=6 -> 54 % 10 == 4, 54 % 12 == 6).
    """
    return (54 + (d - dt.date(2000, 1, 1)).days) % 60


def day_heavenly_stem(d: dt.date) -> str:
    return HEAVENLY_STEMS[day_ganzhi_index(d) % 10]


def day_ganzhi_name(d: dt.date) -> str:
    idx = day_ganzhi_index(d)
    return f"{HEAVENLY_STEMS[idx % 10]}{EARTHLY_BRANCHES[idx % 12]}"


def _nth_geng_day_after(start_date: dt.date, n: int) -> dt.date:
    """Return the n-th 庚 (stem index 6) day strictly on or after start_date.

    Traditional Chinese Sanfu rule: count 庚 days starting from the solar term day
    itself if that day is already a 庚 day (inclusive of solar term day).
    """
    stem_idx = day_ganzhi_index(start_date) % 10
    delta = (6 - stem_idx) % 10
    first_geng = start_date + dt.timedelta(days=delta)
    return first_geng + dt.timedelta(days=10 * (n - 1))


def compute_sanfu_for_year(year: int) -> Dict[str, Tuple[dt.date, dt.date]]:
    """Compute Sanfu (三伏天) intervals for `year`.

    Rules (Chinese traditional calendar):
    - 初伏 (10 days): starts on the 3rd 庚 day from 夏至 (inclusive).
    - 中伏 (10 or 20 days): starts on the 4th 庚 day from 夏至, ends day before 末伏.
    - 末伏 (10 days): starts on the 1st 庚 day from 立秋 (inclusive).
    - 出伏: day immediately after 末伏 ends.
    """
    terms = {t.name: t.date for t in get_solar_terms_for_year(year)}
    xiazhi = terms["夏至"]
    liqiu = terms["立秋"]

    chufu_start = _nth_geng_day_after(xiazhi, 3)
    zhongfu_start = _nth_geng_day_after(xiazhi, 4)
    mofu_start = _nth_geng_day_after(liqiu, 1)
    chufu_end = zhongfu_start - dt.timedelta(days=1)
    zhongfu_end = mofu_start - dt.timedelta(days=1)
    mofu_end = mofu_start + dt.timedelta(days=9)
    chufu_out = mofu_end + dt.timedelta(days=1)

    return {
        "初伏": (chufu_start, chufu_end),
        "中伏": (zhongfu_start, zhongfu_end),
        "末伏": (mofu_start, mofu_end),
        "出伏": (chufu_out, chufu_out),
    }


def compute_shujiu_for_year(year: int) -> List[Tuple[str, dt.date, dt.date]]:
    """Compute all Shujiu (数九) start days that fall within Gregorian `year`.

    Each cycle begins on 冬至 (一九第1天) and runs for 9 periods of 9 days (81 days).
    Thus a Gregorian year contains the tail of (year-1)'s 冬至 cycle in Jan–Mar,
    and the beginning of `year`'s 冬至 cycle in late Dec.
    """
    results: List[Tuple[str, dt.date, dt.date]] = []
    for solstice_year in (year - 1, year):
        dongzhi = compute_solar_term(solstice_year, 270).date()
        for idx, label in enumerate(SHUJIU_NAMES):
            start = dongzhi + dt.timedelta(days=idx * 9)
            end = start + dt.timedelta(days=8)
            if start.year == year:
                results.append((label, start, end))
    return results
