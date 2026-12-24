import os
import tempfile
from pathlib import Path

from muisti.core import Core, data_dir


def test_roundtrip():
    tmp = Path(tempfile.mkdtemp())
    core = Core(str(tmp / "c.anki2"))
    deck = core.create_deck("Spanisch::Verben")
    nid = core.add_note("Basic", "Spanisch::Verben", {"Front": "hablar", "Back": "sprechen"}, ["verb"])

    assert core.stats()["due_today"] == 1
    card = core.next_card(deck)
    assert "hablar" in card["question"] and "sprechen" in card["answer"]
    assert len(card["buttons"]) == 4
    core.answer(card["card_id"], 3)
    ov = core.overview()
    assert ov["past"][-1] == 1 and ov["streak"] == 1, ov
    assert core.search("deck:Spanisch")[0]["reps"] == 1

    core.update_note(nid, {"Back": "reden"}, ["verb", "a1"])
    assert list(core.get_note(nid)["fields"].values())[1] == "reden"
    assert core.undo()  # undo the update

    out = str(tmp / "x.apkg")
    core.export_deck(out, deck)
    core.delete_notes([nid])
    assert core.search("") == []
    assert "1 neu" in core.import_file(out)
    core._close()


def test_data_dir_moves_betteranki_folder():
    tmp = Path(tempfile.mkdtemp())
    saved = dict(os.environ)
    os.environ.pop("MUISTI_DIR", None)
    os.environ["HOME"] = os.environ["USERPROFILE"] = os.environ["APPDATA"] = str(tmp)
    try:
        base = data_dir().parent
        (base / "Muisti").rmdir()  # first start after the rename: only the old folder exists
        (base / "BetterAnki").mkdir()
        (base / "BetterAnki" / "collection.anki2").write_text("x")
        d = data_dir()
        assert d.name == "Muisti" and (d / "collection.anki2").read_text() == "x"
        assert not (base / "BetterAnki").exists()
        (base / "BetterAnki").mkdir()  # both exist: leave the old one alone
        assert data_dir() == d and (base / "BetterAnki").exists()
    finally:
        os.environ.clear()
        os.environ.update(saved)


def test_language():
    path = str(Path(tempfile.mkdtemp()) / "c.anki2")
    core = Core(path)
    assert core.language() is None
    core.set_language("es")  # Anki's own strings follow, the collection stays usable
    assert core._col.tr.statistics_reviews(reviews=3) == "⁨3⁩ repasos"
    core.create_deck("Verbos")
    core._close()
    core = Core(path)  # remembered across restarts
    assert core.language() == "es" and core._col.tr.statistics_reviews(reviews=3) == "⁨3⁩ repasos"
    core.set_language("de")
    core._close()


def test_review_more_menu():
    core = Core(str(Path(tempfile.mkdtemp()) / "c.anki2"))
    deck = core.create_deck("Mehr")
    core.add_note("Basic", "Mehr", {"Front": "a", "Back": "b"}, [])
    card = core.next_card(deck)
    assert card["flag"] == 0 and card["home_deck_id"] == deck
    core.flag([card["card_id"]], 3)
    assert core.next_card(deck)["flag"] == 3
    core.set_due_date([card["card_id"]], "3")
    assert core.next_card(deck) is None  # a review card in 3 days
    core.forget_cards([card["card_id"]])
    assert core.next_card(deck)["card_id"] == card["card_id"]
    core.answer(card["card_id"], 3)
    info = core.card_info(card["card_id"])
    assert info["deck"] == "Mehr" and info["reviews"] == 1 and info["revlog"][0]["button"] == 3


def test_time_estimate():
    """Due cards by their own days, new cards by first days; same numbers as in ui/src/web/sched.test.js."""
    core = Core(str(Path(tempfile.mkdtemp()) / "c.anki2"))
    deck = core.create_deck("D")
    for i in range(5):
        core.add_note("Basic", "D", {"Front": f"q{i}", "Back": "a"}, [])
    db, sched = core._col.db, core._col.sched
    a, b, c = db.list("select id from cards order by id limit 3")
    assert core._due_secs() == 5 * 30  # no history yet
    db.execute(f"update cards set type = 2, queue = 2, due = ?, ivl = 3 where id in ({a},{b},{c})", sched.today)
    for n, (cid, ago, secs, ease) in enumerate([
        (a, 5, 30, 3), (a, 5, 30, 3), (a, 3, 40, 1), (a, 3, 20, 3),
        (b, 5, 20, 3), (b, 3, 10, 3), (b, 2, 0, 0), (c, 5, 40, 3),
    ]):
        db.execute("insert into revlog values (?,?,0,?,1,1,2500,?,1)",
                   (sched.day_cutoff - ago * 86400 - 3600) * 1000 + n, cid, ease, secs * 1000)
    assert core._due_secs() == 2 * 40 + 60 + 10 + 35
    assert core.overview()["minutes"] == 3
    core.set_archived(deck, True)
    assert core._due_secs() == 0
    core._close()


if __name__ == "__main__":
    test_roundtrip()
    test_data_dir_moves_betteranki_folder()
    test_language()
    test_review_more_menu()
    test_time_estimate()
    print("ok")


def test_push_if_dirty():
    """The desktop sends local changes within seconds, and makes no request while nothing is pending."""
    import json

    from muisti import cloud, core as coremod

    tmp = Path(tempfile.mkdtemp())
    real = coremod.data_dir, cloud._http, cloud.Account.token
    coremod.data_dir = lambda: tmp
    calls = []
    cloud._http = lambda m, p, *a, **k: calls.append(p) or []
    cloud.Account.token = lambda self: "t"
    try:
        core = Core(str(tmp / "c.anki2"))
        core.add_note("Basic", "Default", {"Front": "a", "Back": "b"}, [])
        assert core._push_if_dirty() == 0 and not calls  # no account / never fully synced: the full sync does it
        (tmp / "account.json").write_text(json.dumps({"user_id": "u", "device": "d", "last_usn": 5, "email": "x"}))
        core._col.set_config(cloud.LINKED, "u")
        assert core._push_if_dirty() > 0 and "/rest/v1/notes" in calls
        n = len(calls)
        assert core._push_if_dirty() == 0 and len(calls) == n
    finally:
        coremod.data_dir, cloud._http, cloud.Account.token = real
