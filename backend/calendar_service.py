"""Upcoming Israel Shabbat/festival dates, calculated locally with pyluach.

Civil-date selection only: this does not claim to calculate candle-lighting,
sunset or halachic travel times. Minor festivals and fasts are not hosting days.
"""
from datetime import date, timedelta
from functools import lru_cache
from pyluach.dates import GregorianDate


@lru_cache(maxsize=2048)
def festival(value):
    return GregorianDate(value.year,value.month,value.day).festival(
        israel=True,hebrew=True,include_working_days=False,prefix_day=True)


def is_hosting_date(value):
    return value.weekday() in (4,5) or bool(festival(value))


def upcoming_dates(start=None, days=365):
    start = start or date.today()
    result = []
    for offset in range(max(1,min(days,730))):
        value = start + timedelta(days=offset)
        holiday = festival(value)
        if value.weekday() == 5 or holiday:
            result.append({"date":value.isoformat(),"type":"holiday" if holiday else "shabbat",
                           "label":("שבת · " if value.weekday()==5 and holiday else "")+(holiday or "שבת")})
    return result
