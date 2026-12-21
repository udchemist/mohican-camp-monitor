"""Load and validate config.yaml and booked.yaml with plain-English errors."""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml


class ConfigError(Exception):
    """A setting in config.yaml / booked.yaml is missing or invalid."""


@dataclass(frozen=True)
class ReleaseWatch:
    enabled: bool = True
    start: dt.time = dt.time(6, 50)
    end: dt.time = dt.time(7, 30)
    poll_seconds: int = 60


@dataclass(frozen=True)
class BackupWatch:
    """Extra watch: sites free for one fixed stay, nearest to sites you already hold."""
    arrival: dt.date
    departure: dt.date
    near_sites: tuple[int, ...]

    @property
    def nights(self) -> int:
        return (self.departure - self.arrival).days


@dataclass(frozen=True)
class Config:
    campground_name: str
    park_id: int
    facility_id: int
    earliest_arrival: dt.date
    latest_departure: dt.date
    preferred_arrival: dt.date
    preferred_departure: dt.date
    min_nights: int
    max_nights: int
    allowed_types: tuple[str, ...]
    excluded_sites: frozenset[int]
    split_enabled: bool = True
    max_moves: int = 1
    desired_sites: int = 5
    minimum_full_group: int = 4
    adjacent_meters: float = 35.0
    walking_meters: float = 400.0
    check_interval_minutes: int = 30
    offline_alert_hours: int = 3
    release_watch: ReleaseWatch = field(default_factory=ReleaseWatch)
    discord_enabled: bool = True
    min_minutes_between_repeats: int = 60
    release_reminders: bool = True
    max_items_per_message: int = 12
    notify_when_gone: bool = True
    reservation_mode: str = "prepare_only"
    backup_watch: BackupWatch | None = None

    @property
    def preferred_nights(self) -> int:
        return (self.preferred_departure - self.preferred_arrival).days

    @property
    def last_arrival(self) -> dt.date:
        return self.latest_departure - dt.timedelta(days=self.min_nights)

    @property
    def last_night(self) -> dt.date:
        return self.latest_departure - dt.timedelta(days=1)

    @property
    def booking_url(self) -> str:
        return (
            "https://www.reserveohio.com/OhioCampWeb/Default.aspx"
            f"#!park/{self.park_id}/{self.facility_id}"
        )


@dataclass(frozen=True)
class Booking:
    site: int
    arrival: dt.date
    departure: dt.date
    status: str = "booked"
    account: str = ""

    @property
    def nights(self) -> int:
        return (self.departure - self.arrival).days


def _get(d: dict, path: str, default=..., where="config.yaml"):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            if default is ...:
                raise ConfigError(f"{where}: the setting '{path}' is missing.")
            return default
        cur = cur[part]
    return cur


def _date(value, name, where="config.yaml") -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value).strip())
    except ValueError:
        raise ConfigError(
            f"{where}: '{name}' should be a date like 2027-06-18, but it is '{value}'."
        ) from None


def _time(value, name) -> dt.time:
    s = str(value).strip()
    if isinstance(value, int):  # YAML may read 06:50 as sexagesimal minutes
        s = f"{value // 60:02d}:{value % 60:02d}"
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", s)
    if not m:
        raise ConfigError(f"config.yaml: '{name}' should be a time like \"06:50\", not '{value}'.")
    return dt.time(int(m.group(1)), int(m.group(2)))


def _int(value, name, lo=None, hi=None) -> int:
    try:
        v = int(value)
    except (TypeError, ValueError):
        raise ConfigError(f"config.yaml: '{name}' should be a whole number, not '{value}'.") from None
    if lo is not None and v < lo:
        raise ConfigError(f"config.yaml: '{name}' must be at least {lo} (it is {v}).")
    if hi is not None and v > hi:
        raise ConfigError(f"config.yaml: '{name}' must be at most {hi} (it is {v}).")
    return v


