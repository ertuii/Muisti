"""Daily reminder for the web app by Web Push (Zusatzfunktion "Erinnerung & Zahl am Symbol").

A thread in the server process (web-api/dev.py). Once a minute it looks at every stored push subscription
(table push_subscriptions, filled by ui/src/web/push.js): when the user's reminder time (synced config key
`muisti.reminder`) has passed in the device's time zone and nothing was sent there today, it counts the due cards
(SQL function muisti_due_count) and sends the count; the service worker (ui/public/sw.js) shows it and sets the badge.

Needs, in the service's environment (/srv/muisti/secrets.env, see README):
  SUPABASE_SERVICE_KEY  reads all users' subscriptions and settings (bypasses RLS; never leaves the server)
  VAPID_PRIVATE_KEY     the private half of the key pair whose public half is VITE_VAPID_PUBLIC_KEY in ui/.env.web
  VAPID_SUBJECT         contact for the push services, e.g. mailto:admin@example.org
Without them the thread does nothing.
"""

import datetime
import json
import os
import sys
import time
import traceback
import urllib.parse
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "_lib"))
from muisti import cloud  # noqa: E402

SERVICE = os.environ.get("SUPABASE_SERVICE_KEY")
VAPID_KEY = os.environ.get("VAPID_PRIVATE_KEY")
VAPID_SUBJECT = os.environ.get("VAPID_SUBJECT", "mailto:admin@muisti.de")

DEFAULT = {"time": "18:00", "badge": True, "days": [0, 1, 2, 3, 4, 5, 6]}  # core.py Core._REMINDER
TEXTS = {  # muisti/notify.py TEXTS, plus the text for "nothing due" that clears an old badge
    "de": ("Muisti", "{n} Karten fällig", "1 Karte fällig", "Heute ist nichts fällig."),
    "en": ("Muisti", "{n} cards due", "1 card due", "Nothing due today."),
    "es": ("Muisti", "{n} tarjetas pendientes", "1 tarjeta pendiente", "Hoy no tienes nada pendiente."),
}


def _rest(method: str, path: str, body=None):
    return cloud._http(method, path, body, token=SERVICE, headers={"apikey": SERVICE, "Prefer": "return=minimal"})


def _q(**params) -> str:
    return urllib.parse.urlencode(params)


def anki_today(crt: int, rollover: int, now: datetime.datetime) -> int:
    """Anki's day number in the device's zone (ui/src/web/sched.js timing): calendar days from crt's date to now's,
    minus one before `rollover` o'clock."""
    tz = now.tzinfo
    crt_day = datetime.datetime.fromtimestamp(crt, tz).date()
    return max(0, ((now - datetime.timedelta(hours=rollover)).date() - crt_day).days)


def day_start(rollover: int, now: datetime.datetime) -> int:
    """Unix time of the last day rollover in the device's zone (cards buried before it are back)."""
    day = (now - datetime.timedelta(hours=rollover)).date()
    return int(datetime.datetime.combine(day, datetime.time(rollover), now.tzinfo).timestamp())


def due_to_send(sub: dict, settings: dict, now_utc: datetime.datetime) -> datetime.date | None:
    """The device's local date when this subscription is due for today's reminder, else None."""
    feats = settings.get("betteranki.features") or {}
    if not feats.get("reminder"):
        return None
    try:
        local = now_utc.astimezone(ZoneInfo(sub.get("tz") or "Europe/Berlin"))
    except Exception:
        local = now_utc.astimezone(ZoneInfo("Europe/Berlin"))
    r = {**DEFAULT, **(settings.get("muisti.reminder") or {})}
    if local.weekday() not in r["days"]:
        return None
    h, m = (int(x) for x in r["time"].split(":"))
    if (local.hour, local.minute) < (h, m) or str(local.date()) == (sub.get("last_sent") or ""):
        return None
    if (local.hour * 60 + local.minute) - (h * 60 + m) > 180:
        return None  # server was down at the time: no reminder in the middle of the night
    return local.date()


def message(n: int, lang: str | None) -> dict:
    title, many, one, none = TEXTS.get(lang or "de", TEXTS["de"])
    return {"title": title, "body": none if not n else one if n == 1 else many.format(n=n), "count": n}


def badge_on(settings: dict) -> bool:
    return bool({**DEFAULT, **(settings.get("muisti.reminder") or {})}["badge"])


def worth_sending(n: int, last_count: int) -> bool:
    """Cards due: always. Nothing due: only to clear a number still on the icon. The browsers require a visible
    notification for every push (userVisibleOnly), so a silent "clear the badge" push isn't possible."""
    return n > 0 or last_count > 0


