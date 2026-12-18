"""Point d'entrée.

  python -m agent.main run        # passage quotidien : collecte, filtre, participation, boîte mail
  python -m agent.main mail       # tri de la boîte mail seul (plusieurs fois par jour)
  python -m agent.main summary    # résumé de la semaine (affiché, et envoyé par mail si configuré)
  python -m agent.main preview    # affiche les concours retenus, sans participer
  python -m agent.main test-alerte  # envoie un mail de test sur l'adresse principale
Options : --dry-run (remplit les formulaires sans les envoyer), --limit N
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
from collections import Counter
from datetime import date, timedelta

from . import config, filtering, log, notify
from .sources import SOURCES
from .sources.ledemondujeu import is_open
from .storage import History

LOG = log.get()


SOURCE_COUNTS: dict[str, int] = {}


def collect() -> list[tuple]:
    contests = []
    for fetch in SOURCES:
        name = fetch.__module__.rsplit(".", 1)[-1]
        try:
            got = fetch()
        except Exception as e:  # noqa: BLE001 - une source en panne ne bloque pas les autres
            LOG.error("source %s en échec : %s", name, e)
            got = []
        SOURCE_COUNTS[name] = len(got)
        contests += got
    kept = []
    reasons = Counter()
    for c in contests:
        if not is_open(c):
            continue
        v = filtering.evaluate(c)
        if v.keep:
            kept.append((c, v))
        else:
            reasons[v.reason.split(" :")[0]] += 1
    kept.sort(key=lambda cv: filtering.score(cv[1]), reverse=True)
    LOG.info("%d concours trouvés, %d retenus. Écartés : %s", len(contests), len(kept), dict(reasons.most_common(6)))
    return kept


def cmd_preview(args) -> int:
    for c, v in collect()[: args.limit]:
        est = " (estimé)" if v.estimated else ""
        print(f"[{v.category}] {v.value} €{est} | {c.organizer} | {v.prize[:80]} | fin {c.end_date} | {c.url}")
    return 0


def cmd_run(args) -> int:
    from .runner import Task, play_all

    ident = config.load_identity()
    secrets = ident.secrets() + [config.mail_credentials()[1]] + list(config.callmebot_credentials())
    log.register_secrets(secrets)
    dry = args.dry_run or not ident.is_complete
    if not ident.is_complete:
        LOG.warning("identité incomplète dans les secrets GitHub : mode test à blanc (aucun envoi)")
    hist = History.load()
    if not args.force and not dry and _full_run_done_today(hist):
        # créneau de rattrapage : le passage du jour a déjà eu lieu, on économise les minutes GitHub
        LOG.info("passage complet déjà fait aujourd'hui : tri des mails seulement")
        return cmd_mail(args, hist) if not args.no_mail else 0
    todo = [(c, v) for c, v in collect() if hist.should_play(c.key, c.is_daily, c.is_weekly)]
    todo, twins = dedupe(todo)
    todo = todo[: args.limit]
    LOG.info("%d concours à jouer aujourd'hui (%d navigateurs en parallèle)", len(todo), config.WORKERS)
    _health_alerts(hist)
    stats = Counter()
    reasons = Counter()
    # le dépôt est privé : 2 000 minutes GitHub par mois. Le premier passage du jour a droit à
    # MAX_RUN_MINUTES, les créneaux de rattrapage à CATCHUP_RUN_MINUTES seulement.
    catchup = any(e.get("kind") == "run" and e.get("date") == date.today().isoformat() for e in hist.data["events"])
    minutes = config.CATCHUP_RUN_MINUTES if catchup and not args.force else config.MAX_RUN_MINUTES
    deadline = time.time() + minutes * 60
    tasks = [Task(i, c.url, c.answers, c.is_daily, c.is_weekly) for i, (c, v) in enumerate(todo)]
    for idx, r in play_all(tasks, ident, dry=dry, pages=hist.data["pages"], secrets=secrets,
                           deadline=deadline, workers=config.WORKERS):
        c, v = todo[idx]
        if r is None:
            stats["reporté"] += 1
            continue
        stats[r.status] += 1
        if r.status in ("skipped", "failed"):
            reasons[r.reason.split(" (")[0][:50]] += 1
        LOG.info("%-8s %s | %s | %s", r.status, c.organizer, v.prize[:60], r.reason)
        if (dry and r.status == "skipped" and "test à blanc" in r.reason) or r.status == "duplicate":
            continue   # rien n'a été envoyé : on n'enregistre pas
        if r.status == "entered" and hist.page_played(r.final_url, c.is_daily, c.is_weekly):
            stats["doublon parallèle"] += 1      # même page jouée par un autre navigateur pendant ce passage
        hist.record(c.key, r.status, organizer=c.organizer, url=r.final_url, reason=r.reason,
                    prize=v.prize, value=v.value)
        for t in twins.get(c.key, []):         # le même concours vu sur l'autre annuaire
            hist.data["participations"][t] = dict(hist.data["participations"][c.key])
        if r.status == "won":
            hist.add_win(organizer=c.organizer, prize=v.prize, value=v.value, url=r.final_url)
            notify.alert(f"🎉 Instant gagnant chez {c.organizer}",
                         f"La page du concours affiche « gagné » !\nLot : {v.prize[:150]}\nPage : {r.final_url}\n"
                         f"Un mail de confirmation devrait arriver dans la boîte dédiée.")
        if sum(stats.values()) % 25 == 0:
            hist.save()                          # sauvegarde régulière si le job est coupé
    if stats["reporté"]:
        LOG.info("durée maximale atteinte : %d concours seront joués au prochain passage", stats["reporté"])
    hist.event("run", **{k: int(n) for k, n in stats.items()}, sources=dict(SOURCE_COUNTS),
               top_reasons=dict(reasons.most_common(5)), full=not dry and len(todo) > 0)
    tried = stats["entered"] + stats["failed"] + stats["won"]
    if not dry and tried >= 5 and stats["entered"] + stats["won"] == 0:
        _alert_once(hist, "zero_entries", "Aucune participation réussie aujourd'hui",
                    f"{tried} tentatives, aucune réussie. Causes principales : {dict(reasons.most_common(3))}.\n"
                    f"Les sites bloquent peut-être les serveurs GitHub. Rien à faire de ton côté, Claude regardera.")
    hist.save()
    LOG.info("bilan du passage : %s", dict(stats))
    if not args.no_mail:
        cmd_mail(args, hist)
    return 0


def _org_key(org: str) -> str:
    o = filtering.norm(org).removeprefix("www.")
    o = re.sub(r"\.(fr|com|net|org|eu|be|bzh|gr|io|co\.uk)$", "", o)
    return re.sub(r"[^a-z0-9]", "", o)[:6]


def dedupe(todo: list[tuple]) -> tuple[list[tuple], dict[str, list[str]]]:
    """Un même concours listé sur deux annuaires (même organisateur, même date de fin) n'est joué qu'une fois.

    Renvoie la liste à jouer et, pour chaque concours gardé, les clés de ses jumeaux (enregistrés avec lui).
    """
    seen: dict[tuple, str] = {}
    twins: dict[str, list[str]] = {}
    out = []
    for c, v in todo:
        k = (_org_key(c.organizer), c.end_date)
        first = seen.get(k)
        if first and k[0] and c.end_date and not first.startswith(c.source + ":"):
            twins.setdefault(first, []).append(c.key)
            continue
        seen.setdefault(k, c.key)
        out.append((c, v))
    return out, twins


def _full_run_done_today(hist: History) -> bool:
    """Un passage a déjà joué aujourd'hui sans être coupé par la durée maximale."""
    today = date.today().isoformat()
    return any(e.get("kind") == "run" and e.get("date") == today and e.get("full") and not e.get("reporté")
               for e in hist.data["events"])


