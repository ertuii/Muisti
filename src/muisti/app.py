import json
import sys
import threading
import time

import webview
from webview.dom import DOMEventHandler

from . import claude_connect, notify, server
from .core import Core


def _hide_titlebar(window):
    """macOS: no title bar, the page reaches up to the window buttons (the UI keeps a drag strip there)."""
    import AppKit
    from PyObjCTools import AppHelper

    def apply():
        w = window.native
        w.setTitleVisibility_(AppKit.NSWindowTitleHidden)
        w.setTitlebarAppearsTransparent_(True)
        w.setStyleMask_(w.styleMask() | AppKit.NSWindowStyleMaskFullSizeContentView)

    AppHelper.callAfter(apply)  # AppKit only from the main thread


def _bind(window):
    """Runs once the window is up: title bar, file drag & drop and keeping Claude's paths current."""
    if sys.platform == "darwin":
        _hide_titlebar(window)

    def on_drop(e):
        # pywebview only hands out real file paths to Python-side drop handlers
        paths = [f.get("pywebviewFullPath") for f in e.get("dataTransfer", {}).get("files", [])]
        if paths := [p for p in paths if p]:
            window.evaluate_js(f"window.__baImport && window.__baImport({json.dumps(paths[0])})")

    window.dom.document.events.dragover += DOMEventHandler(lambda e: None, True, True, debounce=500)
    window.dom.document.events.drop += DOMEventHandler(on_drop, True, True)
    claude_connect.refresh_paths()


def _open_core() -> Core:
    """The reminder jobs (notify.py `--remind`/`--badge`) briefly open the collection while the app is closed, and
    Anki locks it: started at that very moment (e.g. right after login), wait for them instead of failing."""
    from anki.errors import DBError

    for attempt in range(30):
        try:
            return Core()
        except DBError:  # "Anki already open": the lock, anything else fails right away
            if attempt == 29:
                raise
            time.sleep(1)


def run():
    core = _open_core()
    core.mix_subdecks_by_default()
    url = server.start(core) + ("?mac" if sys.platform == "darwin" else "")  # the UI leaves room for the window buttons
    def push_loop():  # what was learned shows up in the web within seconds, not at the next 5-minute sync
        rounds = 0
        while True:
            time.sleep(15)
            try:
                core._push_if_dirty()
            except Exception:
                pass  # offline: the next round sends it
            rounds += 1
            if rounds % 4 == 0:  # once a minute: the badge follows the day rollover and learning cards coming due
                with core._lock:
                    core._reminder_changed()

    threading.Thread(target=push_loop, daemon=True).start()
    core._window = webview.create_window("Muisti", url, js_api=core, width=1200, height=820, min_size=(720, 540))

    def on_reminder(reminder, due):  # the setting may also arrive by sync: helper and badge follow it either way
        notify.sync_helper(reminder)
        notify.set_badge(core._window, due)

    core._on_reminder = on_reminder
    try:
        webview.start(_bind, (core._window,))
    finally:
        server.stop()
        try:
            core.cloud_sync()  # what was learned last makes it online before the laptop closes
        except Exception:
            pass  # offline: the next start syncs it
        try:
            core.backup(force=False)  # Anki's periodic backup: skipped if the last one is recent
        finally:
            core._close()
