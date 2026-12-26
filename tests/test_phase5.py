"""Exam dates, study plan, weak spots, Claude inbox, difficult cards."""

import datetime
import os
import tempfile
from pathlib import Path

HOME = Path(tempfile.mkdtemp())
os.environ["MUISTI_DIR"] = str(HOME / "data")

from muisti.core import Core, collection_path  # noqa: E402

core = Core(collection_path())
col = core._col

# features: off by default except the inbox
assert core.features() == {"exams": False, "plan": False, "weak": False, "inbox": True, "hard_wrong": False, "pomodoro": False, "goal": False, "friends": False,
                            "reminder": False}
assert core.goal() == {"kind": "cards", "n": 50} and core.overview()["goal"] is None
core.set_goal({"kind": "minutes", "n": "20"})
assert core._goal_today() == {"kind": "minutes", "n": 20, "done": 0}
for bad in ({"kind": "cards", "n": 0}, {"kind": "x", "n": 5}):
    try:
        core.set_goal(bad)
        raise AssertionError(bad)
    except ValueError:
        pass
assert core.card_view() == {"size": 100, "left": "again", "right": "good"}
core.set_card_view({"size": 125, "left": "off"})
assert core.card_view() == {"size": 125, "left": "off", "right": "good"}
for bad in ({"size": 500}, {"left": "delete"}):
    try:
        core.set_card_view(bad)
        raise AssertionError(bad)
    except ValueError:
        pass
assert core.pomodoro() == {"focus": 25, "short": 5, "long": 15, "every": 4}
core.set_pomodoro({"focus": "50", "short": 10})
assert core.pomodoro() == {"focus": 50, "short": 10, "long": 15, "every": 4}
try:
    core.set_pomodoro({"focus": 0})
    raise AssertionError("focus 0 accepted")
except ValueError:
    pass
core.save_features({"exams": True, "plan": True, "weak": True})
assert core.features()["exams"] and core.overview()["features"]["weak"]

# 1. exam: 40 new cards, exam in 20 days -> buffer 4 days -> 3 a day
bio = core.create_deck("Bio")
for i in range(40):
    core.add_note("Basic", "Bio", [f"Frage {i}", "Antwort"], ["zelle"] if i < 20 else ["genetik"])
core.set_exam(bio, (datetime.date.today() + datetime.timedelta(days=20)).isoformat())
plan = core.exam_plan()[0]
assert (plan["new_left"], plan["days"], plan["buffer"], plan["per_day"]) == (40, 20, 4, 3), plan
assert core.apply_exam_pace(bio) == 3
assert core.decks()[0]["new"] == 3 or next(d for d in core.decks() if d["id"] == bio)["new"] == 3
assert core.exam_plan()[0]["current"] == 3
assert core.overview()["exams"][0]["deck_id"] == bio

# 2. study plan: the exam deck comes before others
core.create_deck("Andere")
core.add_note("Basic", "Andere", ["x", "y"])
c = core.plan_next()
assert c["deck"] == "Bio", c

# 3. weak spots: fake review history, 'zelle' forgotten, 'genetik' remembered
cards = {col.get_note(n).tags[0]: [] for n in col.find_notes('"deck:Bio"')}
for cid in col.find_cards('"deck:Bio"'):
    cards[col.get_card(cid).note().tags[0]].append(cid)
rid = (col.sched.day_cutoff - 86400) * 1000
for tag, ease in (("zelle", 1), ("genetik", 3)):
    for cid in cards[tag]:
        rid += 1
        col.db.execute("insert into revlog values (?,?,-1,?,1,1,2500,1000,1)", rid, cid, ease)
