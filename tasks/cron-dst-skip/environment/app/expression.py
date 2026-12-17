"""Parse the calendar subset accepted by irrigation controllers."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, datetime, time
from itertools import product


def numbers(field: str, start: int, stop: int) -> frozenset[int]:
    """Decode a wildcard or list into the inclusive field range."""
    if field == "*":
        return frozenset(range(start, stop + 1))

    values: set[int] = set()
    for chunk in field.split(","):
        if not chunk.isdecimal() or not start <= int(chunk) <= stop:
            raise ValueError(f"invalid value {chunk!r} in {field!r}")
        values.add(int(chunk))
    return frozenset(values)


@dataclass(frozen=True)
class Schedule:
    """A parsed expression with the original wildcard choices preserved."""

    minutes: frozenset[int]
    hours: frozenset[int]
    days: frozenset[int] | None
    months: frozenset[int]
    weekdays: frozenset[int] | None

    @classmethod
    def parse(cls, value: str) -> "Schedule":
        minute, hour, day, month, weekday = value.split()
        return cls(
            minutes=numbers(minute, 0, 59),
            hours=numbers(hour, 0, 23),
            days=None if day == "*" else numbers(day, 1, 31),
            months=numbers(month, 1, 12),
            weekdays=None if weekday == "*" else frozenset(d % 7 for d in numbers(weekday, 0, 7)),
        )

    def includes(self, day: date) -> bool:
        if day.month not in self.months:
            return False
        weekday = day.isoweekday() % 7
        if self.days is None:
            return self.weekdays is None or weekday in self.weekdays
        if self.weekdays is None:
            return day.day in self.days
        by_month_day = day.day in self.days
        by_weekday = weekday in self.weekdays
        return by_month_day and by_weekday

    def slots(self, day: date) -> Iterator[datetime]:
        """Expand local hours and minutes on a selected planting day."""
        if self.includes(day):
            for hour, minute in product(sorted(self.hours), sorted(self.minutes)):
                yield datetime.combine(day, time(hour, minute))
