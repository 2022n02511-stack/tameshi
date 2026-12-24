from datetime import date, timedelta


def parse_date(value):
    year, month, day = value.split("-")
    return date(int(year), int(month), int(day))


def days_between(start, end):
    return (end - start).days


def add_days(value, days):
    return value + timedelta(days=int(days))