w = core.weak_spots()
assert w["spots"][0] == {"kind": "tag", "name": "zelle", "reviews": 20, "wrong": 20, "retention": 0, "cards": 0}, w["spots"][0]  # new cards can't be practiced
assert w["overall"] == 50
col.db.execute("update cards set type = 2, queue = 2, due = ?, ivl = 3, lapses = 3 where id in (%s)" % ",".join(map(str, cards["zelle"])), col.sched.today + 5)
p = core.practice("tag", "zelle")
assert p["count"] == 20 and p["name"] == "Üben: zelle"
assert core.weak_spots()["spots"][0]["reviews"] == 20
core.end_prelearn(p["deck_id"])
assert core.weak_spots()["spots"][0]["cards"] == 20  # what the button promises is what practice gathers
p = core.practice("tag", "zelle")
assert p["count"] == 20
core.end_prelearn(p["deck_id"])
assert not col.decks.by_name("Üben: zelle")
# weak spots of one deck: only its reviews count
andere = col.decks.id("Andere")
assert core.weak_spots(90, andere) == {"overall": None, "reviews": 0, "spots": []}
assert core.weak_spots(90, bio)["spots"][0]["name"] == "zelle"
p = core.practice("tag", "zelle", 90, bio)
assert p["count"] == 20
core.end_prelearn(p["deck_id"])
# deck colors: stored per deck, cleared with None, nothing but #rrggbb
core.set_deck_color(bio, "#a8c8f0")
assert next(d for d in core.decks() if d["id"] == bio)["color"] == "#a8c8f0"
core.set_deck_color(bio, None)
assert next(d for d in core.decks() if d["id"] == bio)["color"] is None
try:
    core.set_deck_color(bio, "red; x")
    raise AssertionError("bad color accepted")
except ValueError:
    pass

core.save_features({"hard_wrong": True})  # "Schwer" counts as wrong: the same answers now pull the average down
rid = (col.sched.day_cutoff - 86400) * 1000 + 1000
for cid in cards["genetik"][:5]:
    rid += 1
    col.db.execute("insert into revlog values (?,?,-1,2,1,1,2500,1000,1)", rid, cid)
assert core.weak_spots()["overall"] < 50 and core.overview()["retention"] < 50
assert core.statistics()["hard_wrong"] is True
core.save_features({"hard_wrong": False})
assert core.weak_spots()["overall"] > 50
p = core.practice("tag", "zelle", 365)  # the period the statistics show
assert p["count"] == 20
n = core.next_card(p["deck_id"])  # practice leaves the schedule alone
before = col.db.first("select due, ivl, lapses, reps from cards where id = ?", n["card_id"])
due = col.get_card(n["card_id"]).odue
core.answer(n["card_id"], 3)
c = col.get_card(n["card_id"])
assert (c.due, c.ivl, c.lapses, c.reps, c.odid) == (due, before[1], before[2], before[3], 0)
core.end_prelearn(p["deck_id"])

# 5. difficult cards
d = core.difficult_cards("Bio", 5)
assert len(d) == 5 and d[0]["lapses"] == 3 and len(d[0]["fields"]) == 2, d[0]

# 4. inbox: Claude's cards wait suspended, accept/reject
n1 = core.add_note("Basic", "Bio", ["Mitochondrium", "Kraftwerk"], ["zelle"], inbox=True)
n2 = core.add_note("Basic", "Bio", ["Ribosom", "Proteine"], inbox=True)
assert core.inbox_count() == 2 and core.overview()["inbox"] == 2
assert all(col.get_card(c).queue == -1 for c in col.card_ids_of_note(n1))
assert core.inbox()[0]["tags"] in (["zelle"], [])
core.accept_inbox([n1])
assert core.inbox_count() == 1 and col.get_note(n1).tags == ["zelle"]
assert all(col.get_card(c).queue == 0 for c in col.card_ids_of_note(n1))
core.update_note(n2, tags=["selbst"])  # tag removed in the editor = accepted
assert core.inbox_count() == 0 and col.get_card(col.card_ids_of_note(n2)[0]).queue == 0
n2 = core.add_note("Basic", "Bio", ["Ribosom", "Proteine"], inbox=True)
core.update_note(n2, fields={"Back": "Proteinsynthese"})  # editing alone keeps it in the inbox
assert core.inbox_count() == 1
core.reject_inbox([n2])
assert core.inbox_count() == 0
core.save_features({"inbox": False})
n3 = core.add_note("Basic", "Bio", ["Kern", "DNA"], inbox=True)
assert core.inbox_count() == 0 and col.get_card(col.card_ids_of_note(n3)[0]).queue == 0

