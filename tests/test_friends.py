"""Friends (supabase/migrations/*_friends.sql, Core.friends / share_deck / take_deck) with three accounts:
strangers see nothing, every switch works both ways, codes work once, progress and private tags stay home.

Needs a LOCAL Supabase, never the real project: it creates accounts and wipes nothing.
  supabase start  (with this repo's migrations), then
  MUISTI_LOCAL_URL=http://127.0.0.1:54321 MUISTI_LOCAL_KEY=<publishable key> python tests/test_friends.py
"""

import os
import secrets
import sys
import tempfile
import time
from pathlib import Path

URL, KEY = os.environ.get("MUISTI_LOCAL_URL"), os.environ.get("MUISTI_LOCAL_KEY")
if not URL:
    print("test_friends: skipped (MUISTI_LOCAL_URL not set)")
    sys.exit(0)
assert "127.0.0.1" in URL or "localhost" in URL, "local Supabase only"

os.environ["MUISTI_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from muisti import cloud  # noqa: E402
from muisti.core import Core  # noqa: E402

cloud.URL, cloud.KEY = URL, KEY
ON = dict.fromkeys(["online", "activity", "time", "retention", "cards", "hours", "decks", "sent", "exams"], True)


def fails(fn, text=""):
    try:
        fn()
    except Exception as e:
        assert text in str(e), e
        return
    raise AssertionError("should have failed")


def person(name):
    d = Path(tempfile.mkdtemp())
    acc = cloud.Account(d)
    core = Core(str(d / "collection.anki2"))
    core._cloud = lambda: acc
    assert acc.register(f"{name}-{secrets.token_hex(4)}@muisti.test", "geheim-123"), "local signup signs in directly"
    core.save_features({**core.features(), "friends": True, "exams": True})
    return core


def add(core, deck, front, tags=()):
    nid = core.add_note("Basic", deck, {"Front": front, "Back": "x"}, list(tags))
    return nid["id"] if isinstance(nid, dict) else nid


a, b, c = person("anna"), person("ben"), person("cleo")
for i in range(3):
    add(a, "Bio::Zelle", f"Zelle {i}", ["Quelle::Skript", "Meldung::falsch", "Claude-Eingang"] if i == 0 else ["Quelle::Skript"])
add(a, "Geheim::Tief", "privat")
add(a, "Alt", "archiviert")
Path(a.media_dir(), "bild.png").write_bytes(b"\x89PNG-test")
a.add_note("Basic", "Bio", {"Front": 'mit Bild <img src="bild.png">', "Back": "y"}, [])
ids = {d["name"]: d["id"] for d in a._flat_decks()}
a.set_archived(ids["Alt"], True)
a.set_deck_color(ids["Bio"], "#a8c8f0")
a.set_exam(ids["Bio"], "2099-01-01")
for _ in range(2):
    card = a.next_card(ids["Bio"])
    a.answer(card["card_id"], 4)
for x in (a, b, c):
    x.cloud_sync()

# nothing without a profile; then the invite
assert a.friends("state")["profile"] is None
fails(lambda: a.friends("invite"), "Namen")
fails(lambda: a.friends("save_profile", {"p_name": "  ", "p_shares": {}}), "Namen")
a.friends("save_profile", {"p_name": " Anna\n ", "p_shares": ON})
inv = a.friends("invite")
assert len(inv["code"]) == 12
assert b.friends("peek", {"p_code": inv["code"].lower()[:4] + "-" + inv["code"][4:]}) == {"name": "Anna", "own": False, "connected": False}
assert a.friends("peek", {"p_code": inv["code"]})["own"]
fails(lambda: b.friends("accept", {"p_code": inv["code"]}), "Namen")  # no consent yet
b.friends("save_profile", {"p_name": "Ben", "p_shares": ON})
c.friends("save_profile", {"p_name": "Cleo", "p_shares": ON})
fails(lambda: a.friends("accept", {"p_code": inv["code"]}), "gilt nicht mehr")  # not oneself
fid = b.friends("accept", {"p_code": inv["code"]})
fails(lambda: c.friends("accept", {"p_code": inv["code"]}), "gilt nicht mehr")  # once
fails(lambda: c.friends("peek", {"p_code": "AAAAAAAAAAAA"}), "gilt nicht mehr")  # same words as used
gone = a.friends("invite")
a.friends("revoke_invite", {"p_id": gone["id"]})
fails(lambda: b.friends("peek", {"p_code": gone["code"]}), "gilt nicht mehr")

# a stranger gets nowhere: not through the functions, not at the tables, not at the internal helpers
uid_a = a._cloud().load()["user_id"]
assert c.friends("state")["friends"] == []
fails(lambda: c.friends("compare", {"p_id": fid, "p_days": 7}), "gibt es nicht")
c.friends("mute", {"p_id": fid, "p_mute": True})
c.friends("remove", {"p_id": fid})
assert len(b.friends("state")["friends"]) == 1
tok = c._cloud().token()
for t in ("friend_profiles", "friend_invites", "friendships", "deck_sends"):
    fails(lambda: cloud._http("GET", f"/rest/v1/{t}?select=*", token=tok), "permission denied")
for fn, body in [("friends_stats", {"p_uid": uid_a, "p_days": 7, "p_fields": ["cards"]}), ("friends_shares", {"p_uid": uid_a})]:
    fails(lambda: cloud._http("POST", f"/rest/v1/rpc/{fn}", body, tok), "permission denied")
fails(lambda: cloud._http("POST", "/rest/v1/rpc/friends_state", {}), "")  # not signed in

# the numbers
r = b.friends("compare", {"p_id": fid, "p_days": 30})
them = r["them"]
assert them["activity"]["reviews"] == 2 and them["activity"]["streak"] == 1 and them["activity"]["new"] == 2, them["activity"]
assert len(them["activity"]["daily"]) == 30 and them["activity"]["daily"][-1] == 2 and r["me"]["activity"]["reviews"] == 0
assert them["cards"]["total"] == 6 and sum(them["hours"]["hour"]) == 2 and sum(them["hours"]["weekday"]) == 2
assert them["exams"][0]["name"] == "Bio" and them["retention"]["pct"] is None
decks = {d["name"]: d for d in them["decks"]}
assert set(decks) == {"Bio", "Bio::Zelle", "Geheim", "Geheim::Tief"}, set(decks)  # no archive, no empty Default
assert decks["Bio"]["cards"] == 4 and decks["Bio"]["learned"] == 2 and decks["Bio"]["color"] == "#a8c8f0"
assert uid_a not in str(r) + str(b.friends("state")) and "@" not in str(r) + str(b.friends("state"))

# a hidden deck is gone with its subdecks, and out of its parent's sums
a.friends("save_profile", {"p_name": "Anna", "p_shares": ON, "p_hidden": [ids["Geheim"], ids["Bio::Zelle"]]})
decks = {d["name"]: d for d in b.friends("compare", {"p_id": fid, "p_days": 30})["them"]["decks"]}
assert set(decks) == {"Bio"} and decks["Bio"]["cards"] == 1, decks

# every switch works both ways: whoever turns it off, neither side gets the value
for who in (a, b):
    for k in ON:
        who.friends("save_profile", {"p_name": "Anna" if who is a else "Ben", "p_shares": {**ON, k: False}})
        for viewer in (a, b):
            r = viewer.friends("compare", {"p_id": fid, "p_days": 7})
            assert k not in r["fields"] and k not in r["them"] and k not in r["me"] and (k != "sent" or "sent" not in r), (k, r)
    who.friends("save_profile", {"p_name": "Anna" if who is a else "Ben", "p_shares": ON})
prev = a.friends("compare", {"p_id": None, "p_days": 7})
assert prev["them"]["cards"]["total"] == 6 and "me" not in prev

# online: only after a ping, only while shared
other = lambda core: core.friends("state")["friends"][0]  # noqa: E731
assert not other(b)["online"]
a.friends("ping", {"p_tz": "Asia/Tokyo"})
assert other(b)["online"] and b.friends("ping", {"p_tz": "Europe/Berlin"})["online"] == [fid]
a.friends("save_profile", {"p_name": "Anna", "p_shares": {**ON, "online": False}})
assert not other(b)["online"]
a.friends("save_profile", {"p_name": "Anna", "p_shares": ON})
assert not other(b)["online"]  # the old sign of life was dropped
fails(lambda: a.friends("ping", {"p_tz": "Mars/Base"}))

# "share nothing" with one friend, and the feature switched off
for who in (a, b):
    who.friends("mute", {"p_id": fid, "p_mute": True})
    assert b.friends("compare", {"p_id": fid, "p_days": 7})["them"] == {} and "activity" not in other(a)
    who.friends("mute", {"p_id": fid, "p_mute": False})
a.save_features({**a.features(), "friends": False})
a.cloud_sync()
assert b.friends("compare", {"p_id": fid, "p_days": 7})["them"] == {}
a.save_features({**a.features(), "friends": True})
a.cloud_sync()

# a deck: only to friends; without progress, report and inbox tags; the sender's own collection stays as it was
fails(lambda: c.share_deck(fid, 1), "")
before = a._col.db.all("select id, mod, tags from notes order by id")
a.share_deck(fid, ids["Bio"])
assert a._col.db.all("select id, mod, tags from notes order by id") == before
assert b.friends("ping", {"p_tz": "Europe/Berlin"})["incoming"] == 1
got = b.friends("state")["incoming"][0]
assert got["from"] == "Anna" and got["name"] == "Bio" and got["cards"] == 4
fails(lambda: c.take_deck(got["id"]), "")
fails(lambda: c.friends("answer_deck", {"p_send": got["id"], "p_accept": True}), "gibt es nicht")
b.take_deck(got["id"])
assert b._col.card_count() == 4 and b._col.db.scalar("select count() from cards where type != 0 or queue != 0 or reps") == 0
tags = " ".join(b._col.db.list("select tags from notes"))
assert "Quelle::Skript" in tags and "Meldung" not in tags and "Eingang" not in tags, tags
assert b._col.db.scalar("select count() from revlog") == 0
assert Path(b.media_dir(), "bild.png").read_bytes() == b"\x89PNG-test"
assert b.friends("state")["incoming"] == []
fails(lambda: b.take_deck(got["id"]), "")  # once, and the file is gone

# sent again after both changed the note: the friend's own edit stays, only new cards arrive
zelle2 = lambda core: core._col.find_notes('"Zelle 2"')[0]  # noqa: E731
b.update_note(zelle2(b), {"Back": "meins"})
time.sleep(1.1)
a.update_note(zelle2(a), {"Back": "neuer"})
add(a, "Bio::Zelle", "Zelle neu")
a.share_deck(fid, ids["Bio"])
b.take_deck(b.friends("state")["incoming"][0]["id"])
assert b._col.card_count() == 5 and b._col.get_note(zelle2(b)).fields[1] == "meins"

# progress in the sent deck, on the notes both have
for x in (a, b):
    x.cloud_sync()
sent = b.friends("compare", {"p_id": fid, "p_days": 7})["sent"]
assert len(sent) == 2 and sent[0]["them"]["learned"] == 2 and sent[0]["me"] == {"cards": 5, "learned": 0, "mature": 0}, sent

# declined, then disconnected: everything ends at once
a.share_deck(fid, ids["Bio"])
b.friends("answer_deck", {"p_send": b.friends("state")["incoming"][0]["id"], "p_accept": False})
b.friends("remove", {"p_id": fid})
fails(lambda: a.friends("compare", {"p_id": fid, "p_days": 7}), "gibt es nicht")
assert a.friends("state")["friends"] == [] and b.friends("state")["friends"] == []
fails(lambda: a.friends("nope"), "nope")
print("test_friends: ok")
