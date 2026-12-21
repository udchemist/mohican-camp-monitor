"""Read campsite availability from ReserveOhio's public data service.

ReserveOhio is run by UseDirect/Tyler Technologies. Its web pages load
availability from a public JSON service (no login, no CAPTCHA). We make ONE
request per check that returns every site's night-by-night status.

Endpoint & request shape adapted from camply (MIT License, (c) 2021 Justin
Flannery, https://github.com/juftin/camply) — camply/providers/usedirect.
"""
from __future__ import annotations

import datetime as dt
import logging
import re
import time
from dataclasses import dataclass, field

import requests

log = logging.getLogger(__name__)

API_BASE = "https://ohiordr.usedirect.com/ohiordr/rdr"
GRID_URL = f"{API_BASE}/search/grid"
USER_AGENT = "Mozilla/5.0 (compatible; MohicanCampMonitor/1.0; personal availability checker)"


class ReserveOhioError(Exception):
    """Could not get data from ReserveOhio (network/server problem)."""


class ReserveOhioFormatError(ReserveOhioError):
    """ReserveOhio answered, but not in the expected format (site may have changed)."""


@dataclass(frozen=True)
class Night:
    free: bool
    min_stay: int = 1


@dataclass
class Site:
    unit_id: int
    label: str              # as shown on ReserveOhio, e.g. "020"
    number: int | None      # 20, or None for labels like "T-1"
    type_name: str          # e.g. "Campsite Electric"
    web_bookable: bool
    lat: float | None = None
    lon: float | None = None
    nights: dict[dt.date, Night] = field(default_factory=dict)

    def is_free(self, night: dt.date) -> bool:
        n = self.nights.get(night)
        return bool(n and n.free)

    def min_stay(self, night: dt.date) -> int:
        n = self.nights.get(night)
        return n.min_stay if n else 1


@dataclass
class Snapshot:
    """Everything one check learned from ReserveOhio."""
    fetched_at: dt.datetime            # UTC
    facility_id: int
    facility_name: str
    last_bookable_arrival: dt.date     # the 6-month window edge
    max_stay: int
    sites: dict[str, Site]             # keyed by label

    def to_json(self) -> dict:
        return {
            "fetched_at": self.fetched_at.isoformat(),
            "facility_id": self.facility_id,
            "facility_name": self.facility_name,
            "last_bookable_arrival": self.last_bookable_arrival.isoformat(),
            "max_stay": self.max_stay,
            "sites": {
                k: {
                    "unit_id": s.unit_id, "label": s.label, "number": s.number,
                    "type_name": s.type_name, "web_bookable": s.web_bookable,
                    "lat": s.lat, "lon": s.lon,
                    "nights": {d.isoformat(): [int(n.free), n.min_stay] for d, n in sorted(s.nights.items())},
                }
                for k, s in self.sites.items()
            },
        }

    @classmethod
    def from_json(cls, d: dict) -> "Snapshot":
        sites = {}
        for k, s in d["sites"].items():
            sites[k] = Site(
                unit_id=s["unit_id"], label=s["label"], number=s["number"],
                type_name=s["type_name"], web_bookable=s["web_bookable"],
                lat=s.get("lat"), lon=s.get("lon"),
                nights={dt.date.fromisoformat(n): Night(bool(v[0]), int(v[1])) for n, v in s["nights"].items()},
            )
        return cls(
            fetched_at=dt.datetime.fromisoformat(d["fetched_at"]),
            facility_id=d["facility_id"], facility_name=d["facility_name"],
            last_bookable_arrival=dt.date.fromisoformat(d["last_bookable_arrival"]),
            max_stay=d["max_stay"], sites=sites,
        )


def _site_number(label: str) -> int | None:
    return int(label) if re.fullmatch(r"\d+", label.strip()) else None


def _type_name(unit: dict) -> str:
    # "Campsite Electric #020" -> "Campsite Electric"
    return re.sub(r"\s*#.*$", "", str(unit.get("Name", ""))).strip()


