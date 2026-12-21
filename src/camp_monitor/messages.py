"""Turn a tracker Plan into human-readable notification Messages."""
from __future__ import annotations

import datetime as dt
from collections import OrderedDict

from .analysis import Analysis, GroupOption, GroupResult, date_rank_key, is_preferred
from .config import Config
from .notify import Message
from .releases import EASTERN, Release
from .sites import SiteBook
from .tracker import Plan

STAR = "⭐"
GREEN, BLUE, ORANGE, GREY, RED, GOLD = 0x2E7D32, 0x1565C0, 0xEF6C00, 0x757575, 0xC62828, 0xF9A825


def _d(x: dt.date) -> str:
    return f"{x:%a %b} {x.day}"


def _rng(r) -> str:
    return f"{_d(r.arrival)} → {_d(r.departure)} ({r.nights} nights)"


def prox_text(opt: GroupOption) -> str:
    p = opt.proximity
    if opt.size == 1:
        return "single site"
    conf = "" if p.confidence == "high" else f", {p.confidence} confidence"
    return f"{p.label} — all within ~{p.diameter_m:.0f} m{conf}"


def nearest_text(cfg: Config, book: SiteBook, analysis: Analysis, site: int, r) -> str:
    others = [s for s in analysis.singles.get(r, []) if s != site]
    if not others:
        return "No other qualifying site is free for these exact dates."
    near = book.nearest(site, others, limit=2)
    if not near:
        return f"{len(others)} other site(s) free for these dates (distance unknown)."
    bits = []
    for s, d in near:
        adj, _ = book.adjacency(site, s)
        bits.append(f"{s} ({d:.0f} m{', adjacent' if adj else ''})")
    return f"Also free these dates: {len(others)} other site(s); nearest {', '.join(bits)}."


def ro_name(book: SiteBook, site: int) -> str:
    """How ReserveOhio's Site List shows a site, e.g. 'Campsite Electric #020'."""
    info = book.get(site)
    return f"{info.type} #{info.label}" if info and info.label else f"#{site:03d}"


def how_to_book(book: SiteBook, sites, dates: str | None = None) -> str:
    """ReserveOhio's links can't pre-fill dates or a site, so spell out the clicks."""
    names = ", ".join(f"*{ro_name(book, s)}*" for s in list(sites)[:5])
    when = f"**{dates}**" if dates else "the dates"
    return (f"📝 **To book:** open the link → set {when} in the date box at the top → "
            f"find {names} in the Site List. Booking for another family? At checkout, change the "
            f"**occupant name** to whoever is staying at that site.")


def backup_message(cfg: Config, book: SiteBook, res, plan: Plan, type_of, url, footer) -> Message:
    held = ", ".join(str(s) for s in res.near_sites)
    lines = [f"**{_rng(res.range)}** — your backup stay (you hold site{'s' if len(res.near_sites) > 1 else ''} {held})", ""]
    new = sorted(plan.backup_new, key=lambda c: (not c.adjacent, c.distance_m if c.distance_m is not None else 1e9))
    for c in new[:cfg.max_items_per_message]:
        info = book.get(c.site)
        area = f" · Area {info.area}" if info else ""
        if c.distance_m is not None:
            where = f"{c.distance_m:.0f} m from {c.nearest}" + (" (adjacent)" if c.adjacent else "")
        else:
            where = "distance unknown"
        back = " · 🔁 available again" if c.key in plan.backup_back else ""
        lines.append(f"**Site {c.site}** · {type_of(c.site)}{area} · {where}{back} · listed as *{ro_name(book, c.site)}*")
    if len(new) > cfg.max_items_per_message:
        lines.append(f"…and {len(new) - cfg.max_items_per_message} more — see the dashboard.")
    lines.append("")
    total_free = len(res.candidates)
    lines.append(f"Free for the whole stay right now: {total_free} site(s).")
    if res.best_add:
        size = len(res.near_sites) + len(res.best_add)
        label = f" — {res.proximity.label}" if res.proximity else ""
        lines.append(f"Nearest to add: site{'s' if len(res.best_add) > 1 else ''} "
                     f"{', '.join(str(s) for s in res.best_add)} → group of {size}{label}.")
    missing = [f"{n} more for {k}" for k, n in res.needed_for.items() if n]
    if missing:
        lines.append("Still needs " + ", ".join(missing) + " sites.")
    lines.append(how_to_book(book, [c.site for c in new[:3]], _rng(res.range)))
    title = f"🛟 Backup dates: {len(new)} site(s) free near {held}"
    return Message(title, lines, url, BLUE, footer)