def _settings(uids: list[str]) -> dict[str, dict]:
    keys = ["betteranki.features", "muisti.reminder", "betteranki.lang", "_crt", "rollover"]
    rows = _rest("GET", "/rest/v1/config?" + _q(select="user_id,key,val", deleted="eq.false",
                                                 user_id=f"in.({','.join(uids)})", key=f"in.({','.join(keys)})"))
    out: dict[str, dict] = {u: {} for u in uids}
    for r in rows:
        out[r["user_id"]][r["key"]] = r["val"]
    return out


def _send(sub: dict, payload: dict) -> bool:
    """False when the push service says the subscription is gone (unsubscribed, app removed)."""
    from pywebpush import WebPushException, webpush

    try:
        webpush({"endpoint": sub["endpoint"], "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]}},
                json.dumps(payload), vapid_private_key=VAPID_KEY, vapid_claims={"sub": VAPID_SUBJECT}, ttl=6 * 3600)
    except WebPushException as e:
        if e.response is not None and e.response.status_code in (404, 410):
            return False
        raise
    return True


def tick(now_utc: datetime.datetime | None = None) -> int:
    """One round; returns how many reminders went out."""
    now_utc = now_utc or datetime.datetime.now(datetime.timezone.utc)
    subs = _rest("GET", "/rest/v1/push_subscriptions?select=*")
    if not subs:
        return 0
    settings = _settings(sorted({s["user_id"] for s in subs}))
    counts: dict[tuple, int] = {}
    sent = 0
    for sub in subs:
        st = settings.get(sub["user_id"], {})
        day = due_to_send(sub, st, now_utc)
        if not day:
            continue
        key = (sub["user_id"], sub.get("tz"))
        try:
            if key not in counts:
                local = now_utc.astimezone(ZoneInfo(sub.get("tz") or "Europe/Berlin"))
                today = anki_today(int(st.get("_crt") or 0), int(st.get("rollover", 4)), local)
                counts[key] = int(_rest("POST", "/rest/v1/rpc/muisti_due_count",
                                        {"p_uid": sub["user_id"], "p_today": today, "p_now": int(now_utc.timestamp()),
                                         "p_day_start": day_start(int(st.get("rollover", 4)), local)}))
            n = counts[key]
            endpoint = urllib.parse.quote(sub["endpoint"], safe="")
            shown = n if badge_on(st) else 0  # the number the icon gets: none with the badge switched off
            push = worth_sending(n, int(sub.get("last_count") or 0))
            if push and not _send(sub, {**message(n, st.get("betteranki.lang")), "count": shown}):
                _rest("DELETE", f"/rest/v1/push_subscriptions?endpoint=eq.{endpoint}")
                continue
            _rest("PATCH", f"/rest/v1/push_subscriptions?endpoint=eq.{endpoint}", {"last_sent": str(day), "last_count": shown})
            sent += push
        except Exception:
            traceback.print_exc()  # this subscription only; the next minute tries again
    return sent


def clear_shares(now_utc: datetime.datetime | None = None) -> int:
    """Decks sent to friends (*_friends.sql): unanswered ones expire after 30 days, broken uploads after a day, and
    every file nobody can still take goes (answered, expired, friendship ended). Returns how many files went."""
    now_utc = now_utc or datetime.datetime.now(datetime.timezone.utc)
    for status, days in (("new", 30), ("uploading", 1)):
        _rest("DELETE", "/rest/v1/deck_sends?" + _q(status=f"eq.{status}", created=f"lt.{(now_utc - datetime.timedelta(days=days)).isoformat()}"))
    # files first, rows second: a deck sent in between has its row and stays
    files, page = [], None
    while page is None or len(page) == 1000:
        page = _rest("POST", "/storage/v1/object/list/shares", {"prefix": "", "limit": 1000, "offset": len(files)})
        files += [f["name"] for f in page]
    gone = []
    for i in range(0, len(files), 100):
        ids = ",".join(f.removesuffix(".apkg") for f in files[i:i + 100])
        live = {r["id"] for r in _rest("GET", "/rest/v1/deck_sends?" + _q(select="id", id=f"in.({ids})", status="in.(new,uploading)"))}
        gone += [f for f in files[i:i + 100] if f.removesuffix(".apkg") not in live]
    if gone:
        _rest("DELETE", "/storage/v1/object/shares", {"prefixes": gone})
    return len(gone)


def loop():
    if not SERVICE:
        print("reminders: SUPABASE_SERVICE_KEY missing, web reminders and the clean-up of sent decks are off")
        return
    if not VAPID_KEY:
        print("reminders: VAPID_PRIVATE_KEY missing, web reminders are off")
    cleared = 0.0
    while True:
        try:
            if VAPID_KEY:
                tick()
        except Exception:
            traceback.print_exc()
        try:
            if time.time() - cleared > 3600:
                cleared = time.time()
                clear_shares()
        except Exception:
            traceback.print_exc()
        time.sleep(60 - time.time() % 60 + 1)  # just after each full minute
