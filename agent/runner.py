"""Participations en parallèle : plusieurs navigateurs Chromium jouent en même temps.

Chaque processus a son propre navigateur. Le processus principal garde seul l'historique et reçoit
les résultats au fil de l'eau (un gain est donc signalé dès qu'il arrive, pas en fin de passage).
"""
from __future__ import annotations

import multiprocessing as mp
import os
import time
from dataclasses import dataclass
from typing import Iterator

from . import log
from .config import Identity

_STATE: dict = {}


@dataclass
class Task:
    idx: int
    url: str
    answers: list[str]
    daily: bool
    weekly: bool


def _init(ident: Identity, dry: bool, pages: dict, secrets: list[str], deadline: float) -> None:
    from playwright.sync_api import sync_playwright

    from .participate import Participant
    from .storage import History

    log.register_secrets(secrets)
    pw = sync_playwright().start()
    browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
    _STATE.update(pw=pw, browser=browser, player=Participant(browser, ident, dry_run=dry),
                  hist=History({"pages": dict(pages)}), deadline=deadline)


def _play(task: Task):
    if time.time() > _STATE["deadline"]:
        return task.idx, None                      # plus le temps : sera joué au prochain passage
    hist = _STATE["hist"]
    r = _STATE["player"].play(task.url, answers=task.answers,
                              already=lambda u: hist.page_played(u, task.daily, task.weekly))
    if r.status == "entered":                      # évite qu'un même processus rejoue la même page
        hist.data["pages"][_page_key(r.final_url)] = time.strftime("%Y-%m-%d")
    return task.idx, r


def _page_key(url: str) -> str:
    from .storage import page_key
    return page_key(url)


def play_all(tasks: list[Task], ident: Identity, *, dry: bool, pages: dict, secrets: list[str],
             deadline: float, workers: int) -> Iterator[tuple[int, object]]:
    """Renvoie (idx, Result ou None si le temps est écoulé), dans l'ordre d'arrivée."""
    if workers <= 1:
        _init(ident, dry, pages, secrets, deadline)
        try:
            for t in tasks:
                yield _play(t)
        finally:
            _close()
        return
    ctx = mp.get_context("spawn")
    with ctx.Pool(workers, initializer=_init, initargs=(ident, dry, pages, secrets, deadline)) as pool:
        yield from pool.imap_unordered(_play, tasks, chunksize=1)


def _close() -> None:
    try:
        _STATE["browser"].close()
        _STATE["pw"].stop()
    except Exception:  # noqa: BLE001
        pass
    _STATE.clear()
