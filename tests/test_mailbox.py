from agent.mailbox import classify, confirm_links, _imap_utf7
from agent.storage import History


def hist():
    h = History()
    h.data["domains"]["boulanger.com"] = "2030-01-01"
    return h


def test_classify():
    h = hist()
    assert classify("jeux@boulanger.com", "Félicitations, vous avez gagné !", "Votre lot sera expédié", h) == "win"
    assert classify("info@arnaque.xyz", "Vous avez gagné un iPhone", "cliquez", h) == "suspect"
    assert classify("jeux@news.boulanger.com", "Confirmez votre participation", "cliquez sur le lien", h) == "confirm"
    assert classify("promo@shop.fr", "Tentez de gagner une PS5", "jouez vite", h) == "ads"
    assert classify("jeux@boulanger.com", "Gagnez un iPhone 17 !", "participez", h) == "ads"


def test_confirm_links_only_known():
    h = hist()
    html = '<a href="https://jeu.boulanger.com/confirm?t=1">ok</a><a href="https://evil.xyz/confirm">x</a>'
    assert confirm_links("jeux@boulanger.com", "", html, h) == ["https://jeu.boulanger.com/confirm?t=1"]


def test_utf7():
    assert _imap_utf7("Concours/Gagné") == "Concours/Gagn&AOk-"


def test_imap_flow_with_fake_server(monkeypatch):
    """Simule un serveur IMAP GMX : tri d'un mail de gain et d'une pub."""
    import agent.mailbox as mb
    win = (b"From: Jeux <jeux@boulanger.com>\r\nSubject: =?utf-8?q?F=C3=A9licitations_vous_avez_gagn=C3=A9?=\r\n"
           b"Content-Type: text/plain; charset=utf-8\r\n\r\nVotre lot sera expedie.")
    ad = b"From: promo@shop.fr\r\nSubject: Promo\r\n\r\nSoldes"
    calls, alerts = [], []

    class FakeIMAP:
        def __init__(self, host, port): calls.append(("connect", host, port))
        def login(self, a, p): calls.append(("login", a))
        def create(self, f): calls.append(("create", f))
        def select(self, f): return "OK", [b"2"]
        def uid(self, cmd, *a):
            calls.append((cmd,) + a)
            if cmd == "search": return "OK", [b"1 2"]
            if cmd == "fetch": return "OK", [(b"x", win if a[0] == b"1" else ad)]
            return "OK", [b""]
        def expunge(self): pass
        def list(self): return "OK", [b'(\\HasNoChildren \\Trash) "/" "Corbeille"']
        def logout(self): pass

    monkeypatch.setattr(mb.imaplib, "IMAP4_SSL", FakeIMAP)
    monkeypatch.setattr(mb.notify, "alert", lambda *a, **k: alerts.append(a[0]) or True)
    monkeypatch.setenv("MAIL_ADDRESS", "concours@gmx.fr")
    monkeypatch.setenv("MAIL_PASSWORD", "x")
    h = hist()
    with mb.Mailbox(h) as box:
        stats = box.process_inbox()
        box.purge_ads()
    assert stats["win"] == 1 and stats["ads"] == 1 and len(alerts) == 1
    assert ("connect", "imap.gmx.com", 993) in calls
    assert ("MOVE", b"1", '"Concours Gagn&AOk-"') in calls
    assert ("MOVE", b"2", '"Concours Pubs"') in calls
    assert any(c[0] == "MOVE" and c[2] == '"Corbeille"' for c in calls)
