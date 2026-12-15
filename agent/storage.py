"""Historique des participations et des gains (data/history.json, versionné dans le dépôt privé).

Aucune donnée personnelle n'y est écrite : seulement les concours, dates et résultats.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

from . import config


def _today() -> str:
    return date.today().isoformat()


class History:
    def __init__(self, data: dict | None = None):
        self.data = data or {}
        self.data.setdefault("participations", {})   # clé concours -> infos
        self.data.setdefault("wins", [])              # liste des gains (gardés à vie)
        self.data.setdefault("events", [])            # journal court pour le résumé hebdo
        self.data.setdefault("domains", {})           # domaine -> dernière participation
        self.data.setdefault("pages", {})             # page du concours -> dernière participation

    # ---------- chargement / sauvegarde ----------
    @classmethod
    def load(cls) -> "History":
        if config.HISTORY_FILE.exists():
            return cls(json.loads(config.HISTORY_FILE.read_text(encoding="utf-8")))
        return cls()

    def save(self) -> None:
        self.purge()
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        config.HISTORY_FILE.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")

    def purge(self, ttl_days: int = config.HISTORY_TTL_DAYS) -> None:
        limit = (date.today() - timedelta(days=ttl_days)).isoformat()
        p = self.data["participations"]
        for k in [k for k, v in p.items() if v.get("last", "") < limit]:
            del p[k]
        self.data["events"] = [e for e in self.data["events"] if e.get("date", "") >= limit]
        self.data["domains"] = {d: v for d, v in self.data["domains"].items() if v >= limit}
        self.data["pages"] = {d: v for d, v in self.data["pages"].items() if v >= limit}

    # ---------- participations ----------
    def should_play(self, key: str, daily: bool = False, weekly: bool = False) -> bool:
        entry = self.data["participations"].get(key)
        if not entry:
            return True
        status, last = entry.get("status"), entry.get("last", "")
        if status in ("skipped", "failed"):
            # on retente un échec ou un concours ignoré au bout de 7 jours (le site a pu changer)
            return last <= (date.today() - timedelta(days=7)).isoformat()
        if daily:
            return last < _today()
        if weekly:
            return last <= (date.today() - timedelta(days=7)).isoformat()
        return False

    def record(self, key: str, status: str, *, organizer: str = "", url: str = "",
               reason: str = "", prize: str = "", value: int | None = None) -> None:
        p = self.data["participations"].setdefault(key, {"first": _today(), "count": 0})
        p.update(status=status, last=_today(), organizer=organizer, reason=reason, prize=prize[:160],
                 value=value)
        if status == "entered":
            p["count"] = p.get("count", 0) + 1
            for d in {_domain(url)} | ({organizer.lower()} if "." in organizer else set()):
                if d:
                    self.data["domains"][d] = _today()
            if url:
                self.data["pages"][page_key(url)] = _today()
        self.event(status, key=key, organizer=organizer, reason=reason)

    def page_played(self, url: str, daily: bool = False, weekly: bool = False) -> bool:
        last = self.data["pages"].get(page_key(url))
        if not last:
            return False
        if daily:
            return last == _today()
        if weekly:
            return last > (date.today() - timedelta(days=7)).isoformat()
        return True

    def remember_domain(self, url: str) -> None:
        d = _domain(url)
        if d:
            self.data["domains"][d] = _today()

    def event(self, kind: str, **info) -> None:
        self.data["events"].append({"date": _today(), "time": datetime.now().strftime("%H:%M"),
                                    "kind": kind, **info})

    def add_win(self, **info) -> None:
        self.data["wins"].append({"date": _today(), **info})
        self.event("win", **info)

    def known_domain(self, domain: str) -> bool:
        domain = domain.lower().removeprefix("www.")
        for d in self.data["domains"]:
            d = d.removeprefix("www.")
            if domain == d or domain.endswith("." + d) or d.endswith("." + domain):
                return True
        return False

    def week_events(self) -> list[dict]:
        limit = (date.today() - timedelta(days=7)).isoformat()
        return [e for e in self.data["events"] if e.get("date", "") > limit]


def _domain(url: str) -> str:
    try:
        host = urlparse(url).hostname or ""
    except ValueError:
        return ""
    return host.lower().removeprefix("www.")


def page_key(url: str) -> str:
    """Adresse de la page sans paramètres de suivi, pour reconnaître un même concours."""
    u = urlparse(url)
    return f"{(u.hostname or '').removeprefix('www.')}{u.path.rstrip('/')}"
