"""Pure-Python Chinese Lunar Calendar conversion (1900–2100).

Uses the standard 201-year lunar bitmask table aligned with the Hong Kong
Observatory / Purple Mountain Observatory almanacs.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

# 1900–2100 lunar info bitmask (201 entries):
# - bits 0..3  (0x0000F): leap month number (0 if none, 1..12 otherwise)
# - bits 4..15 (0x0FFF0): month lengths for months 1..12 (bit 15 = month 1, bit 4 = month 12; 1=30d, 0=29d)
# - bit 16     (0x10000): leap month length (1=30d, 0=29d)
LUNAR_INFO: Tuple[int, ...] = (
    0x04BD8, 0x04AE0, 0x0A570, 0x054D5, 0x0D260, 0x0D950, 0x16554, 0x056A0, 0x09AD0, 0x055D2,  # 1900-1909
    0x04AE0, 0x0A5B6, 0x0A4D0, 0x0D250, 0x1D255, 0x0B540, 0x0D6A0, 0x0ADA2, 0x095B0, 0x14977,  # 1910-1919
    0x04970, 0x0A4B0, 0x0B4B5, 0x06A50, 0x06D40, 0x1AB54, 0x02B60, 0x09570, 0x052F2, 0x04970,  # 1920-1929
    0x06566, 0x0D4A0, 0x0EA50, 0x06E95, 0x05AD0, 0x02B60, 0x186E3, 0x092E0, 0x1C8D7, 0x0C950,  # 1930-1939
    0x0D4A0, 0x1D8A6, 0x0B550, 0x056A0, 0x1A5B4, 0x025D0, 0x092D0, 0x0D2B2, 0x0A950, 0x0B557,  # 1940-1949
    0x06CA0, 0x0B550, 0x15355, 0x04DA0, 0x0A5B0, 0x14573, 0x052B0, 0x0A9A8, 0x0E950, 0x06AA0,  # 1950-1959
    0x0AEA6, 0x0AB50, 0x04B60, 0x0AAE4, 0x0A570, 0x05260, 0x0F263, 0x0D950, 0x05B57, 0x056A0,  # 1960-1969
    0x096D0, 0x04DD5, 0x04AD0, 0x0A4D0, 0x0D4D4, 0x0D250, 0x0D558, 0x0B540, 0x0B6A0, 0x195A6,  # 1970-1979
    0x095B0, 0x049B0, 0x0A974, 0x0A4B0, 0x0B27A, 0x06A50, 0x06D40, 0x0AF46, 0x0AB60, 0x09570,  # 1980-1989
    0x04AF5, 0x04970, 0x064B0, 0x074A3, 0x0EA50, 0x06B58, 0x05AC0, 0x0AB60, 0x096D5, 0x092E0,  # 1990-1999
    0x0C960, 0x0D954, 0x0D4A0, 0x0DA50, 0x07552, 0x056A0, 0x0ABB7, 0x025D0, 0x092D0, 0x0CAB5,  # 2000-2009
    0x0A950, 0x0B4A0, 0x0BAA4, 0x0AD50, 0x055D9, 0x04BA0, 0x0A5B0, 0x15176, 0x052B0, 0x0A930,  # 2010-2019
    0x07954, 0x06AA0, 0x0AD50, 0x05B52, 0x04B60, 0x0A6E6, 0x0A4E0, 0x0D260, 0x0EA65, 0x0D530,  # 2020-2029
    0x05AA0, 0x076A3, 0x096D0, 0x04AFB, 0x04AD0, 0x0A4D0, 0x1D0B6, 0x0D250, 0x0D520, 0x0DD45,  # 2030-2039
    0x0B5A0, 0x056D0, 0x055B2, 0x049B0, 0x0A577, 0x0A4B0, 0x0AA50, 0x1B255, 0x06D20, 0x0ADA0,  # 2040-2049
    0x14B63, 0x09370, 0x049F8, 0x04970, 0x064B0, 0x168A6, 0x0EA50, 0x06B20, 0x1A6C4, 0x0AAE0,  # 2050-2059
    0x092E0, 0x0D2E3, 0x0C960, 0x0D557, 0x0D4A0, 0x0DA50, 0x05D55, 0x056A0, 0x0A6D0, 0x055D4,  # 2060-2069
    0x052D0, 0x0A9B8, 0x0A950, 0x0B4A0, 0x0B6A6, 0x0AD50, 0x055A0, 0x0ABA4, 0x0A5B0, 0x052B0,  # 2070-2079
    0x0B273, 0x06930, 0x07337, 0x06AA0, 0x0AD50, 0x14B55, 0x04B60, 0x0A570, 0x054E4, 0x0D160,  # 2080-2089
    0x0E968, 0x0D520, 0x0DAA0, 0x16AA6, 0x056D0, 0x04AE0, 0x0A9D4, 0x0A2D0, 0x0D150, 0x0F252,  # 2090-2099
    0x0D520,                                                                                   # 2100
)

LUNAR_BASE_DATE = dt.date(1900, 1, 31)  # 1900-01-31 = Lunar 1900 正月初一

LUNAR_MONTH_NAMES = (
    "", "正月", "二月", "三月", "四月", "五月", "六月",
    "七月", "八月", "九月", "十月", "冬月", "腊月",
)

LUNAR_DAY_NAMES = (
    "",
    "初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
    "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
    "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十",
)

HEAVENLY_STEMS = ("甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸")
EARTHLY_BRANCHES = ("子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")
ZODIAC_ANIMALS = ("鼠", "牛", "虎", "兔", "龙", "蛇", "马", "羊", "猴", "鸡", "狗", "猪")


@dataclass(frozen=True)
class LunarDate:
    year: int
    month: int
    day: int
    is_leap: bool = False

    @property
    def ganzhi_year(self) -> str:
        idx = (self.year - 4) % 60
        return f"{HEAVENLY_STEMS[idx % 10]}{EARTHLY_BRANCHES[idx % 12]}"

    @property
    def zodiac(self) -> str:
        return ZODIAC_ANIMALS[(self.year - 4) % 12]

    @property
    def month_name(self) -> str:
        prefix = "闰" if self.is_leap else ""
        return f"{prefix}{LUNAR_MONTH_NAMES[self.month]}"

    @property
    def day_name(self) -> str:
        return LUNAR_DAY_NAMES[self.day]

    @property
    def full_name(self) -> str:
        return f"{self.ganzhi_year}({self.zodiac})年{self.month_name}{self.day_name}"

    @property
    def short_name(self) -> str:
        return f"{self.month_name}{self.day_name}"


def leap_month(lunar_year: int) -> int:
    return LUNAR_INFO[lunar_year - 1900] & 0xF


def leap_month_days(lunar_year: int) -> int:
    if leap_month(lunar_year):
        return 30 if (LUNAR_INFO[lunar_year - 1900] & 0x10000) else 29
    return 0


def month_days(lunar_year: int, month: int) -> int:
    return 30 if (LUNAR_INFO[lunar_year - 1900] & (0x10000 >> month)) else 29


def year_days(lunar_year: int) -> int:
    info = LUNAR_INFO[lunar_year - 1900]
    total = 348
    mask = 0x8000
    while mask > 0x8:
        if info & mask:
            total += 1
        mask >>= 1
    return total + leap_month_days(lunar_year)


def lunar_to_solar(lunar_year: int, month: int, day: int, is_leap: bool = False) -> dt.date:
    """Convert a Chinese lunar date to a Gregorian date."""
    if not (1900 <= lunar_year <= 2100):
        raise ValueError(f"Unsupported lunar year: {lunar_year}")
    offset = 0
    for y in range(1900, lunar_year):
        offset += year_days(y)
    lm = leap_month(lunar_year)
    for m in range(1, month):
        offset += month_days(lunar_year, m)
        if lm == m:
            offset += leap_month_days(lunar_year)
    if is_leap:
        if lm != month:
            raise ValueError(f"Lunar year {lunar_year} does not have leap month {month}")
        offset += month_days(lunar_year, month)
    offset += day - 1
    return LUNAR_BASE_DATE + dt.timedelta(days=offset)


def solar_to_lunar(d: dt.date) -> LunarDate:
    """Convert a Gregorian date (1900-01-31 to 2100-12-31) to Chinese LunarDate."""
    offset = (d - LUNAR_BASE_DATE).days
    if offset < 0:
        raise ValueError(f"Date before 1900-01-31 not supported: {d}")

    lunar_year = 1900
    while lunar_year <= 2100:
        yd = year_days(lunar_year)
        if offset < yd:
            break
        offset -= yd
        lunar_year += 1

    lm = leap_month(lunar_year)
    is_leap = False
    lunar_month = 1
    while lunar_month <= 12:
        md = leap_month_days(lunar_year) if is_leap else month_days(lunar_year, lunar_month)
        if offset < md:
            break
        offset -= md
        if lm > 0 and lunar_month == lm and not is_leap:
            is_leap = True
        else:
            if is_leap:
                is_leap = False
            lunar_month += 1

    return LunarDate(year=lunar_year, month=lunar_month, day=offset + 1, is_leap=is_leap)


def get_lunar_year_eve(lunar_year: int) -> dt.date:
    """Return Gregorian date of 除夕 (last day of 腊月 of `lunar_year`, day before next CNY)."""
    return lunar_to_solar(lunar_year + 1, 1, 1) - dt.timedelta(days=1)


def get_shuo_wang_for_gregorian_year(year: int) -> List[Tuple[dt.date, LunarDate]]:
    """Return all lunar 初一 (朔) and 十五 (望) dates falling in Gregorian `year`."""
    results: List[Tuple[dt.date, LunarDate]] = []
    cur = dt.date(year, 1, 1)
    end = dt.date(year, 12, 31)
    while cur <= end:
        ld = solar_to_lunar(cur)
        if ld.day in (1, 15):
            results.append((cur, ld))
        cur += dt.timedelta(days=1)
    return results


def get_traditional_festivals_for_year(year: int) -> Dict[dt.date, List[Tuple[str, str]]]:
    """Return non-statutory and key traditional Chinese lunar festivals in Gregorian `year`.

    Note: Major statutory holidays (春节/清明/端午/中秋) are handled in the statutory
    holiday calendar; here we include 除夕's companion folklore days & traditional
    observances (腊八、小年、破五、元宵、龙抬头、上巳、佛诞、七夕、中元、重阳、寒衣、下元等).
    """
    specs: List[Tuple[int, int, str, str]] = [
        (1, 5, "破五（迎财神）", "农历正月初五，传统习俗送穷迎财神"),
        (1, 15, "元宵节", "农历正月十五，上元节，赏花灯、吃汤圆/元宵"),
        (2, 2, "龙抬头（春龙节）", "农历二月初二，又称春耕节、农事节"),
        (3, 3, "上巳节（三月三）", "农历三月初三，传统踏青、祓禊佳节"),
        (4, 8, "浴佛节（佛诞）", "农历四月初八，传统佛诞节"),
        (7, 7, "七夕节", "农历七月初七，中国传统乞巧节、七夕节"),
        (7, 15, "中元节", "农历七月十五，传统祭祖节"),
        (9, 9, "重阳节", "农历九月初九，登高赏菊、敬老尊贤"),
        (10, 1, "寒衣节", "农历十月初一，传统祭祀送寒衣之日"),
        (10, 15, "下元节", "农历十月十五，传统道教及民俗三元节之一"),
        (12, 8, "腊八节", "农历腊月初八，喝腊八粥，拉开过年序幕"),
        (12, 23, "北方小年", "农历腊月廿三，传统北方祭灶、扫尘迎新"),
        (12, 24, "南方小年", "农历腊月廿四，传统南方祭灶、扫尘迎新"),
    ]

    by_date: Dict[dt.date, List[Tuple[str, str]]] = {}
    for lunar_y in (year - 1, year):
        for m, d, name, desc in specs:
            try:
                gdate = lunar_to_solar(lunar_y, m, d, is_leap=False)
            except ValueError:
                continue
            if gdate.year == year:
                by_date.setdefault(gdate, []).append((name, desc))
    return by_date