# reset a deck's progress (Anki's "Forget"), undoable
d = col.decks.get(bio)
d["newToday"] = [col.sched.today, 9999]  # today's new limit used up
col.decks.save(d)
assert core.reset_deck(bio) == len(col.decks.cids(bio, children=True))
assert not col.find_cards('"deck:Bio" -is:new')
assert next(x for x in core.decks() if x["id"] == bio)["new"] > 0  # reset cards are due again today
assert col.get_card(cards["zelle"][0]).lapses == 0
assert core.undo() and col.find_cards('"deck:Bio" -is:new')

# local server: requests with a foreign Host header (DNS rebinding) are refused
import http.client  # noqa: E402

from muisti import server  # noqa: E402

port = int(server.start(core).rsplit(":", 1)[1].strip("/"))
for host, refused in ((f"127.0.0.1:{port}", False), (f"localhost:{port}", False), (f"evil.example:{port}", True)):
    conn = http.client.HTTPConnection("127.0.0.1", port)
    conn.request("GET", "/", headers={"Host": host})
    assert (conn.getresponse().status == 403) == refused, host  # "/" is 404 in CI before the UI is built
server.stop()

# 5b. forecast: what is still remembered on exam day if studying stopped today (from the review log, FSRS stays off)
core.create_deck("Prognose::Netze")
pr = core._col.decks.id("Prognose")
for i in range(18):
    core.add_note("Basic", "Prognose::Netze" if i < 6 else "Prognose", [f"P{i}", "A"], ["fest"] if i >= 12 else ["leech"])
pc = sorted(core._col.find_cards("deck:Prognose"))
now_ms = int(datetime.datetime.now().timestamp() * 1000)
def studied(cid, ages, ivl):  # a card learned and reviewed `ages` days ago
    for k, age in enumerate(ages):
        core._col.db.execute("insert into revlog values (?,?,-1,3,?,1,2500,1000,?)", now_ms - age * 86400000 + cid % 1000, cid, ivl, 0 if k == 0 else 1)
    core._col.db.execute("update cards set type = 2, queue = 2, reps = ?, ivl = ?, due = ? where id = ?", len(ages), ivl, core._col.sched.today + ivl, cid)
for cid in pc[:6]:
    studied(cid, [40], 1)  # seen once, long ago
for cid in pc[12:]:
    studied(cid, [90, 80, 50, 2], 60)
core.set_exam(pr, (datetime.date.today() + datetime.timedelta(days=20)).isoformat())
f = next(x for x in core.exam_forecast() if x["deck_id"] == pr)
assert f["learned"] == 12 and 0 < f["retention"] < 100, f  # the 6 new cards don't count
assert [(w["kind"], w["name"]) for w in f["weak"]] == [("deck", "Prognose::Netze")], f  # below average; "leech" is no topic
assert f["weak"][0]["retention"] < f["retention"] and f["weak"][0]["cards"] == 6
core.set_exam(pr, (datetime.date.today() + datetime.timedelta(days=60)).isoformat())
assert next(x for x in core.exam_forecast() if x["deck_id"] == pr)["retention"] < f["retention"]  # later exam, more forgotten
core.suspend(pc[:6])
assert next(x for x in core.exam_forecast() if x["deck_id"] == pr)["learned"] == 6
core.suspend(pc[:6], False)
# statistics: what sits now, retention per week, costly cards
i = core.insights(pr, 30)
assert i["now"]["learned"] == 12 and i["now"]["pct"] > f["retention"], i["now"]  # now, not on the exam day
assert i["decks"][0]["name"] == "Prognose::Netze" and i["decks"][0]["pct"] < i["now"]["pct"], i["decks"]
assert sum(d["learned"] for d in i["decks"]) == 12
assert len(i["weeks"]) == 12 and i["weeks"][-1] == {"total": 6, "pct": None}, i["weeks"]  # too few answers for a percentage
assert not i["costly"]  # nothing wrong there
for k in range(6):
    core._col.db.execute("insert into revlog values (?,?,-1,?,1,1,2500,30000,1)", now_ms - 5000000 + k, pc[12], 1 if k < 3 else 3)