def build_messages(cfg: Config, book: SiteBook, analysis: Analysis, plan: Plan, type_of,
                   now: dt.datetime, header_note: str | None = None) -> list[Message]:
    msgs: list[Message] = []
    url = cfg.booking_url
    stamp = now.astimezone(EASTERN).strftime("%b %d, %I:%M %p ET").replace(" 0", " ")
    footer = f"Checked {stamp} · Book at ReserveOhio · availability can change in seconds"
    cap = cfg.max_items_per_message

    # ---------------- groups first (your primary goal)
    groups = [g for g in plan.groups if g[0] is not None]
    groups.sort(key=lambda t: _group_sort(cfg, t[0]))
    gone_ranges = [g for g in plan.groups if g[0] is None]
    if groups:
        # Collapse date ranges whose best group is the same set of sites:
        # show the highest-ranked one and list the other dates underneath.
        merged: "OrderedDict[tuple, list]" = OrderedDict()
        for item in groups:
            g = item[0]
            sig = (tuple(g.best.sites) if g.best else (), g.status)
            merged.setdefault(sig, []).append(item)
        lines = []
        for items in list(merged.values())[:cap]:
            g, change, prev, max_seen = items[0]
            lines += group_lines(cfg, g, change, prev, max_seen)
            if len(items) > 1:
                pref_other = any(is_preferred(cfg, x[0].range) for x in items[1:])
                others = ", ".join(f"{_d(x[0].range.arrival)}→{_d(x[0].range.departure)}" for x in items[1:6])
                more = f" (+{len(items) - 6} more)" if len(items) > 6 else ""
                lines.append(f"Same sites also work for: {others}{more}"
                             + (f" — includes {STAR} preferred dates" if pref_other else ""))
            lines.append("")
        if len(merged) > cap:
            lines.append(f"…and {len(merged) - cap} more group options — see the dashboard.")
        top = list(merged.values())[0][0][0]
        if top.best:
            lines.append(how_to_book(book, top.best.sites, _rng(top.range)))
        complete = any(g.total >= cfg.minimum_full_group for g, *_ in groups)
        title = "🏕️ Group opportunity" + (" — enough sites for a full group!" if complete else " update (partial group)")
        msgs.append(Message(title, lines, url, GOLD if complete else BLUE, footer))

    # ---------------- individual sites (grouped per site)
    if plan.singles:
        per_site: "OrderedDict[int, list]" = OrderedDict()
        for st in sorted(plan.singles, key=lambda s: (date_rank_key(cfg, s.range), s.site)):
            per_site.setdefault(st.site, []).append(st)
        lines = []
        for site, stays in list(per_site.items())[:cap]:
            best = stays[0]
            info = book.get(site)
            area = f" · Area {info.area} ({info.area_name})" if info else ""
            pref = f"  {STAR} **PREFERRED DATES**" if any(is_preferred(cfg, s.range) for s in stays) else ""
            back = " · 🔁 available again" if any(s.key in plan.singles_back for s in stays) else ""
            lines.append(f"**Site {site}** · {type_of(site)}{area}{pref}{back}")
            lines.append(f"Whole stay, one site: {_rng(best.range)} · listed as *{ro_name(book, site)}*")
            if len(stays) > 1:
                others = ", ".join(f"{_d(s.range.arrival)}→{_d(s.range.departure)}" for s in stays[1:4])
                more = f" (+{len(stays) - 4} more)" if len(stays) > 4 else ""
                lines.append(f"Other date options: {others}{more}")
            lines.append(nearest_text(cfg, book, analysis, site, best.range))
            lines.append("")
        if len(per_site) > cap:
            lines.append(f"…and {len(per_site) - cap} more sites — see the dashboard.")
        lines.append(how_to_book(book, list(per_site)[:3]))
        msgs.append(Message(f"✅ {len(per_site)} campsite(s) newly available", lines, url, GREEN, footer))

    # ---------------- split stays
    if plan.splits:
        lines = []
        for it in plan.splits[:cap]:
            pref = f" {STAR} PREFERRED DATES" if is_preferred(cfg, it.range) else ""
            lines.append(f"**{_rng(it.range)}**{pref}")
            lines.append(f"Continuous stay, {it.moves} move(s), {len(it.segments)} separate reservations, no gaps:")
            for i, s in enumerate(it.segments):
                lines.append(f"  {i + 1}. Site {s.site} ({type_of(s.site)}): {_d(s.start)} → {_d(s.end)} "
                             f"({s.nights} night{'s' if s.nights != 1 else ''}) — book as its own "
                             f"reservation: *{ro_name(book, s.site)}*")
            moves = [f"move on {_d(b.start)}" for b in it.segments[1:]]
            lines.append(f"  ↪ {', '.join(moves)}; sites ~{it.move_distance_m:.0f} m apart")
            lines.append("")
        if len(plan.splits) > cap:
            lines.append(f"…and {len(plan.splits) - cap} more — see the dashboard.")
        lines.append("📝 **To book:** make one reservation per numbered line — for each, set that line's "
                     "dates in the date box, then find that site in the Site List. At checkout, set the "
                     "**occupant name** to whoever is staying there.")
        msgs.append(Message("🔀 Stay possible with a campsite change", lines, url, ORANGE, footer))

    # ---------------- backup watch (separate fixed stay near sites you hold)
    if plan.backup_new and analysis.backup:
        msgs.append(backup_message(cfg, book, analysis.backup, plan, type_of, url, footer))

    # ---------------- gone
    if plan.gone or gone_ranges or plan.backup_gone:
        lines = [f"• {o.summary}" for o in plan.gone[:cap]]
        lines += [f"• {o.summary}" for o in plan.backup_gone[:cap]]
        if len(plan.gone) > cap:
            lines.append(f"…and {len(plan.gone) - cap} more")
        for _, key, prev, _max in gone_ranges[:cap]:
            a, d = key.split(":", 1)[1].split("_")
            lines.append(f"• Group dates {a} → {d}: was {prev} site(s), now none")
        msgs.append(Message("❌ No longer available", lines, None, GREY, footer))

    if msgs and header_note:
        msgs[0].lines.insert(0, header_note + "\n")
    return msgs