def parse_grid(payload: dict, fetched_at: dt.datetime | None = None) -> Snapshot:
    """Turn ReserveOhio's grid JSON into a Snapshot. Raises ReserveOhioFormatError."""
    try:
        fac = payload["Facility"]
        units = fac["Units"]
        if not isinstance(units, dict):
            raise TypeError("Units is not a mapping")
        restr = fac.get("Restrictions") or {}
        edge = restr.get("FutureBookingEnds") or payload.get("MaxDate")
        last_arrival = dt.date.fromisoformat(str(edge)[:10])
        max_stay = int(restr.get("MaximumStay") or 14)
        sites: dict[str, Site] = {}
        for u in units.values():
            label = str(u["ShortName"]).strip()
            mi = u.get("MapInfo") or {}
            nights = {}
            for key, sl in (u.get("Slices") or {}).items():
                day = dt.date.fromisoformat(str(sl.get("Date") or key)[:10])
                nights[day] = Night(free=bool(sl.get("IsFree")), min_stay=int(sl.get("MinStay") or 1))
            sites[label] = Site(
                unit_id=int(u["UnitId"]), label=label, number=_site_number(label),
                type_name=_type_name(u),
                web_bookable=bool(u.get("AllowWebBooking", True)) and bool(u.get("IsWebViewable", True)),
                lat=mi.get("Latitude"), lon=mi.get("Longitude"), nights=nights,
            )
        return Snapshot(
            fetched_at=fetched_at or dt.datetime.now(dt.timezone.utc),
            facility_id=int(fac["FacilityId"]), facility_name=str(fac.get("Name", "")),
            last_bookable_arrival=last_arrival, max_stay=max_stay, sites=sites,
        )
    except (KeyError, TypeError, ValueError) as e:
        raise ReserveOhioFormatError(
            f"ReserveOhio's data was not in the expected format ({type(e).__name__}: {e}). "
            "The website may have changed — see TROUBLESHOOTING.md."
        ) from None


class ReserveOhioClient:
    def __init__(self, session: requests.Session | None = None, timeout: float = 60,
                 retries: int = 3, backoff: float = 10, sleep=time.sleep):
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        self.timeout, self.retries, self.backoff, self._sleep = timeout, retries, backoff, sleep

    def fetch_grid(self, facility_id: int, first_night: dt.date, last_night: dt.date) -> dict:
        body = {
            "FacilityId": facility_id,
            "StartDate": first_night.strftime("%m-%d-%Y"),
            "EndDate": last_night.strftime("%m-%d-%Y"),
            "WebOnly": False,          # include phone-only sites so we can flag them
            "UnitSort": "orderby",
            "InSeasonOnly": False,
            "IsADA": False,
            "MinVehicleLength": 0,
            "UnitCategoryId": 0,
            "UnitTypesGroupIds": [],
            "SleepingUnitId": 0,
        }
        last_err = None
        for attempt in range(1, self.retries + 1):
            try:
                r = self.session.post(GRID_URL, json=body, timeout=self.timeout)
                if r.status_code == 429 or r.status_code >= 500:
                    raise ReserveOhioError(f"ReserveOhio returned HTTP {r.status_code}")
                if r.status_code != 200:
                    raise ReserveOhioFormatError(
                        f"ReserveOhio returned HTTP {r.status_code}; the data address may have changed."
                    )
                try:
                    return r.json()
                except ValueError:
                    raise ReserveOhioFormatError("ReserveOhio returned something that isn't JSON.") from None
            except ReserveOhioFormatError:
                raise
            except (requests.RequestException, ReserveOhioError) as e:
                last_err = e
                log.warning("Attempt %d/%d failed: %s", attempt, self.retries, e)
                if attempt < self.retries:
                    self._sleep(self.backoff * attempt)
        raise ReserveOhioError(f"Could not reach ReserveOhio after {self.retries} tries: {last_err}")

    def snapshot(self, facility_id: int, first_night: dt.date, last_night: dt.date) -> Snapshot:
        return parse_grid(self.fetch_grid(facility_id, first_night, last_night))
