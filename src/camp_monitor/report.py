"""Generate the static HTML dashboard (site/index.html) published to GitHub Pages."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .analysis import Analysis, date_distance, is_preferred
from .config import Booking, Config
from .messages import prox_text
from .releases import EASTERN, calendar_for, next_release
from .sites import SiteBook
from .state import State, parse_time

TEMPLATES = Path(__file__).parent / "templates"


def _et(ts: str | dt.datetime | None) -> str:
    if not ts:
        return "—"
    t = parse_time(ts) if isinstance(ts, str) else ts
    return t.astimezone(EASTERN).strftime("%a %b %d, %I:%M %p ET").replace(" 0", " ")


def _d(x: dt.date) -> str:
    return f"{x:%a %b} {x.day}"


def build_context(cfg: Config, book: SiteBook, analysis: Analysis | None, state: State,
                  bookings: list[Booking], type_of, now: dt.datetime) -> dict:
    today = now.astimezone(EASTERN).date()
    edge = dt.date.fromisoformat(state.window_edge) if state.window_edge else None
    ctx: dict = {
        "cfg": cfg, "now": _et(now), "last_success": _et(state.last_success),
        "last_attempt": _et(state.last_attempt), "failures": state.consecutive_failures,
        "last_error": state.last_error, "edge": _d(edge) if edge else "unknown",
        "booking_url": cfg.booking_url, "year": cfg.preferred_arrival.year,
        "pref_label": f"{_d(cfg.preferred_arrival)} → {_d(cfg.preferred_departure)} ({cfg.preferred_nights} nights)",
        "bookings": bookings, "preparing": [b for b in bookings if b.status == "preparing"],
        "has_data": analysis is not None,
    }
    nr = next_release(cfg, today, edge)
    ctx["next_release"] = (
        {"day": _d(nr.release_day), "arrival": _d(nr.arrival), "preferred": nr.preferred} if nr else None)
    ctx["calendar"] = [
        {"day": _d(r.release_day), "arrival": _d(r.arrival), "preferred": r.preferred,
         "opened": r.opened, "estimated": r.estimated, "today": r.release_day == today,
         "past": r.release_day < today}
        for r in calendar_for(cfg, edge)]
    ctx["release_log"] = [
        {"edge_before": e.get("edge_before"), "edge_after": e.get("edge_after"), "seen": _et(e.get("seen_at")),
         "prev": _et(e.get("previous_check")), "watch": e.get("during_release_watch")}
        for e in reversed(state.release_log[-15:])]

    since = parse_time(state.previous_success)
    recent = [e for e in reversed(state.events)]
    ctx["changes_since_last"] = [
        {"at": _et(e["at"]), "kind": e["kind"], "summary": e["summary"]}
        for e in recent if since is None or parse_time(e["at"]) > since][:60]
    ctx["changes_recent"] = [{"at": _et(e["at"]), "kind": e["kind"], "summary": e["summary"]} for e in recent[:150]]

    if analysis is None:
        return ctx

    ctx["eligible_count"] = analysis.eligible_count
    # ---- preferred panel
    pref_r = next((r for r in analysis.ranges if is_preferred(cfg, r)), None)
    pref = {"singles": [], "group": None, "split": None, "max_seen": 0}
    if pref_r:
        pref["singles"] = [{"site": s, "type": type_of(s), "area": _area(book, s)} for s in analysis.singles.get(pref_r, [])]
        g = next((g for g in analysis.groups if g.range == pref_r), None)
        pref["group"] = _group_row(cfg, g, state) if g else None
        it = next((i for i in analysis.itineraries if i.range == pref_r), None)
        pref["split"] = _split_row(cfg, it, type_of) if it else None
        gs = state.group_ranges.get(f"grouprange:{pref_r.key}")
        pref["max_seen"] = gs.max_total if gs else 0
        pref["opened"] = pref_r.arrival <= analysis.window_edge
    ctx["pref"] = pref

    # ---- groups
    ctx["groups"] = [_group_row(cfg, g, state) for g in analysis.groups[:40]]
    ctx["groups_total"] = len(analysis.groups)
    # ---- comparison grid: arrival x nights -> count
    nights = list(range(cfg.min_nights, cfg.max_nights + 1))
    grid, arrivals = {}, sorted({r.arrival for r in analysis.ranges})
    for r in analysis.ranges:
        grid[(r.arrival, r.nights)] = (len(analysis.singles.get(r, [])), r.arrival > analysis.window_edge,
                                       is_preferred(cfg, r))
    ctx["grid_nights"] = nights
    ctx["grid_rows"] = [
        {"arrival": _d(a), "cells": [
            ({"n": grid[(a, n)][0], "future": grid[(a, n)][1], "pref": grid[(a, n)][2]} if (a, n) in grid else None)
            for n in nights]}
        for a in arrivals]
    # ---- individual sites
    per_site: dict[int, list] = {}
    for st in analysis.single_stays_ranked(cfg):
        per_site.setdefault(st.site, []).append(st)
    rows = []
    for site, stays in per_site.items():
        best = stays[0]
        others = [s for s in analysis.singles.get(best.range, []) if s != site]
        near = book.nearest(site, others, 1)
        rows.append({
            "site": site, "type": type_of(site), "area": _area(book, site),
            "best": f"{_d(best.range.arrival)} → {_d(best.range.departure)}", "nights": best.range.nights,
            "pref": any(is_preferred(cfg, s.range) for s in stays), "options": len(stays),
            "near": f"{near[0][0]} ({near[0][1]:.0f} m)" if near else "—",
            "dist": date_distance(cfg, best.range),
        })
    ctx["singles"] = sorted(rows, key=lambda r: (r["dist"], -r["nights"], r["site"]))
    ctx["splits"] = [_split_row(cfg, it, type_of) for it in analysis.itineraries[:40]]
    b = analysis.backup
    if b:
        ctx["backup"] = {
            "dates": f"{_d(b.range.arrival)} → {_d(b.range.departure)}", "nights": b.range.nights,
            "near": ", ".join(map(str, b.near_sites)),
            "rows": [{"site": c.site, "type": type_of(c.site), "area": _area(book, c.site),
                      "dist": f"{c.distance_m:.0f} m from {c.nearest}" if c.distance_m is not None else "—",
                      "adjacent": c.adjacent, "best": c.site in b.best_add,
                      "first_seen": _et(state.backup_sites[c.key].first_seen if c.key in state.backup_sites else None)}
                     for c in b.candidates],
            "best": ", ".join(map(str, b.best_add)),
            "prox": b.proximity.label if b.proximity else "",
            "size": len(b.near_sites) + len(b.best_add),
            "missing": ", ".join(f"{n} more for {k}" for k, n in b.needed_for.items() if n),
        }
    return ctx


def _area(book: SiteBook, s: int) -> str:
    info = book.get(s)
    return f"{info.area} · {info.area_name}" if info else "?"


def _group_row(cfg: Config, g, state: State) -> dict:
    gs = state.group_ranges.get(g.key)
    opts = []
    for size in sorted(g.options, reverse=True):
        for o in g.options[size][:2]:
            opts.append({"size": size, "sites": ", ".join(map(str, o.sites)), "prox": prox_text(o),
                         "tier": o.proximity.tier})
    return {
        "dates": f"{_d(g.range.arrival)} → {_d(g.range.departure)}", "nights": g.range.nights,
        "total": g.total, "status": g.status, "pref": is_preferred(cfg, g.range),
        "need4": g.needed_for(cfg.minimum_full_group), "need5": g.needed_for(cfg.desired_sites),
        "booked": g.booked, "options": opts, "max_seen": gs.max_total if gs else g.total,
        "max_seen_at": _et(gs.max_total_at) if gs else "",
    }


def _split_row(cfg: Config, it, type_of) -> dict:
    return {
        "dates": f"{_d(it.range.arrival)} → {_d(it.range.departure)}", "nights": it.range.nights,
        "pref": is_preferred(cfg, it.range), "moves": it.moves,
        "segments": [{"site": s.site, "type": type_of(s.site), "from": _d(s.start), "to": _d(s.end),
                      "nights": s.nights} for s in it.segments],
        "dist": f"{it.move_distance_m:.0f}",
    }


def render(ctx: dict, out_dir: str | Path = "site") -> Path:
    env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
    html = env.get_template("dashboard.html").render(**ctx)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    (out / "status.json").write_text(json.dumps({
        "last_success": ctx.get("last_success"), "failures": ctx.get("failures"),
        "edge": ctx.get("edge")}), encoding="utf-8")
    return out / "index.html"