def _alert_once(hist: History, key: str, subject: str, text: str, every_days: int = 3) -> None:
    """Évite de spammer : une même alerte au plus tous les `every_days` jours."""
    last = hist.data.setdefault("alerts", {}).get(key, "")
    if last and last > (date.today() - timedelta(days=every_days)).isoformat():
        return
    if notify.alert(subject, text):
        hist.data["alerts"][key] = date.today().isoformat()


def _health_alerts(hist: History) -> None:
    # contestgirl peut légitimement n'avoir aucun concours ouvert à l'international certains jours
    dead = [n for n, k in SOURCE_COUNTS.items() if k == 0 and n != "contestgirl"]
    if dead:
        _alert_once(hist, "source_" + "_".join(dead), "Un annuaire de concours ne répond plus",
                    f"Aucun concours récupéré sur : {', '.join(dead)}. Le site a peut-être changé ou bloque "
                    f"les serveurs GitHub. L'agent continue avec les autres. Rien à faire de ton côté.")


def cmd_mail(args, hist: History | None = None) -> int:
    from .mailbox import Mailbox

    addr, pwd = config.mail_credentials()
    if not addr or not pwd:
        LOG.warning("boîte mail non configurée : étape ignorée")
        return 0
    log.register_secrets([pwd] + list(config.callmebot_credentials()))
    hist = hist or History.load()
    try:
        with Mailbox(hist) as mb:
            mb.process_inbox()
            mb.purge_ads()
    except Exception as e:  # noqa: BLE001
        LOG.error("boîte mail en échec : %s", type(e).__name__)
        hist.event("mail_error", reason=type(e).__name__)
    hist.save()
    return 0


def cmd_summary(args, hist: History | None = None) -> int:
    hist = hist or History.load()
    ev = hist.week_events()
    c = Counter(e["kind"] for e in ev)
    runs = [e for e in ev if e["kind"] == "run"]
    since = (date.today() - timedelta(days=7)).isoformat()
    wins = [w for w in hist.data["wins"] if w["date"] > since]
    reasons = Counter(e.get("reason", "") for e in ev if e["kind"] in ("skipped", "failed"))
    top = ", ".join(f"{r} ({n})" for r, n in reasons.most_common(3) if r)
    msg = (f"📊 Résumé de la semaine – agent concours\n"
           f"Participations réussies : {c['entered']}\n"
           f"Concours ignorés : {c['skipped']} · échecs : {c['failed']}\n"
           f"Passages effectués : {len(runs)}/7\n"
           f"Gains détectés : {len(wins)}\n"
           f"Mails suspects : {c['suspect']}\n")
    if top:
        msg += f"Principales raisons d'abandon : {top}\n"
    if len(runs) < 5:
        msg += "⚠️ L'agent a peu tourné cette semaine, à vérifier sur GitHub (onglet Actions).\n"
    notify.alert("Résumé de la semaine", msg)
    return 0


def cmd_test_alert(args) -> int:
    log.register_secrets([config.mail_credentials()[1]] + list(config.callmebot_credentials()))
    ok = notify.alert("✅ Test d'alerte", "Si tu lis ce mail, l'agent concours saura te prévenir quand tu gagnes.")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="agent")
    ap.add_argument("command", choices=["run", "mail", "summary", "preview", "test-alerte"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-mail", action="store_true")
    ap.add_argument("--limit", type=int, default=config.MAX_PARTICIPATIONS_PER_RUN)
    ap.add_argument("--force", action="store_true", help="rejouer même si le passage du jour est fait")
    args = ap.parse_args(argv)
    return {"run": cmd_run, "mail": cmd_mail, "summary": cmd_summary, "preview": cmd_preview, "test-alerte": cmd_test_alert}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