i = core.insights(pr, 30)
assert i["weeks"][-1] == {"total": 12, "pct": 75}, i["weeks"][-1]
assert [(c["card_id"], c["secs"], c["wrong"], c["answers"]) for c in i["costly"]] == [(pc[12], 181, 3, 7)], i["costly"]
assert len(core.insights(None, 365)["weeks"]) == 52 and "Prognose" in [d["name"] for d in core.insights()["decks"]]
core.set_archived(pr, True)
assert "Prognose" not in [d["name"] for d in core.insights()["decks"]]  # the archive stays out
assert core.insights(pr)["now"]["learned"] == 12  # unless asked for by name
core.set_archived(pr, False)
core._col.db.execute("delete from revlog where time = 30000")
p = core.review_weak(pr, "deck", "Prognose::Netze")
assert p["count"] == 6
before = next(x for x in core.exam_forecast() if x["deck_id"] == pr)
assert before["learned"] == 12  # cards in the temporary deck still belong to the exam
c = core.next_card(p["deck_id"])
core.answer(c["card_id"], 3)
core.end_prelearn(p["deck_id"])
assert next(x for x in core.exam_forecast() if x["deck_id"] == pr)["retention"] > before["retention"]  # the answer counts
core.set_exam(pr, (datetime.date.today() - datetime.timedelta(days=1)).isoformat())
assert not [x for x in core.exam_forecast() if x["deck_id"] == pr]  # over
core.set_exam(pr, None)

# 5c. reported cards and sources: tags, never topics
from muisti import mcp_server  # noqa: E402
assert mcp_server.source_tag("  Skript DB2,  S. 42 ") == ["Quelle::Skript_DB2,_S._42"] and mcp_server.source_tag(None) == []
nid = core.add_note("Basic", "Bio", ["Schlechte Karte", "A"], ["zelle", "Meldung::unklar", *mcp_server.source_tag("Skript S. 1")])
r = core.reported_notes()
assert [(x["note_id"], x["reason"], x["source"]) for x in r] == [(nid, "unklar", "Skript S. 1")], r
assert core.reported_notes("Andere") == []
assert not core._is_topic("Quelle::x") and not core._is_topic("Meldung::unklar") and core._is_topic("zelle")
assert core.resolve_reports([nid]) == 1 and core.reported_notes() == [] and core.resolve_reports([nid]) == 0
assert sorted(core.get_note(nid)["tags"]) == ["Quelle::Skript_S._1", "zelle"]
# adding sources later: only notes without one, in pages that stay stable while sources are filled in
todo = core.notes_without_source("Bio", limit=3)
assert len(todo) == 3 and nid not in [n["note_id"] for n in todo] and todo[0]["fields"]["Back" if "Back" in todo[0]["fields"] else list(todo[0]["fields"])[1]] == "Antwort", todo
r = core.set_sources([{"note_id": todo[0]["note_id"], "source": "Skript  Bio, S. 7"}, {"note_id": todo[1]["note_id"], "source": " "}, {"note_id": 1, "source": "x"}])
assert r == {"set": 1, "skipped": [todo[1]["note_id"], 1]}, r
assert "Quelle::Skript_Bio,_S._7" in core.get_note(todo[0]["note_id"])["tags"] and "zelle" in core.get_note(todo[0]["note_id"])["tags"]
core.set_sources([{"note_id": todo[0]["note_id"], "source": "Buch"}])  # a new source replaces the old one
assert [t for t in core.get_note(todo[0]["note_id"])["tags"] if t.startswith("Quelle")] == ["Quelle::Buch"]
assert core.notes_without_source("Bio", limit=1)[0]["note_id"] == todo[1]["note_id"]
assert core.notes_without_source("Bio", limit=1, after=todo[2]["note_id"])[0]["note_id"] > todo[2]["note_id"]

core.set_exam(bio, None)
assert core.exam_plan() == []
core._close()
print("ok")
