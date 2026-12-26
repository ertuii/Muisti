"""Deleting the Muisti account (supabase/migrations/*_delete_account.sql, cloud.Account.delete): everything online goes,
the local collection and other people's accounts stay, connected apps may not do it.

Needs a LOCAL Supabase like test_friends.py: MUISTI_LOCAL_URL, MUISTI_LOCAL_KEY.
"""

import os
import secrets
import sys
import tempfile
from pathlib import Path

URL, KEY = os.environ.get("MUISTI_LOCAL_URL"), os.environ.get("MUISTI_LOCAL_KEY")
if not URL:
    print("test_delete_account: skipped (MUISTI_LOCAL_URL not set)")
    sys.exit(0)
assert "127.0.0.1" in URL or "localhost" in URL, "local Supabase only"

os.environ["MUISTI_DIR"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from muisti import cloud  # noqa: E402
from muisti.core import Core  # noqa: E402

cloud.URL, cloud.KEY = URL, KEY


def person():
    d = Path(tempfile.mkdtemp())
    acc, core = cloud.Account(d), Core(str(d / "collection.anki2"))
    core._cloud = lambda: acc
    mail, pw = f"weg-{secrets.token_hex(4)}@muisti.test", secrets.token_hex(8)
    assert acc.register(mail, pw)
    core.add_note("Basic", "Bio", {"Front": "q", "Back": "a"})
    Path(core.media_dir(), "bild ü.png").write_bytes(b"\x89PNG-test")
    core.cloud_sync()
    cloud.sync_media(core._col, acc)
    return core, acc, mail, pw


def count(acc, table):
    return len(cloud._http("GET", f"/rest/v1/{table}?select=user_id", token=acc.token()))


a, acc_a, mail, pw = person()
b, acc_b, *_ = person()
token, uid = acc_a.token(), acc_a.load()["user_id"]
cloud._http("POST", f"/storage/v1/object/media/{uid}/_tmp/x.apkg", b"x", token, {"Content-Type": "application/octet-stream"})
ls = lambda acc, u: [f for f in cloud._http("POST", "/storage/v1/object/list/media", {"prefix": u}, acc.token()) if f.get("id")]  # noqa: E731
assert count(acc_a, "notes") == 1 and len(ls(acc_a, uid)) == 1

try:  # nobody without a sign-in
    cloud._http("POST", "/rest/v1/rpc/delete_account", {"p_confirm": True})
    raise AssertionError("anon may delete")
except cloud.CloudError:
    pass

if secret := os.environ.get("MUISTI_LOCAL_JWT_SECRET"):  # a connected app's token (client_id) is turned away
    import base64
    import hashlib
    import hmac
    import json
    import time

    enc = lambda x: base64.urlsafe_b64encode(x).rstrip(b"=")  # noqa: E731
    body = enc(b'{"alg":"HS256","typ":"JWT"}') + b"." + enc(json.dumps(
        {"sub": uid, "role": "authenticated", "aud": "authenticated", "client_id": "claude", "exp": int(time.time()) + 600}).encode())
    app = (body + b"." + enc(hmac.new(secret.encode(), body, hashlib.sha256).digest())).decode()
    assert len(cloud._http("GET", "/rest/v1/notes?select=user_id", token=app)) == 1  # the token itself is good
    try:
        cloud._http("POST", "/rest/v1/rpc/delete_account", {"p_confirm": True}, app)
        raise AssertionError("an app may delete")
    except cloud.CloudError as e:
        assert "Nicht angemeldet" in str(e), e

a.cloud_delete_account()
assert a.cloud_account() is None and a.stats()["cards"] >= 1  # signed out, the cards here stay
try:
    acc_a.login(mail, pw)
    raise AssertionError("still there")
except cloud.CloudError:
    pass
assert cloud._http("GET", "/rest/v1/notes?select=user_id", token=token) == []
left = cloud._http("POST", "/storage/v1/object/list/media", {"prefix": uid}, token)
assert left == [], left
assert count(acc_b, "notes") == 1 and len(ls(acc_b, acc_b.load()["user_id"])) == 1  # nobody else is touched
print("test_delete_account: ok")
