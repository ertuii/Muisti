"""Daily reminder and icon badge: the setting, the desktop's background job and `--remind`, the web push timing."""

import datetime
import os
import plistlib
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

os.environ["MUISTI_DIR"] = str(Path(tempfile.mkdtemp()) / "data")
sys.path.insert(0, str(Path(__file__).parent.parent / "web-api"))

from muisti import notify  # noqa: E402
from muisti.core import Core, collection_path  # noqa: E402

# ---------- the setting ----------

core = Core(collection_path())
assert core.features()["reminder"] is False
assert core.reminder() == {"time": "18:00", "badge": True, "days": list(range(7))}
core.set_reminder({"time": "7:05", "badge": False})
assert core.reminder() == {"time": "07:05", "badge": False, "days": list(range(7))}
for bad in ("24:00", "12:60", "abc", ""):
    try:
        core.set_reminder({"time": bad})
        raise AssertionError(bad)
    except ValueError:
        pass

for bad in ([], [7]):
    try:
        core.set_reminder({"time": "18:00", "days": bad})
        raise AssertionError(bad)
    except ValueError:
        pass

# the hook (app.py) hears about every change: helper on/off, badge = due count only with the badge switched on
calls = []
core._on_reminder = lambda r, due: calls.append((r and r["time"], due))
basic = next(t for t in core.note_types() if t["basic"])["id"]
deck = core.create_deck("Vokabeln")
for i in range(3):
    core.add_note(basic, deck, [f"q{i}", "a"])
core.save_features({"reminder": True})
assert calls[-1] == ("07:05", 0), calls  # badge off
core.set_reminder({"time": "18:30", "badge": True})
due = core.overview()["due"]
assert due == 3 and calls[-1] == ("18:30", 3), calls
core.save_features({"reminder": False})
assert calls[-1] == (None, 0), calls
core._on_reminder = None

# ---------- the background job ----------

p = plistlib.loads(notify.plist("18:30"))
assert p["Label"] == notify.LABEL and p["StartCalendarInterval"] == {"Hour": 18, "Minute": 30}
assert p["ProgramArguments"][-1] == "--remind" and Path(p["ProgramArguments"][0]).is_absolute()
assert p["EnvironmentVariables"]["MUISTI_DIR"] == os.environ["MUISTI_DIR"]
cmd = notify.schtasks_create("07:05")
assert cmd[:2] == ["schtasks", "/Create"] and cmd[cmd.index("/ST") + 1] == "07:05" and "--remind" in cmd[-1]

b = plistlib.loads(notify.badge_plist())
assert b["Label"] == notify.BADGE_LABEL and b["RunAtLoad"] and b["StartInterval"] == 1800
assert b["ProgramArguments"][-1] == "--badge"

# registered once per version: macOS pins the job to the app's signature and kills it after an update otherwise
if sys.platform == "darwin":
    ran, tmp = [], Path(tempfile.mkdtemp())
    real = notify._run, notify._plist_path, notify.__version__
    notify._run, notify._plist_path = (lambda args: ran.append(args[1])), (lambda label=notify.LABEL: tmp / f"{label}.plist")
    for version, want in (("1.0.0", ["bootout", "bootstrap"]), ("1.0.0", []), ("1.0.1", ["bootout", "bootstrap"])):
        for job in (lambda: notify.install("18:30"), lambda: notify.install_badge(True)):
            ran.clear()
            notify.__version__ = version
            job()
            assert ran == want, (version, ran)
    notify._run, notify._plist_path, notify.__version__ = real

done, badges = [], []
notify.install, notify.uninstall = (lambda t: done.append(t)), (lambda: done.append("off"))
notify.install_badge = lambda on: badges.append(on)
notify.sync_helper({"time": "07:05", "badge": True})
notify.sync_helper({"time": "07:05", "badge": True})  # unchanged: nothing to do
notify.sync_helper({"time": "08:00", "badge": True})
notify.sync_helper({"time": "08:00", "badge": False})
notify.sync_helper(None)
assert done == ["07:05", "08:00", "off"], done
assert badges == [True, False], badges

