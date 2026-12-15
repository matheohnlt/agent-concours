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
