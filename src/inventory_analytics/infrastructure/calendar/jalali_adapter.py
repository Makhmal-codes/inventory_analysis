# src/inventory_analytics/infrastructure/calendar/jalali_adapter.py

import jdatetime
from typing import List, Tuple
from ...domain.models.value_objects.jalali_date import JalaliDate

PERSIAN_WEEKDAYS = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"]

def get_persian_month_name(month: int) -> str:
    return jdatetime.date(1400, month, 1).j_months_fa[month-1]

def get_season(month: int) -> str:
    if month <= 3:
        return "بهار"
    elif month <= 6:
        return "تابستان"
    elif month <= 9:
        return "پاییز"
    else:
        return "زمستان"

def start_of_week(jdate: JalaliDate) -> JalaliDate:
    jdt = jdatetime.date(jdate.year, jdate.month, jdate.day)
    weekday = jdt.weekday()  # 0=Sat, 6=Fri
    diff = weekday
    start = jdt - jdatetime.timedelta(days=diff)
    return JalaliDate(start.year, start.month, start.day)

def get_week_of_month(jdate: JalaliDate) -> int:
    """Return the week number within the month (1‑based, starting on Shanbe)."""
    jdt = jdatetime.date(jdate.year, jdate.month, 1)
    weekday_first = jdt.weekday()   # weekday of 1st of month
    day_of_month = jdate.day
    offset = (weekday_first + day_of_month - 1)
    week_num = (offset // 7) + 1
    return week_num

def get_week_of_month_name(jdate: JalaliDate) -> str:
    """Return a Persian string like 'هفته اول بهمن 1404'."""
    week_num = get_week_of_month(jdate)
    month_name = get_persian_month_name(jdate.month)
    ordinal = {1: "اول", 2: "دوم", 3: "سوم", 4: "چهارم", 5: "پنجم"}.get(week_num, f"{week_num}م")
    return f"هفته {ordinal} {month_name} {jdate.year}"