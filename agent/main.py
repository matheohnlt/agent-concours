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
import sys
from collections import Counter
from datetime import date, timedelta

from . import config, filtering, log, notify
from .sources import SOURCES
from .sources.ledemondujeu import is_open
from .storage import History

LOG = log.get()


def collect() -> list[tuple]:
    contests = []
    for fetch in SOURCES:
        try:
            contests += fetch()
        except Exception as e:  # noqa: BLE001 - une source en panne ne bloque pas les autres
            LOG.error("source en échec : %s", e)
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
    from playwright.sync_api import sync_playwright

    from .participate import Participant

    ident = config.load_identity()
    log.register_secrets(ident.secrets() + [config.gmail_credentials()[1]] + list(config.callmebot_credentials()))
    dry = args.dry_run or not ident.is_complete
    if not ident.is_complete:
        LOG.warning("identité incomplète dans les secrets GitHub : mode test à blanc (aucun envoi)")
    hist = History.load()
    todo = [(c, v) for c, v in collect() if hist.should_play(c.key, c.is_daily, c.is_weekly)]
    LOG.info("%d concours à jouer aujourd'hui", len(todo))
    stats = Counter()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
        player = Participant(browser, ident, dry_run=dry)
        for c, v in todo[: args.limit]:
            r = player.play(c.url, already=lambda u, c=c: hist.page_played(u, c.is_daily, c.is_weekly),
                            answers=c.answers)
            stats[r.status] += 1
            LOG.info("%-8s %s | %s | %s", r.status, c.organizer, v.prize[:60], r.reason)
            if (dry and r.status == "skipped" and "test à blanc" in r.reason) or r.status == "duplicate":
                continue   # rien n'a été envoyé : on n'enregistre pas
            hist.record(c.key, r.status, organizer=c.organizer, url=r.final_url, reason=r.reason,
                        prize=v.prize, value=v.value)
            if r.status == "won":
                hist.add_win(organizer=c.organizer, prize=v.prize, value=v.value, url=r.final_url)
                notify.alert(f"🎉 Instant gagnant chez {c.organizer}",
                             f"La page du concours affiche « gagné » !\nLot : {v.prize[:150]}\nPage : {r.final_url}\n"
                             f"Un mail de confirmation devrait arriver dans la boîte dédiée.")
        browser.close()
    hist.event("run", **{k: int(n) for k, n in stats.items()})
    hist.save()
    LOG.info("bilan du passage : %s", dict(stats))
    if not args.no_mail:
        cmd_mail(args, hist)
    return 0


def cmd_mail(args, hist: History | None = None) -> int:
    from .mailbox import Mailbox

    addr, pwd = config.gmail_credentials()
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
    log.register_secrets([config.gmail_credentials()[1]] + list(config.callmebot_credentials()))
    ok = notify.alert("✅ Test d'alerte", "Si tu lis ce mail, l'agent concours saura te prévenir quand tu gagnes.")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="agent")
    ap.add_argument("command", choices=["run", "mail", "summary", "preview", "test-alerte"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-mail", action="store_true")
    ap.add_argument("--limit", type=int, default=config.MAX_PARTICIPATIONS_PER_RUN)
    args = ap.parse_args(argv)
    return {"run": cmd_run, "mail": cmd_mail, "summary": cmd_summary, "preview": cmd_preview, "test-alerte": cmd_test_alert}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