def _group_sort(cfg, g: GroupResult):
    from .analysis import group_rank_key
    return group_rank_key(cfg, g)


def group_lines(cfg: Config, g: GroupResult, change: str, prev: int, max_seen: int) -> list[str]:
    pref = f"  {STAR} PREFERRED DATES" if is_preferred(cfg, g.range) else ""
    status = {"complete": "✅ FULL GROUP", "complete-min": "✅ GROUP OF 4", "partial": "🧩 PARTIAL"}[g.status]
    change_txt = {"new": "🆕 new", "increased": f"⬆️ up from {prev}", "decreased": f"⬇️ down from {prev}",
                  "changed": "🔄 best sites changed"}.get(change, change)
    out = [f"**{_rng(g.range)}** — {status}{pref}",
           f"{g.total} of {cfg.desired_sites} sites available ({change_txt})"
           + (f" · includes {len(g.booked)} you booked" if g.booked else "")]
    n4, n5 = g.needed_for(cfg.minimum_full_group), g.needed_for(cfg.desired_sites)
    if n5:
        out.append(f"Needs {n4} more for {cfg.minimum_full_group}, {n5} more for {cfg.desired_sites}.")
    for size in sorted(g.options, reverse=True):
        for i, opt in enumerate(g.options[size][:2]):
            tag = "Best" if i == 0 else "Alt"
            new = [s for s in opt.sites if s not in opt.booked]
            out.append(f"{tag} {size}: sites {', '.join(map(str, opt.sites))} — {prox_text(opt)}"
                       + (f" (book: {', '.join(map(str, new))})" if opt.booked else ""))
    if max_seen > g.total:
        out.append(f"Earlier checks saw up to {max_seen} sites for these dates.")
    return out


def reminder_message(cfg: Config, releases: list[Release], tomorrow: dt.date) -> Message:
    lines = []
    for r in releases:
        stays = ", ".join(
            f"{_d(r.arrival)}→{_d(r.arrival + dt.timedelta(days=n))}"
            for n in range(cfg.min_nights, cfg.max_nights + 1)
            if r.arrival + dt.timedelta(days=n) <= cfg.latest_departure)
        pref = f" {STAR} includes your PREFERRED stay" if r.preferred else ""
        lines.append(f"Arrival **{_d(r.arrival)}** opens{pref}: {stays}")
    lines.append("")
    lines.append("Opens at **7:00 AM Eastern**. Be logged in to ReserveOhio a few minutes "
                 "early — sites go in seconds. The monitor will also watch and post what's free.")
    return Message(f"⏰ Tomorrow ({_d(tomorrow)}): new dates open", lines, cfg.booking_url, GOLD)


def status_message(title: str, lines: list[str], ok: bool) -> Message:
    return Message(title, lines, None, GREEN if ok else RED)