assert notify.message(1, "en") == ("Muisti", "1 card due")
assert notify.message(5, None) == ("Muisti", "5 Karten fällig")

# ---------- `Muisti --remind` (app closed: it opens the collection itself) ----------

shown, badge = [], []
notify.show = lambda title, body: shown.append(body)
notify._badge_mac = lambda n, app_running=False: badge.append(n)
core._close()
notify.remind()  # switched off: no notification, and the jobs remove themselves
assert shown == [] and done[-1] == "off" and badges[-1] is False
core = Core(collection_path())
core.save_features({"reminder": True})
core._close()
notify.remind()
assert shown == ["3 Karten fällig"], shown
core = Core(collection_path())
core.set_reminder({"time": "18:30", "days": [(datetime.date.today().weekday() + 1) % 7]})
core._close()
notify.remind()  # not a chosen weekday: no notification
assert len(shown) == 1
if sys.platform == "darwin":
    assert badge[-1] == 3, badge
    notify.badge_job()  # every half hour: the count, no notification
    assert badge[-1] == 3 and len(shown) == 1
    core = Core(collection_path())
    core.set_reminder({"time": "18:30", "badge": False})
    core._close()
    notify.badge_job()  # badge switched off: cleared, the job removes itself
    assert badge[-1] == 0 and badges[-1] is False

# ---------- web push timing (web-api/reminders.py) ----------

import reminders  # noqa: E402

berlin = ZoneInfo("Europe/Berlin")
utc = datetime.timezone.utc
crt = int(datetime.datetime(2026, 12, 1, 12, tzinfo=berlin).timestamp())
assert reminders.anki_today(crt, 4, datetime.datetime(2026, 12, 8, 10, tzinfo=berlin)) == 7
assert reminders.anki_today(crt, 4, datetime.datetime(2026, 12, 8, 3, tzinfo=berlin)) == 6  # before the rollover
assert reminders.day_start(4, datetime.datetime(2026, 12, 8, 10, tzinfo=berlin)) == int(datetime.datetime(2026, 12, 8, 4, tzinfo=berlin).timestamp())
assert reminders.day_start(4, datetime.datetime(2026, 12, 8, 3, tzinfo=berlin)) == int(datetime.datetime(2026, 12, 7, 4, tzinfo=berlin).timestamp())

on = {"betteranki.features": {"reminder": True}, "muisti.reminder": {"time": "18:00"}}
sub = {"tz": "Europe/Berlin", "last_sent": None}
at = lambda h, m: datetime.datetime(2026, 12, 8, h, m, tzinfo=berlin).astimezone(utc)  # noqa: E731
assert reminders.due_to_send(sub, on, at(17, 59)) is None
assert reminders.due_to_send(sub, on, at(18, 0)) == datetime.date(2026, 12, 8)
assert reminders.due_to_send({**sub, "last_sent": "2026-12-08"}, on, at(18, 5)) is None  # once a day
assert reminders.due_to_send(sub, on, at(23, 30)) is None  # missed by hours: not at night
assert reminders.due_to_send(sub, {**on, "betteranki.features": {}}, at(18, 0)) is None
tue = lambda days: {**on, "muisti.reminder": {"time": "18:00", "days": days}}  # noqa: E731  8 December 2026 is a Tuesday
assert reminders.due_to_send(sub, tue([1]), at(18, 0)) and reminders.due_to_send(sub, tue([0, 2]), at(18, 0)) is None
ny = {"tz": "America/New_York", "last_sent": None}
assert reminders.due_to_send(ny, on, at(18, 0)) is None  # noon in New York
assert reminders.message(2, "es") == {"title": "Muisti", "body": "2 tarjetas pendientes", "count": 2}
assert reminders.message(0, None)["body"] == "Heute ist nichts fällig."
assert reminders.worth_sending(5, 0) and reminders.worth_sending(0, 7)  # nothing due: clear yesterday's badge once
assert not reminders.worth_sending(0, 0)
assert reminders.badge_on({}) and reminders.badge_on(on)
assert not reminders.badge_on({"muisti.reminder": {"time": "18:00", "badge": False}})  # the push then sends count 0

print("ok")
