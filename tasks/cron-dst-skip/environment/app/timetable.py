"""Project the local operating calendar onto the controller's UTC timeline."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from expression import Schedule

STAMP = "%Y-%m-%dT%H:%MZ"
DAY = timedelta(days=1)


def parse_stamp(value: str) -> datetime:
    return datetime.strptime(value, STAMP).replace(tzinfo=UTC)


@dataclass(frozen=True)
class Request:
    """One bounded calendar preview, with an exclusive start and inclusive end."""

    job: str
    zone: ZoneInfo
    schedule: Schedule
    after: datetime
    until: datetime

    @classmethod
    def from_dict(cls, body: dict[str, str]) -> "Request":
        after = parse_stamp(body["after"])
        until = parse_stamp(body["until"])
        if not timedelta(0) < until - after <= 14 * DAY:
            raise ValueError("window must span at most fourteen days")
        return cls(
            job=body["job"],
            zone=ZoneInfo(body["time_zone"]),
            schedule=Schedule.parse(body["schedule"]),
            after=after,
            until=until,
        )

    def local_days(self) -> Iterator[date]:
        """Pad the UTC dates to include stations on either side of midnight."""
        first = self.after.date() - DAY
        last = self.until.date() + DAY
        for offset in range((last - first).days + 1):
            yield first + offset * DAY


def utc_slots(local: datetime, zone: ZoneInfo) -> set[datetime]:
    """Convert a scheduled wall time to controller instants."""
    return {local.replace(tzinfo=zone).astimezone(UTC)}


def upcoming(request: Request) -> list[str]:
    """Produce the timestamp list expected by the device programming API."""
    instants: set[datetime] = set()
    for day in request.local_days():
        for slot in request.schedule.slots(day):
            for instant in utc_slots(slot, request.zone):
                if request.after < instant <= request.until:
                    instants.add(instant)
    return [instant.strftime(STAMP) for instant in sorted(instants)]