def parse_config(raw: dict) -> Config:
    if not isinstance(raw, dict):
        raise ConfigError("config.yaml is empty or not laid out correctly.")
    rw = _get(raw, "monitoring.release_watch", {}) or {}
    cfg = Config(
        campground_name=str(_get(raw, "campground.name", "Mohican State Park Campground")),
        park_id=_int(_get(raw, "campground.park_id"), "campground.park_id", 1),
        facility_id=_int(_get(raw, "campground.facility_id"), "campground.facility_id", 1),
        earliest_arrival=_date(_get(raw, "trip.earliest_arrival"), "trip.earliest_arrival"),
        latest_departure=_date(_get(raw, "trip.latest_departure"), "trip.latest_departure"),
        preferred_arrival=_date(_get(raw, "trip.preferred_arrival"), "trip.preferred_arrival"),
        preferred_departure=_date(_get(raw, "trip.preferred_departure"), "trip.preferred_departure"),
        min_nights=_int(_get(raw, "trip.min_nights"), "trip.min_nights", 1, 14),
        max_nights=_int(_get(raw, "trip.max_nights"), "trip.max_nights", 1, 14),
        allowed_types=tuple(_get(raw, "sites.allowed_types")),
        excluded_sites=frozenset(
            _int(s, "sites.excluded_sites") for s in (_get(raw, "sites.excluded_sites", []) or [])
        ),
        split_enabled=bool(_get(raw, "split_stays.enabled", True)),
        max_moves=_int(_get(raw, "split_stays.max_moves", 1), "split_stays.max_moves", 0, 3),
        desired_sites=_int(_get(raw, "group.desired_sites", 5), "group.desired_sites", 1, 10),
        minimum_full_group=_int(_get(raw, "group.minimum_full_group", 4), "group.minimum_full_group", 1, 10),
        adjacent_meters=float(_get(raw, "group.adjacent_meters", 35)),
        walking_meters=float(_get(raw, "group.walking_meters", 400)),
        check_interval_minutes=_int(
            _get(raw, "monitoring.check_interval_minutes", 30), "monitoring.check_interval_minutes", 10
        ),
        offline_alert_hours=_int(
            _get(raw, "monitoring.offline_alert_hours", 3), "monitoring.offline_alert_hours", 1, 48
        ),
        release_watch=ReleaseWatch(
            enabled=bool(rw.get("enabled", True)),
            start=_time(rw.get("start", "06:50"), "monitoring.release_watch.start"),
            end=_time(rw.get("end", "07:30"), "monitoring.release_watch.end"),
            poll_seconds=_int(rw.get("poll_seconds", 60), "monitoring.release_watch.poll_seconds", 30),
        ),
        discord_enabled=bool(_get(raw, "notifications.discord.enabled", True)),
        min_minutes_between_repeats=_int(
            _get(raw, "notifications.min_minutes_between_repeats", 60),
            "notifications.min_minutes_between_repeats", 0,
        ),
        release_reminders=bool(_get(raw, "notifications.release_reminders", True)),
        max_items_per_message=_int(
            _get(raw, "notifications.max_items_per_message", 12), "notifications.max_items_per_message", 1, 25
        ),
        notify_when_gone=bool(_get(raw, "notifications.notify_when_gone", True)),
        reservation_mode=str(_get(raw, "reservations.mode", "prepare_only")),
        backup_watch=_backup_watch(raw.get("backup_watch")),
    )
    _check(cfg)
    return cfg


def _backup_watch(raw) -> BackupWatch | None:
    if not raw or not isinstance(raw, dict) or not raw.get("enabled", True):
        return None
    a = _date(raw.get("arrival"), "backup_watch.arrival")
    d = _date(raw.get("departure"), "backup_watch.departure")
    if d <= a:
        raise ConfigError("config.yaml: backup_watch 'departure' must be after 'arrival'.")
    if (d - a).days > 14:
        raise ConfigError("config.yaml: backup_watch can be at most 14 nights (ReserveOhio's limit).")
    near = raw.get("near_sites") or []
    if not isinstance(near, list) or not near:
        raise ConfigError("config.yaml: backup_watch 'near_sites' must list the sites you already hold, e.g. [112, 117].")
    return BackupWatch(a, d, tuple(_int(s, "backup_watch.near_sites", 1) for s in near))


def _check(c: Config) -> None:
    if c.latest_departure <= c.earliest_arrival:
        raise ConfigError("config.yaml: 'latest_departure' must be after 'earliest_arrival'.")
    if c.min_nights > c.max_nights:
        raise ConfigError("config.yaml: 'min_nights' cannot be larger than 'max_nights'.")
    if (c.latest_departure - c.earliest_arrival).days < c.min_nights:
        raise ConfigError("config.yaml: the date range is shorter than 'min_nights'.")
    if not (c.earliest_arrival <= c.preferred_arrival < c.preferred_departure <= c.latest_departure):
        raise ConfigError(
            "config.yaml: the preferred dates must fall inside earliest_arrival … latest_departure."
        )
    if c.minimum_full_group > c.desired_sites:
        raise ConfigError("config.yaml: 'minimum_full_group' cannot exceed 'desired_sites'.")
    if c.release_watch.end <= c.release_watch.start:
        raise ConfigError("config.yaml: release_watch 'end' must be later than 'start'.")
    if not c.allowed_types:
        raise ConfigError("config.yaml: 'allowed_types' must list at least one site type.")
    if c.reservation_mode != "prepare_only":
        raise ConfigError(
            "config.yaml: reservations.mode must be 'prepare_only' "
            "(automatic booking is not supported)."
        )


def load_config(path: str | Path = "config.yaml") -> Config:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"Can't find {p}.")
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError(
            f"config.yaml has a formatting mistake (often a missing space after ':' or a tab "
            f"character). Details: {e}"
        ) from None
    return parse_config(raw)


def parse_bookings(raw) -> list[Booking]:
    where = "booked.yaml"
    if raw is None:
        return []
    items = raw.get("reservations", []) if isinstance(raw, dict) else raw
    out = []
    for i, item in enumerate(items or [], 1):
        if not isinstance(item, dict):
            raise ConfigError(f"{where}: entry #{i} is not laid out correctly.")
        try:
            site = int(item["site"])
        except (KeyError, TypeError, ValueError):
            raise ConfigError(f"{where}: entry #{i} needs a 'site' number.") from None
        a = _date(item.get("arrival"), f"entry #{i} arrival", where)
        d = _date(item.get("departure"), f"entry #{i} departure", where)
        if d <= a:
            raise ConfigError(f"{where}: entry #{i} departure must be after arrival.")
        status = str(item.get("status", "booked")).strip().lower()
        if status not in ("booked", "preparing"):
            raise ConfigError(f"{where}: entry #{i} status must be 'booked' or 'preparing'.")
        out.append(Booking(site, a, d, status, str(item.get("account", "") or "")))
    return out


def load_bookings(path: str | Path = "booked.yaml") -> list[Booking]:
    p = Path(path)
    if not p.exists():
        return []
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError(f"booked.yaml has a formatting mistake. Details: {e}") from None
    return parse_bookings(raw)
