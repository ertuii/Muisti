"""Daily reminder and due count on the app icon (desktop; the web app does the same with Web Push, web-api/reminders.py).

- Badge: the red number on the Dock icon (macOS) or an overlay on the taskbar button (Windows), while the app runs.
- Reminder: a small background job the system starts every day at the chosen time, also when Muisti is closed:
  a LaunchAgent on macOS, a task in the Windows Task Scheduler. It runs `Muisti --remind` (remind() below),
  which counts the due cards and shows a notification. Everything here fails quietly: a reminder never breaks the app.
"""

import json
import os
import plistlib
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

LABEL = "app.muisti.reminder"  # LaunchAgent label
TASK = "Muisti Erinnerung"  # Windows task name

TEXTS = {
    "de": ("Muisti", "{n} Karten fällig", "1 Karte fällig"),
    "en": ("Muisti", "{n} cards due", "1 card due"),
    "es": ("Muisti", "{n} tarjetas pendientes", "1 tarjeta pendiente"),
}


def message(n: int, lang: str | None) -> tuple[str, str]:
    title, many, one = TEXTS.get(lang or "de", TEXTS["de"])
    return title, one if n == 1 else many.format(n=n)


# ---------- the background job ----------

def command() -> list[str]:
    """What the system runs at the reminder time. Absolute paths: launchd and the Task Scheduler have no PATH."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--remind"]
    return [sys.executable, "-m", "muisti", "--remind"]  # development: the project's venv python


def _plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def plist(time_: str) -> bytes:
    h, m = (int(x) for x in time_.split(":"))
    d = {"Label": LABEL, "ProgramArguments": command(), "StartCalendarInterval": {"Hour": h, "Minute": m},
         "ProcessType": "Interactive"}
    if os.environ.get("MUISTI_DIR"):  # a separate profile reminds about its own cards
        d["EnvironmentVariables"] = {"MUISTI_DIR": os.environ["MUISTI_DIR"]}
    return plistlib.dumps(d)


def schtasks_create(time_: str) -> list[str]:
    tr = subprocess.list2cmdline(command())
    return ["schtasks", "/Create", "/F", "/SC", "DAILY", "/ST", time_, "/TN", TASK, "/TR", tr]


def _run(args: list[str]):
    flags = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW: no console flashing up
    return subprocess.run(args, capture_output=True, creationflags=flags)


def install(time_: str) -> None:
    if sys.platform == "darwin":
        f = _plist_path()
        data = plist(time_)
        if f.exists() and f.read_bytes() == data:
            return
        f.parent.mkdir(parents=True, exist_ok=True)
        domain = f"gui/{os.getuid()}"
        _run(["launchctl", "bootout", f"{domain}/{LABEL}"])
        f.write_bytes(data)
        _run(["launchctl", "bootstrap", domain, str(f)])
    elif sys.platform == "win32":
        _run(schtasks_create(time_))


def uninstall() -> None:
    if sys.platform == "darwin":
        f = _plist_path()
        if f.exists():
            _run(["launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}"])
            f.unlink()
    elif sys.platform == "win32":
        _run(["schtasks", "/Delete", "/F", "/TN", TASK])


_helper_state = object()  # what install/uninstall last did in this process (each start checks once)


def sync_helper(reminder: dict | None) -> None:
    """Install, move or remove the background job to match the setting (None = off). Only acts on a change."""
    global _helper_state
    want = reminder and reminder["time"]
    if want == _helper_state:
        return
    _helper_state = want
    try:
        install(want) if want else uninstall()
    except Exception:
        pass


# ---------- badge ----------

_badge = [None]


def set_badge(window, n: int) -> None:
    if n == _badge[0] or window is None:
        return
    _badge[0] = n
    try:
        if sys.platform == "darwin":
            _badge_mac(n)
        elif sys.platform == "win32":
            _badge_win(window, n)
    except Exception:
        pass


def _badge_mac(n: int):
    import AppKit
    from PyObjCTools import AppHelper

    AppHelper.callAfter(lambda: AppKit.NSApp.dockTile().setBadgeLabel_(str(n) if n else ""))  # AppKit: main thread


def _badge_win(window, n: int):
    """ITaskbarList3.SetOverlayIcon through ctypes (no COM package needed), icon drawn with System.Drawing."""
    import ctypes
    from ctypes import wintypes

    import clr  # noqa: F401  pythonnet, loaded by pywebview already
    from System import Action
    from System.Drawing import (Bitmap, Brushes, Color, Font, FontStyle, Graphics, RectangleF, SolidBrush, StringAlignment,
                                StringFormat)
    from System.Drawing.Drawing2D import SmoothingMode
    from System.Drawing.Text import TextRenderingHint

    form = window.native

    def icon():
        bmp = Bitmap(32, 32)
        g = Graphics.FromImage(bmp)
        g.SmoothingMode = SmoothingMode.AntiAlias
        g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit
        g.FillEllipse(SolidBrush(Color.FromArgb(255, 220, 53, 69)), 0, 0, 31, 31)
        label = str(n) if n < 100 else "99+"
        fmt = StringFormat()
        fmt.Alignment = fmt.LineAlignment = StringAlignment.Center
        size = 15.0 if len(label) == 1 else 11.0 if len(label) == 2 else 8.0
        g.DrawString(label, Font("Segoe UI", size, FontStyle.Bold), Brushes.White, RectangleF(0.0, 1.0, 32.0, 32.0), fmt)
        g.Dispose()
        return bmp.GetHicon().ToInt64()

    def apply():
        class GUID(ctypes.Structure):
            _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

        def guid(s):
            g = GUID()
            ctypes.oledll.ole32.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(g))
            return g

        ole = ctypes.oledll.ole32
        ole.CoInitialize(None)
        ptr = ctypes.c_void_p()
        ole.CoCreateInstance(ctypes.byref(guid("{56FDF344-FD6D-11d0-958A-006097C9A090}")), None, 1,  # CLSCTX_INPROC_SERVER
                             ctypes.byref(guid("{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}")), ctypes.byref(ptr))
        vtbl = ctypes.cast(ctypes.cast(ptr, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        method = lambda i, *types: ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *types)(vtbl[i])  # noqa: E731
        method(3)(ptr)  # HrInit
        hicon = icon() if n else 0
        # SetOverlayIcon(hwnd, hIcon, description)
        method(18, wintypes.HWND, wintypes.HICON, wintypes.LPCWSTR)(ptr, form.Handle.ToInt64(), hicon, str(n) if n else None)
        if hicon:
            ctypes.windll.user32.DestroyIcon(wintypes.HICON(hicon))
        method(2)(ptr)  # Release

    form.Invoke(Action(apply))  # the window's UI thread (STA)


# ---------- the notification ----------

def show(title: str, body: str) -> None:
    try:
        if sys.platform == "darwin":
            _show_mac(title, body)
        elif sys.platform == "win32":
            _show_win(title, body)
    except Exception:
        pass


def _show_mac(title: str, body: str):
    from Foundation import NSBundle

    if NSBundle.mainBundle().bundleIdentifier():  # the built app: a real notification under Muisti's name and icon
        try:
            import UserNotifications as UN

            center = UN.UNUserNotificationCenter.currentNotificationCenter()
            done = threading.Event()
            allowed = []

            def granted(ok, err):
                allowed.append((ok, err))
                done.set()

            center.requestAuthorizationWithOptions_completionHandler_(UN.UNAuthorizationOptionAlert | UN.UNAuthorizationOptionSound, granted)
            done.wait(60)  # the first time macOS asks, and waits for an answer
            if os.environ.get("MUISTI_DEBUG"):
                print("notification permission:", allowed, file=sys.stderr)
            if allowed and allowed[0][0]:
                content = UN.UNMutableNotificationContent.alloc().init()
                content.setTitle_(title)
                content.setBody_(body)
                content.setSound_(UN.UNNotificationSound.defaultSound())
                req = UN.UNNotificationRequest.requestWithIdentifier_content_trigger_("muisti-due", content, None)
                sent = threading.Event()
                center.addNotificationRequest_withCompletionHandler_(req, lambda err: sent.set())
                sent.wait(10)
                return
            if allowed and allowed[0][1] is None:
                return  # the user said no: respect it (an error, e.g. an unsigned app, falls back below)
        except Exception:
            pass
    # development (no app bundle) or no UserNotifications: AppleScript's notification
    script = f"display notification {json.dumps(body)} with title {json.dumps(title)}"
    subprocess.run(["osascript", "-e", script], capture_output=True)


def _show_win(title: str, body: str):
    """A tray balloon, which Windows 10/11 shows as a toast notification. Stays a few seconds, then cleans up."""
    import time

    import clr

    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Drawing import Icon, SystemIcons
    from System.Windows.Forms import NotifyIcon, ToolTipIcon

    tray = NotifyIcon()
    try:
        tray.Icon = Icon.ExtractAssociatedIcon(sys.executable)
    except Exception:
        tray.Icon = SystemIcons.Information
    tray.Text = title
    tray.Visible = True
    tray.ShowBalloonTip(10000, title, body, ToolTipIcon.Info)
    time.sleep(8)
    tray.Visible = False
    tray.Dispose()


# ---------- `Muisti --remind` ----------

def _rpc(method: str):
    """The open app owns the collection: ask it (like the MCP server does), None when it isn't running."""
    from .server import INFO_FILE

    try:
        info = json.loads(INFO_FILE.read_text())
        req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/rpc", data=json.dumps({"method": method}).encode(),
                                     headers={"Content-Type": "application/json", "X-Token": info["token"]})
        body = json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception:
        return None
    if "error" in body:
        raise RuntimeError(body["error"])
    return body["result"]


def due_now() -> tuple[int, str | None] | None:
    """(due cards, language), or None when the reminder is switched off."""
    ov = _rpc("overview")
    if ov is not None:
        lang = _rpc("language")
    else:
        from .core import Core

        core = Core()
        try:
            if core.cloud_account():
                try:
                    core.cloud_sync()  # what was learned in the web app today counts too
                except Exception:
                    pass  # offline: count what's here
            ov = core.overview()
            lang = core.language()
        finally:
            core._close()
    if not ov["features"].get("reminder"):
        return None
    return ov["due"], lang


def remind() -> None:
    try:
        got = due_now()
    except Exception:
        return
    if not got:
        uninstall()  # switched off on another device while this one was closed
        return
    n, lang = got
    if n:
        show(*message(n, lang))
