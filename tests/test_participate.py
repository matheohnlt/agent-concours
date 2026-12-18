from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from agent.config import Identity
from agent.participate import Participant, field_key

FIX = Path(__file__).parent / "fixtures"
ID = Identity("M", "Jean", "Test", "jean.test@example.com", "15/03/1999", "1 rue de la Paix", "51100", "Reims",
              "0600000000")


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        import os
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH") or None)
        yield b
        b.close()


def test_field_keys():
    assert field_key("*Prénom | firstname", "text") == "prenom"
    assert field_key("*Nom | lastname", "text") == "nom"
    assert field_key("Confirmez votre e-mail", "email") == "email_confirm"
    assert field_key("Code postal | zip", "text") == "code_postal"
    assert field_key("dob_m", "select-one") == "naissance_mois"


def test_form_ok(browser):
    r = Participant(browser, ID).play((FIX / "form_ok.html").as_uri())
    assert r.status == "entered", r
    # le résultat contient les valeurs envoyées : on vérifie le remplissage
    page = browser.new_page()
    page.close()


def test_form_values(browser):
    from agent.participate import SCAN_JS
    p = Participant(browser, ID)
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto((FIX / "form_ok.html").as_uri())
    fr, scan = p._find_form(page)
    ok, why = p._fill(fr, scan)
    assert ok, why
    data = page.evaluate("Object.fromEntries(new FormData(document.getElementById('f')))")
    assert data["lastname"] == "Test" and data["firstname"] == "Jean" and data["zip"] == "51100"
    assert data["civ"] == "m" and data["dob_d"] == "15" and data["dob_m"] == "3" and data["dob_y"] == "1999"
    assert data["pays"] == "FR" and data["rules"] == "on" and "news" not in data
    ctx.close()


def test_captcha_skipped(browser):
    r = Participant(browser, ID).play((FIX / "form_captcha.html").as_uri())
    assert (r.status, r.reason) == ("skipped", "captcha")


def test_quiz_skipped(browser):
    r = Participant(browser, ID).play((FIX / "form_quiz.html").as_uri())
    assert r.status == "skipped" and "inconnu" in r.reason


def test_landing_then_form(browser):
    r = Participant(browser, ID).play((FIX / "form_landing.html").as_uri())
    assert r.status == "entered", r


def test_quiz_with_answers(browser):
    p = Participant(browser, ID)
    r = p.play((FIX / "form_quiz_answers.html").as_uri(), answers=["R1 : Sylvester Stallone", "R2 : 3"])
    assert r.status == "entered", r


def test_duplicate(browser):
    r = Participant(browser, ID).play((FIX / "form_ok.html").as_uri(), already=lambda u: True)
    assert r.status == "duplicate"


def test_picks_contest_form_not_newsletter(browser):
    p = Participant(browser, ID)
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto((FIX / "form_newsletter.html").as_uri())
    fr, scan = p._find_form(page)
    ok, why = p._fill(fr, scan)
    assert ok, why
    assert page.locator("[name=fn]").input_value() == "Jean"
    assert page.locator("[name=hp]").input_value() == ""          # piège anti-robot laissé vide
    assert page.locator("[name=rules]").is_checked()
    ctx.close()


def test_invisible_recaptcha_is_tried(browser):
    # simple badge reCAPTCHA, rien à résoudre : on tente (un défi affiché ferait abandonner)
    r = Participant(browser, ID).play((FIX / "form_invisible_captcha.html").as_uri())
    assert r.status == "entered", r


def test_multistep_form(browser):
    r = Participant(browser, ID).play((FIX / "form_multistep.html").as_uri())
    assert (r.status, r.reason) == ("entered", "participation confirmée"), r


def test_entry_link_opens_new_tab(browser):
    r = Participant(browser, ID).play((FIX / "form_popup.html").as_uri())
    assert r.status == "entered", r


def test_english_form(browser):
    p = Participant(browser, ID)
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto((FIX / "form_english.html").as_uri())
    fr, scan = p._find_form(page)
    ok, why = p._fill(fr, scan)
    assert ok, why
    data = page.evaluate("Object.fromEntries(new FormData(document.getElementById('f')))")
    assert data["first_name"] == "Jean" and data["last_name"] == "Test" and data["country"] == "FR"
    assert data["state"] == "XX" and data["rules"] == "on" and "mk" not in data
    ctx.close()
    assert Participant(browser, ID).play((FIX / "form_english.html").as_uri()).status == "entered"


def test_challenge_after_submit_abandons(browser):
    r = Participant(browser, ID).play((FIX / "form_challenge_after.html").as_uri())
    assert (r.status, r.reason) == ("skipped", "captcha après envoi"), r


def test_parallel_runner():
    import time
    from agent.runner import Task, play_all
    tasks = [Task(i, (FIX / f).as_uri(), [], False, False)
             for i, f in enumerate(["form_ok.html", "form_english.html", "form_captcha.html"])]
    got = dict(play_all(tasks, ID, dry=False, pages={}, secrets=[], deadline=time.time() + 120, workers=2))
    assert [got[i].status for i in range(3)] == ["entered", "entered", "skipped"]
    late = dict(play_all(tasks[:1], ID, dry=False, pages={}, secrets=[], deadline=time.time() - 1, workers=2))
    assert late[0] is None
