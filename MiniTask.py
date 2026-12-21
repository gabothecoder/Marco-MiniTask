#!/usr/bin/env python3
"""
MiniTask - a TinyTask-style macro recorder / player.

Records mouse movement, clicks, scrolling and keystrokes, then replays them.

    pip install pynput
    python MiniTask.py [macro-file] [--play] [--speed X] [--cycles N] [--interval S]

Features
  * Record / Play from buttons or global hotkeys - you choose the keys in Prefs:
    a single key (Q, F6 ...) or a combination (Ctrl+1, Ctrl+Shift+R ...).
    Defaults: Ctrl+Shift+Alt+R = record, Ctrl+Shift+Alt+P = play / stop.
  * Prefs: playback speed, repeat count (0 = until stopped), delay between repeats,
    pause before each click, record-mouse-movement, minimize-on-start, always-on-top,
    run-as-administrator (Windows, so it can click inside elevated windows)
  * Open / Save macros (.macro)
  * Compile: turns the current macro into a stand-alone double-click player
  * Your last recording is restored automatically on the next start
  * High-DPI aware on Windows, so cursor positions replay accurately

macOS: grant Accessibility + Input Monitoring to your terminal / the app.
Linux: works on X11 (Wayland generally blocks global input capture).
"""

import argparse
import base64
import collections
import ctypes
import io
import json
import os
import queue
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

APP = "MiniTask"
VERSION = "3.1"
FROZEN = bool(getattr(sys, "frozen", False))

# 256x256 mouse icon (PNG, base64). `MiniTask.py --make-icon out.ico` writes an .ico from it.
ICON_PNG_B64 = (
    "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"
)


def _enable_dpi_awareness():
    """Make screen coordinates match physical pixels on scaled / multi-monitor Windows setups."""
    if sys.platform != "win32":
        return
    try:  # per-monitor v2 (Windows 10 1703+)
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass
    try:
        if ctypes.windll.shcore.SetProcessDpiAwareness(2) == 0:
            return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


_enable_dpi_awareness()

try:
    from pynput import keyboard, mouse
    from pynput.keyboard import Key, KeyCode

    PYNPUT_ERROR = None
except Exception as _ex:  # not installed, or no display
    keyboard = mouse = Key = KeyCode = None
    PYNPUT_ERROR = _ex

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except Exception:  # tkinter missing; engine still importable for tests
    tk = filedialog = messagebox = ttk = None


# --------------------------------------------------------------------------- icon
def write_icon(path):
    """Write the mouse icon as a multi-size .ico (needs Pillow for the small sizes)."""
    data = base64.b64decode(ICON_PNG_B64)
    path = Path(path)
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(data)).convert("RGBA")
        sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        im.save(path, format="ICO", sizes=sizes)
    except Exception:  # no Pillow: single-entry ICO that wraps the PNG
        header = struct.pack("<HHH", 0, 1, 1)
        entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(data), 22)
        path.write_bytes(header + entry + data)
    return path


# --------------------------------------------------------------------------- hotkey combos
MOD_ORDER = ("ctrl", "shift", "alt")
MODIFIER_NAMES = {
    "ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl",
    "shift": "shift", "shift_l": "shift", "shift_r": "shift",
    "alt": "alt", "alt_l": "alt", "alt_r": "alt", "alt_gr": "alt",
}
# Some platforms report modifiers as raw key codes instead of named keys (e.g. Alt as Meta_L on X11).
_MODIFIER_VKS = {
    "shift": {65505, 65506},
    "ctrl": {65507, 65508},
    "alt": {65511, 65512, 65513, 65514, 65027},
}
if sys.platform == "win32":
    _MODIFIER_VKS["shift"] |= {16, 160, 161}
    _MODIFIER_VKS["ctrl"] |= {17, 162, 163}
    _MODIFIER_VKS["alt"] |= {18, 164, 165}

_SHIFTED_DIGITS = {33: "1", 64: "2", 35: "3", 36: "4", 37: "5", 94: "6", 38: "7", 42: "8", 40: "9", 41: "0"}
_MAIN_RE = re.compile(r"^(?:[a-z0-9]|vk\d+|u\d+)$")
_NOT_A_HOTKEY = set(MODIFIER_NAMES) | {"cmd", "cmd_l", "cmd_r", "caps_lock", "num_lock", "scroll_lock", "esc"}
_VK_LABELS = {186: ";", 187: "=", 188: ",", 189: "-", 190: ".", 191: "/", 192: "`",
              219: "[", 220: "\\", 221: "]", 222: "'"}


def modifier_of(special, vk):
    """'ctrl' / 'shift' / 'alt' if this key is one of those modifiers, else None."""
    if special:
        return MODIFIER_NAMES.get(special)
    if isinstance(vk, int):
        for group, vks in _MODIFIER_VKS.items():
            if vk in vks:
                return group
    return None


def key_parts(key):
    special = key.name if (Key is not None and isinstance(key, Key)) else None
    return special, getattr(key, "char", None), getattr(key, "vk", None)


def key_id(special, char, vk):
    """A stable id so a key's press and release always match, whatever shift state."""
    if special:
        return "S:" + special
    if char and len(char) == 1 and char.isalpha():
        return "L:" + char.lower()
    if isinstance(vk, int):
        if 65 <= vk <= 90 or 97 <= vk <= 122:
            return "L:" + chr(vk).lower()
        return "V:%d" % vk
    if char:
        return "C:" + char
    return None


def letter_of(key):
    """Lower-case letter for a letter key even while Ctrl/Alt are held, else None."""
    special, char, vk = key_parts(key)
    if special:
        return None
    if char and len(char) == 1 and char.isalpha():
        return char.lower()
    if isinstance(vk, int) and (65 <= vk <= 90 or 97 <= vk <= 122):
        return chr(vk).lower()
    return None


def key_name(key):
    """Canonical name of a (non-modifier) key: 'q', '1', 'f8', 'space', 'vk187' ..."""
    special, char, vk = key_parts(key)
    if special:
        return special
    letter = letter_of(key)
    if letter and letter.isascii():
        return letter
    if isinstance(vk, int):
        if 48 <= vk <= 57:
            return chr(vk)
        if sys.platform != "win32" and vk in _SHIFTED_DIGITS:
            return _SHIFTED_DIGITS[vk]
        return "vk%d" % vk
    if char and len(char) == 1:
        return char if char.isdigit() and char.isascii() else "u%d" % ord(char)
    return None


def build_combo(mods, name):
    return "+".join([m for m in MOD_ORDER if m in mods] + [name])


def normalize_combo(text):
    """'Ctrl+1' -> 'ctrl+1'.  '' means 'no hotkey'.  Returns None if the text is not a valid hotkey."""
    if text is None:
        return ""
    text = str(text).strip().lower()
    if not text:
        return ""
    mods, main = set(), None
    for part in (p.strip() for p in text.split("+")):
        part = {"control": "ctrl"}.get(part, part)
        if part in MOD_ORDER:
            mods.add(part)
        elif main is None and part:
            main = part
        else:
            return None
    if main is None or main in _NOT_A_HOTKEY:
        return None
    if Key is not None:
        valid = bool(_MAIN_RE.match(main)) or main in Key.__members__
    else:
        valid = bool(re.match(r"^[a-z][a-z0-9_]*$", main)) or bool(_MAIN_RE.match(main))
    return build_combo(mods, main) if valid else None


def _main_label(name):
    if re.fullmatch(r"f\d{1,2}", name):
        return name.upper()
    if len(name) == 1:
        return name.upper()
    m = re.fullmatch(r"vk(\d+)", name)
    if m:
        v = int(m.group(1))
        if sys.platform == "win32":
            if 96 <= v <= 105:
                return "Num%d" % (v - 96)
            if v in _VK_LABELS:
                return _VK_LABELS[v]
        elif 65456 <= v <= 65465:
            return "Num%d" % (v - 65456)
        return "Key %d" % v
    m = re.fullmatch(r"u(\d+)", name)
    if m:
        return chr(int(m.group(1)))
    return name.replace("_", " ").title()


def format_combo(combo):
    if not combo:
        return "(none)"
    parts = combo.split("+")
    return "+".join([p.capitalize() for p in parts[:-1]] + [_main_label(parts[-1])])


# --------------------------------------------------------------------------- settings
SETTINGS_PATH = Path.home() / ".minitask_settings.json"
LAST_PATH = Path.home() / ".minitask_last.macro"
MOVE_INTERVAL = 0.01      # seconds between recorded mouse-move samples
CLICK_MIN_HOLD = 0.04     # a click is never shorter than this on playback (fast speeds drop clicks)
KEY_MIN_HOLD = 0.02
INJECT_WINDOW = 0.25      # keys we pressed ourselves are ignored by the hotkeys for this long
ECHO_WINDOW = 0.1         # how long we wait for the listener to echo a modifier we pressed

DEFAULTS = {
    "speed": 1.0,
    "cycles": 1,              # 0 = repeat until stopped
    "interval": 0.0,          # seconds between repeats
    "hotkey_record": "ctrl+shift+alt+r",
    "hotkey_play": "ctrl+shift+alt+p",
    "record_moves": True,
    "minimize": True,
    "always_on_top": True,
    "click_pause_ms": 25,     # let the pointer settle before each mouse press
    "run_as_admin": False,
}
_OLD_SCHEMES = {"tinytask": ("ctrl+shift+alt+r", "ctrl+shift+alt+p"), "fkeys": ("f8", "f9"), "off": ("", "")}


def sanitize_settings(s):
    s = dict(s)
    if "hotkey_record" not in s and s.get("hotkeys") in _OLD_SCHEMES:  # settings from MiniTask 2.x
        s["hotkey_record"], s["hotkey_play"] = _OLD_SCHEMES[s["hotkeys"]]
    out = dict(DEFAULTS)
    out.update({k: v for k, v in s.items() if k in DEFAULTS})
    try:
        out["speed"] = min(10.0, max(0.1, float(out["speed"])))
    except (TypeError, ValueError):
        out["speed"] = DEFAULTS["speed"]
    try:
        out["cycles"] = max(0, int(float(out["cycles"])))
    except (TypeError, ValueError):
        out["cycles"] = DEFAULTS["cycles"]
    try:
        out["interval"] = min(3600.0, max(0.0, float(out["interval"])))
    except (TypeError, ValueError):
        out["interval"] = DEFAULTS["interval"]
    try:
        out["click_pause_ms"] = min(1000, max(0, int(float(out["click_pause_ms"]))))
    except (TypeError, ValueError):
        out["click_pause_ms"] = DEFAULTS["click_pause_ms"]
    for k in ("hotkey_record", "hotkey_play"):
        c = normalize_combo(out[k])
        out[k] = DEFAULTS[k] if c is None else c
    if out["hotkey_record"] and out["hotkey_record"] == out["hotkey_play"]:
        out["hotkey_play"] = DEFAULTS["hotkey_play"] if DEFAULTS["hotkey_play"] != out["hotkey_record"] else ""
    for k in ("record_moves", "minimize", "always_on_top", "run_as_admin"):
        out[k] = bool(out[k])
    return out


def load_settings(path=None):
    try:
        with open(path or SETTINGS_PATH, encoding="utf-8") as f:
            return sanitize_settings(json.load(f))
    except Exception:
        return sanitize_settings({})


def save_settings(settings, path=None):
    try:
        with open(path or SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
    except OSError:
        pass


# --------------------------------------------------------------------------- admin (Windows)
def is_admin():
    try:
        if sys.platform == "win32":
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except Exception:
        return False


def relaunch_as_admin(argv):
    """Ask Windows (UAC prompt) to restart this program with administrator rights."""
    if sys.platform != "win32":
        return False
    try:
        params = list(argv) if FROZEN else [str(Path(__file__).resolve())] + list(argv)
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable,
                                                 subprocess.list2cmdline(params), None, 1)
        return rc > 32
    except Exception:
        return False


# --------------------------------------------------------------------------- macro files
EVENT_TYPES = {"move", "click", "scroll", "key"}


def validate_events(events):
    if not isinstance(events, list):
        raise ValueError("macro file does not contain an event list")
    clean = []
    for e in events:
        if not isinstance(e, dict) or e.get("type") not in EVENT_TYPES:
            raise ValueError("macro file contains an unknown event")
        float(e["t"])
        clean.append(e)
    clean.sort(key=lambda e: e["t"])  # stable, keeps same-time order
    return clean


def save_macro(path, events, playback=None):
    data = {"app": APP, "version": 2, "playback": playback or {}, "events": events}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def load_macro(path):
    """Returns (events, playback_dict_or_None). Accepts the old plain-list format too."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return validate_events(data), None
    if isinstance(data, dict) and "events" in data:
        return validate_events(data["events"]), data.get("playback") or None
    raise ValueError("not a MiniTask macro file")


def compile_macro(events, playback, dest, frozen=FROZEN, exe=None):
    """
    Turn a macro into a stand-alone player. Returns the list of files created.

    Running as MiniTask.exe:  copies the exe to <dest>.exe and writes <dest>.mtc next to it.
                              Double-clicking the copy plays the macro (keep both files together).
    Running from source:      writes <dest>.mtc and a small launcher (.bat / .sh).
    """
    dest = Path(dest)
    mtc = dest.with_suffix(".mtc")
    if frozen:
        exe = Path(exe or sys.executable)
        target = dest.with_suffix(".exe") if sys.platform == "win32" else dest
        if target.resolve() == exe.resolve():
            raise ValueError("Choose a different name - that would overwrite the running program.")
        mtc = target.with_suffix(".mtc")
        save_macro(mtc, events, playback)
        shutil.copy2(exe, target)
        return [target, mtc]
    save_macro(mtc, events, playback)
    script = Path(__file__).resolve()
    if os.name == "nt":
        launcher = dest.with_suffix(".bat")
        launcher.write_text(f'@echo off\r\npython "{script}" "{mtc.resolve()}"\r\n', encoding="utf-8")
    else:
        launcher = dest.with_suffix(".sh")
        launcher.write_text(f'#!/bin/sh\npython3 "{script}" "{mtc.resolve()}"\n', encoding="utf-8")
        launcher.chmod(0o755)
    return [launcher, mtc]


def key_to_json(key):
    special, char, vk = key_parts(key)
    if special:
        return {"special": special}
    return {"char": char, "vk": vk}


def key_id_from_json(d):
    return key_id(d.get("special"), d.get("char"), d.get("vk"))


def key_from_json(d):
    if d.get("special"):
        return getattr(Key, d["special"], None)
    if isinstance(d.get("vk"), int):
        return KeyCode.from_vk(d["vk"])
    if d.get("char"):
        return KeyCode.from_char(d["char"])
    return None


def balance_events(events):
    """Append releases for any key / mouse button the recording left held down."""
    held_keys, held_btns = {}, {}
    for e in events:
        if e["type"] == "key":
            kid = key_id_from_json(e["key"])
            if kid is None:
                continue
            if e["pressed"]:
                held_keys[kid] = e["key"]
            else:
                held_keys.pop(kid, None)
        elif e["type"] == "click":
            if e["pressed"]:
                held_btns[e["button"]] = e
            else:
                held_btns.pop(e["button"], None)
    t = events[-1]["t"] if events else 0.0
    out = list(events)
    for kj in held_keys.values():
        out.append({"t": t, "type": "key", "pressed": False, "key": kj})
    for b, e in held_btns.items():
        out.append({"t": t, "type": "click", "x": e["x"], "y": e["y"], "button": b, "pressed": False})
    return out


# --------------------------------------------------------------------------- engine
class Engine:
    """Recording + playback, no GUI. Reports through notify(kind, **info) from any thread."""

    def __init__(self, settings, notify=None):
        self.settings = sanitize_settings(settings)
        self.notify = notify or (lambda kind, **kw: None)
        self.events = []
        self.recording = False
        self.playing = False
        self.ignore_rect = None  # callable -> (x1, y1, x2, y2) or None: our own window
        self.mouse_ctl = mouse.Controller()
        self.kb_ctl = keyboard.Controller()
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._t0 = 0.0
        self._last_move = -1.0
        self._rec_keys = {}
        self._rec_buttons = set()
        self._held_mods = set()
        self._suppressed = {}     # hotkey main key -> time of last event (ignores auto-repeat)
        self._inject_ts = {}      # keys MiniTask pressed itself -> time
        self._echo = {}           # modifier group -> queue of (time, pressed) we injected
        self._capture = False
        self._listeners = []
        self._pl_keys, self._pl_buttons = {}, {}

    # ----- helpers
    def playback_settings(self):
        s = self.settings
        return {"speed": s["speed"], "cycles": s["cycles"], "interval": s["interval"]}

    def duration(self):
        return self.events[-1]["t"] if self.events else 0.0

    def _t(self):
        return time.perf_counter() - self._t0

    def _append(self, event):
        with self._lock:
            if self.recording:
                self.events.append(event)

    def _in_own_window(self, x, y):
        fn = self.ignore_rect
        if not fn:
            return False
        r = fn()
        return bool(r) and r[0] <= x <= r[2] and r[1] <= y <= r[3]

    # ----- listeners
    def start_listeners(self):
        if self._listeners:
            return
        self._listeners = [
            mouse.Listener(on_move=self.on_move, on_click=self.on_click, on_scroll=self.on_scroll),
            keyboard.Listener(on_press=self.on_key_press, on_release=self.on_key_release),
        ]
        for lst in self._listeners:
            lst.daemon = True
            lst.start()

    def stop_listeners(self):
        for lst in self._listeners:
            try:
                lst.stop()
            except Exception:
                pass
        self._listeners = []

    # ----- recording
    def start_record(self):
        with self._lock:
            if self.recording or self.playing:
                return False
            self.events = []
            self._rec_keys = {}
            self._rec_buttons = set()
            self._last_move = -1.0
            self._t0 = time.perf_counter()
            if self.settings["record_moves"]:  # remember where the pointer started
                try:
                    x, y = self.mouse_ctl.position
                    self.events.append({"t": 0.0, "type": "move", "x": int(x), "y": int(y)})
                except Exception:
                    pass
            self.recording = True
        self.notify("record_started")
        return True

    def stop_record(self):
        with self._lock:
            if not self.recording:
                return False
            self.recording = False
            ev = self.events
            # Drop modifier presses left over from the "stop" hotkey itself (e.g. the Ctrl of Ctrl+1).
            while ev and ev[-1]["type"] == "key" and ev[-1]["pressed"] and \
                    modifier_of(ev[-1]["key"].get("special"), ev[-1]["key"].get("vk")):
                ev.pop()
            self.events = balance_events(ev)
        self.notify("record_stopped", count=len(self.events), duration=self.duration())
        return True

    def on_move(self, x, y, injected=False):
        try:
            if not (self.recording and self.settings["record_moves"]):
                return
            t = self._t()
            if t - self._last_move < MOVE_INTERVAL or self._in_own_window(x, y):
                return
            self._last_move = t
            self._append({"t": t, "type": "move", "x": x, "y": y})
        except Exception:
            pass

    def on_click(self, x, y, button, pressed, injected=False):
        try:
            if not self.recording:
                return
            name = button.name
            if pressed:
                if self._in_own_window(x, y):
                    return
                self._rec_buttons.add(name)
            else:
                if name not in self._rec_buttons:
                    return
                self._rec_buttons.discard(name)
            self._append({"t": self._t(), "type": "click", "x": x, "y": y,
                          "button": name, "pressed": bool(pressed)})
        except Exception:
            pass

    def on_scroll(self, x, y, dx, dy, injected=False):
        try:
            if self.recording and not self._in_own_window(x, y):
                self._append({"t": self._t(), "type": "scroll", "x": x, "y": y, "dx": dx, "dy": dy})
        except Exception:
            pass

    # ----- keyboard + hotkeys
    def begin_capture(self):
        """The next key / combination pressed is reported via notify('captured', combo=...)."""
        self._capture = True

    def cancel_capture(self):
        self._capture = False

    def _capture_key(self, key, special):
        if special in ("cmd", "cmd_l", "cmd_r", "caps_lock", "num_lock", "scroll_lock"):
            return
        if special == "esc":
            self._capture = False
            self.notify("captured", combo=None, invalid=False)
            return
        name = key_name(key)
        combo = normalize_combo(build_combo(self._held_mods, name)) if name else None
        self._capture = False
        if name:
            self._suppressed[name] = time.perf_counter()
        self.notify("captured", combo=combo, invalid=combo is None)

    def _hotkey_for(self, name):
        combo = build_combo(self._held_mods, name)
        s = self.settings
        if combo == s["hotkey_record"]:
            return "record"
        if combo == s["hotkey_play"]:
            return "play"
        return None

    def _expect_echo(self, group, pressed):
        """We are about to press/release a modifier: its echo will come back through the listener."""
        self._echo.setdefault(group, collections.deque()).append((time.perf_counter(), pressed))

    def _consume_echo(self, group, pressed):
        q = self._echo.get(group)
        now = time.perf_counter()
        while q and now - q[0][0] > ECHO_WINDOW:
            q.popleft()  # the echo never came (or is long gone) - forget it
        if q and q[0][1] == pressed:
            q.popleft()
            return True
        return False

    def _is_injected(self, key, injected, pressed):
        """True for keys MiniTask itself is pressing during playback (they must never act as hotkeys,
        and must not disturb the Ctrl/Shift/Alt state of the keys you are physically holding)."""
        if not self.playing:
            return False
        # pynput's own `injected` flag is deliberately NOT trusted: remote-desktop tools (RDP, Parsec ...)
        # deliver your real key presses as "injected", and the stop hotkey must keep working for them.
        special, _, vk = key_parts(key)
        mod = modifier_of(special, vk)
        if mod:  # match the echo of a modifier we pressed; anything else is the real keyboard
            return self._consume_echo(mod, pressed)
        t = self._inject_ts.get(key_name(key))
        return t is not None and time.perf_counter() - t < INJECT_WINDOW

    def on_key_press(self, key, injected=False):
        try:
            if self._is_injected(key, injected, True):
                return
            special, _, vk = key_parts(key)
            mod = modifier_of(special, vk)
            if mod:
                self._held_mods.add(mod)
                if self.recording and not self._capture:
                    self._record_key(key, True)
                return
            if self._capture:
                self._capture_key(key, special)
                return
            name = key_name(key)
            action = self._hotkey_for(name) if name else None
            if action:
                now = time.perf_counter()
                last = self._suppressed.get(name)
                self._suppressed[name] = now
                if last is None or now - last > 1.5:  # a held key auto-repeats; act only once
                    self._run_hotkey(action)
                return
            if self.recording:
                self._record_key(key, True)
        except Exception:
            pass

    def on_key_release(self, key, injected=False):
        try:
            if self._is_injected(key, injected, False):
                return
            special, _, vk = key_parts(key)
            mod = modifier_of(special, vk)
            if mod:
                self._held_mods.discard(mod)
            else:
                name = key_name(key)
                if name in self._suppressed:
                    del self._suppressed[name]
                    return
            if self.recording and not self._capture:
                self._record_key(key, False)
        except Exception:
            pass

    def _record_key(self, key, pressed):
        special, char, vk = key_parts(key)
        kid = key_id(special, char, vk)
        if kid is None:
            return
        if pressed:
            kj = key_to_json(key)
            self._rec_keys[kid] = kj
        else:
            kj = self._rec_keys.pop(kid, None)
            if kj is None:  # released something we never saw pressed (e.g. the start hotkey)
                return
        self._append({"t": self._t(), "type": "key", "pressed": pressed, "key": kj})

    def _run_hotkey(self, action):
        if action == "record":
            if self.recording:
                self.stop_record()
            elif not self.playing:
                self.start_record()
        elif action == "play":
            if self.playing:
                self.stop_play()
            elif not self.recording:
                self.play()

    # ----- playback
    def play(self, speed=None, cycles=None, interval=None):
        s = self.settings
        speed = s["speed"] if speed is None else speed
        cycles = s["cycles"] if cycles is None else cycles
        interval = s["interval"] if interval is None else interval
        with self._lock:
            if self.recording or self.playing or not self.events:
                return False
            self.playing = True
            self._stop.clear()
            events = list(self.events)
        self.notify("play_started")  # before the thread, so it always arrives first
        threading.Thread(target=self._play_thread,
                         args=(events, max(0.01, float(speed)), int(cycles), float(interval)),
                         daemon=True).start()
        return True

    def stop_play(self):
        self._stop.set()

    def _sleep_until(self, deadline):
        """Sleep until `deadline` (perf_counter time). False if playback was stopped."""
        while True:
            if self._stop.is_set():
                return False
            rem = deadline - time.perf_counter()
            if rem <= 0:
                return True
            if rem > 0.02:
                self._stop.wait(rem - 0.01)
            else:
                time.sleep(0.0005)

    def _wait_modifiers_released(self, timeout=3.0):
        """Playback started from a hotkey must not begin while Ctrl/Shift/Alt are still held,
        or the macro's first clicks would become Ctrl-clicks / Shift-clicks."""
        end = time.perf_counter() + timeout
        while self._held_mods and time.perf_counter() < end:
            if self._stop.wait(0.02):
                return False
        return not self._stop.is_set()

    def _play_thread(self, events, speed, cycles, interval):
        self._pl_keys, self._pl_buttons = {}, {}
        cycle, error, completed = 0, None, False
        try:
            if self._wait_modifiers_released():
                while True:
                    cycle += 1
                    self.notify("play_progress", cycle=cycle, cycles=cycles)
                    if not self._play_once(events, speed):
                        break
                    if cycles and cycle >= cycles:
                        completed = True
                        break
                    if not self._sleep_until(time.perf_counter() + max(interval, 0.002)):
                        break
        except Exception as ex:  # pragma: no cover - defensive
            error = ex
        finally:
            self._release_held()
            self.playing = False
            self.notify("play_stopped", cycles_done=cycle, completed=completed, error=error)

    def _play_once(self, events, speed):
        t0 = time.perf_counter()
        for e in events:
            if not self._sleep_until(t0 + e["t"] / speed):
                return False
            self._do(e)
        return True

    def _move_to(self, x, y):
        """Put the pointer exactly on (x, y) and confirm it got there (retry if the OS ignored us)."""
        ctl = self.mouse_ctl
        for _ in range(4):
            ctl.position = (x, y)
            try:
                cx, cy = ctl.position
            except Exception:
                return
            if abs(cx - x) <= 1 and abs(cy - y) <= 1:
                return
            time.sleep(0.005)

    def _do(self, e):
        try:
            typ = e["type"]
            if typ == "move":
                self.mouse_ctl.position = (e["x"], e["y"])
            elif typ == "click":
                btn = getattr(mouse.Button, e["button"], None)
                if btn is None:
                    return
                self._move_to(e["x"], e["y"])
                if e["pressed"]:
                    pause = self.settings["click_pause_ms"] / 1000.0
                    if pause > 0:
                        time.sleep(pause)  # let the target window notice the pointer before the press
                    self.mouse_ctl.press(btn)
                    self._pl_buttons[btn] = time.perf_counter()
                else:
                    t_down = self._pl_buttons.pop(btn, None)
                    if t_down is not None:
                        wait = CLICK_MIN_HOLD - (time.perf_counter() - t_down)
                        if wait > 0:
                            time.sleep(wait)  # very fast playback must not shrink a click to nothing
                    self.mouse_ctl.release(btn)
            elif typ == "scroll":
                self._move_to(e["x"], e["y"])
                self.mouse_ctl.scroll(e["dx"], e["dy"])
            elif typ == "key":
                k = key_from_json(e["key"])
                if k is None:
                    return
                kid = key_id_from_json(e["key"])
                mod = modifier_of(*key_parts(k)[::2])
                self._inject_ts[key_name(k)] = time.perf_counter()
                if e["pressed"]:
                    if mod:
                        self._expect_echo(mod, True)
                    self.kb_ctl.press(k)
                    self._pl_keys[kid] = (k, time.perf_counter())
                else:
                    held = self._pl_keys.pop(kid, None)
                    if held is not None:
                        wait = KEY_MIN_HOLD - (time.perf_counter() - held[1])
                        if wait > 0:
                            time.sleep(wait)
                    if mod:
                        self._expect_echo(mod, False)
                    self.kb_ctl.release(k)
                    self._inject_ts[key_name(k)] = time.perf_counter()
        except Exception:
            pass  # one bad event must not abort the macro

    def _release_held(self):
        """If playback is interrupted, never leave keys / buttons stuck down."""
        for k, _ in list(self._pl_keys.values()):
            try:
                self._inject_ts[key_name(k)] = time.perf_counter()
                self.kb_ctl.release(k)
            except Exception:
                pass
        for b in list(self._pl_buttons):
            try:
                self.mouse_ctl.release(b)
            except Exception:
                pass
        self._pl_keys, self._pl_buttons = {}, {}


# --------------------------------------------------------------------------- theme
BG, CARD, CARD_HI = "#0f1117", "#181b25", "#222736"
LINE, TEXT, MUTED = "#2b3142", "#eef0f7", "#8b93a9"
ACCENT, ACCENT_HI = "#7c6cff", "#9184ff"
RED, RED_HI = "#ff4d6a", "#ff6b83"
GREEN, AMBER = "#3ddc97", "#ffb648"

FONT = {"win32": "Segoe UI", "darwin": "Helvetica Neue"}.get(sys.platform, "DejaVu Sans")


def _font(size, bold=False):
    return (FONT, size, "bold") if bold else (FONT, size)


def _px(widget, n):
    """Logical pixels -> screen pixels, so the layout scales along with the fonts."""
    scale = widget.winfo_fpixels("1i") / (72.0 if sys.platform == "darwin" else 96.0)
    return int(round(n * scale))


def _round_rect(cv, x1, y1, x2, y2, r, **kw):
    pts = (x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r,
           x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1)
    return cv.create_polygon(pts, smooth=True, **kw)


def _dark_titlebar(win):
    """Ask Windows 10/11 for a dark title bar to match the theme."""
    if sys.platform != "win32":
        return
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        on = ctypes.c_int(1)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (new, old)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    ctypes.c_void_p(hwnd), attr, ctypes.byref(on), ctypes.sizeof(on)) == 0:
                break
    except Exception:
        pass


class FlatButton(tk.Canvas if tk else object):
    """Rounded button with hover / press states and an optional drawn icon."""

    def __init__(self, master, text, command, width, height=36, icon=None,
                 color=CARD_HI, hover=LINE, fg=TEXT, size=10):
        self.w, self.h = _px(master, width), _px(master, height)
        super().__init__(master, width=self.w, height=self.h, bg=master["bg"],
                         highlightthickness=0, bd=0, cursor="hand2", takefocus=1)
        self.text, self.icon, self.command = text, icon, command
        self.color, self.hover, self.fg, self.size = color, hover, fg, size
        self._over = self._down = False
        self.bind("<Enter>", lambda e: self._set(over=True))
        self.bind("<Leave>", lambda e: self._set(over=False, down=False))
        self.bind("<ButtonPress-1>", lambda e: self._set(down=True))
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<space>", lambda e: self.command())
        self.bind("<Return>", lambda e: self.command())
        self.bind("<FocusIn>", lambda e: self._draw())
        self.bind("<FocusOut>", lambda e: self._draw())
        self._draw()

    def _set(self, over=None, down=None):
        if over is not None:
            self._over = over
        if down is not None:
            self._down = down
        self._draw()

    def _release(self, _event):
        fire = self._down and self._over
        self._set(down=False)
        if fire:
            self.command()

    def restyle(self, text=None, icon=None, color=None, hover=None):
        self.text = self.text if text is None else text
        self.icon = self.icon if icon is None else icon
        self.color = self.color if color is None else color
        self.hover = self.hover if hover is None else hover
        self._draw()

    def _draw(self):
        self.delete("all")
        fill = self.hover if self._over else self.color
        focused = self.focus_get() is self
        _round_rect(self, 1, 1, self.w - 1, self.h - 1, _px(self, 10), fill=fill,
                    outline=TEXT if focused else fill)
        dy = 1 if self._down else 0
        label = self.create_text(self.w // 2, self.h // 2 + dy, text=self.text, fill=self.fg,
                                 font=_font(self.size, True))
        if not self.icon:
            return
        s, gap = _px(self, 5), _px(self, 8)
        x1, _, x2, _ = self.bbox(label)
        self.move(label, s + gap // 2, 0)
        cx, cy = x1 - gap // 2, self.h // 2 + dy
        if self.icon == "record":
            self.create_oval(cx - s, cy - s, cx + s, cy + s, fill=self.fg, outline="")
        elif self.icon == "play":
            self.create_polygon(cx - s + 1, cy - s - 1, cx + s + 1, cy, cx - s + 1, cy + s + 1,
                                fill=self.fg, outline="")
        elif self.icon == "stop":
            self.create_rectangle(cx - s + 1, cy - s + 1, cx + s - 1, cy + s - 1,
                                  fill=self.fg, outline="")


class Toggle(tk.Canvas if tk else object):
    """On/off switch bound to a BooleanVar."""

    def __init__(self, master, variable):
        self.w, self.h = _px(master, 40), _px(master, 22)
        super().__init__(master, width=self.w, height=self.h, bg=master["bg"],
                         highlightthickness=1, highlightbackground=master["bg"],
                         highlightcolor=TEXT, bd=0, cursor="hand2", takefocus=1)
        self.var = variable
        self.bind("<Button-1>", self.flip)
        self.bind("<space>", self.flip)
        self._draw()

    def flip(self, _event=None):
        self.var.set(not self.var.get())
        self._draw()

    def _draw(self):
        self.delete("all")
        on, pad = self.var.get(), _px(self, 3)
        _round_rect(self, 1, 1, self.w, self.h, self.h // 2, fill=ACCENT if on else LINE)
        d = self.h - 2 * pad
        x = self.w - d - pad if on else pad + 1
        self.create_oval(x, pad + 1, x + d, pad + d, fill=TEXT, outline="")


# --------------------------------------------------------------------------- GUI
class App:
    def __init__(self, root, engine, player_mode=False):
        self.root = root
        self.e = engine
        self.player_mode = player_mode
        self.q = queue.Queue()
        self._on_capture = None
        engine.notify = lambda kind, **kw: self.q.put((kind, kw))
        engine.ignore_rect = lambda: self._rect
        self._rect = None
        self._minimized_by_us = False
        self._mode = "ready"          # ready / recording / playing
        self._message = ""
        self._cycle_text = ""
        self._cycle_start = 0.0
        self._frame = 0
        self._build()
        self.apply_window_prefs()
        for ev in ("<Configure>", "<Map>", "<Unmap>"):
            root.bind(ev, self._update_rect)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.after(30, self._pump)

    # ----- layout
    def _build(self):
        r = self.root
        r.title(APP + (" (admin)" if sys.platform == "win32" and is_admin() else ""))
        r.configure(bg=BG)
        r.resizable(False, False)
        small_icon = None
        try:
            self._icon = tk.PhotoImage(data=ICON_PNG_B64)
            r.iconphoto(True, self._icon)
            small_icon = self._icon.subsample(max(1, round(256 / _px(r, 30))))
        except Exception:
            pass
        self._small_icon = small_icon
        width, gap = 336, _px(r, 8)

        body = tk.Frame(r, bg=BG)
        body.pack(padx=_px(r, 14), pady=_px(r, 12))

        head = tk.Frame(body, bg=BG)
        head.pack(fill="x", pady=(0, gap))
        if small_icon:
            tk.Label(head, image=small_icon, bg=BG, bd=0).pack(side="left", padx=(0, gap))
        tk.Label(head, text=APP, bg=BG, fg=TEXT, font=_font(14, True)).pack(side="left")
        tk.Label(head, text="compiled" if self.player_mode else "v" + VERSION, bg=BG, fg=MUTED,
                 font=_font(9)).pack(side="left", padx=(_px(r, 6), 0), pady=(_px(r, 4), 0))
        if not self.player_mode:
            FlatButton(head, "Prefs", self.open_prefs, width=64, height=30, size=9).pack(side="right")

        self.cw, self.ch = _px(r, width), _px(r, 108)
        self.card = tk.Canvas(body, width=self.cw, height=self.ch, bg=BG, highlightthickness=0)
        self.card.pack()

        row = tk.Frame(body, bg=BG)
        row.pack(fill="x", pady=(gap, 0))
        if self.player_mode:
            self.btn_play = FlatButton(row, "Stop", self.toggle_play, width=width, height=46,
                                       icon="stop", color=RED, hover=RED_HI, size=11)
            self.btn_play.pack()
        else:
            half = (width - 8) / 2
            self.btn_rec = FlatButton(row, "Record", self.toggle_record, width=half, height=46,
                                      icon="record", color=RED, hover=RED_HI, size=11)
            self.btn_play = FlatButton(row, "Play", self.toggle_play, width=half, height=46,
                                       icon="play", color=ACCENT, hover=ACCENT_HI, size=11)
            self.btn_rec.pack(side="left")
            self.btn_play.pack(side="right")

            files = tk.Frame(body, bg=BG)
            files.pack(fill="x", pady=(gap, 0))
            third = (width - 16) / 3
            for i, (text, cmd) in enumerate((("Open", self.open_file), ("Save", self.save_file),
                                             ("Compile", self.compile))):
                FlatButton(files, text, cmd, width=third, height=32, size=9).pack(
                    side="left", padx=(0 if i == 0 else gap, 0))

        self.hint = tk.Frame(body, bg=BG)
        self.hint.pack(pady=(_px(r, 10), 0))
        self.refresh_hint()
        self._draw_card()
        _dark_titlebar(r)

    def _ready_text(self):
        return "Ready to play" if self.e.events else "Nothing recorded yet"

    def set_status(self, text):
        self._message = text
        self._draw_card()

    def refresh_hint(self):
        for child in self.hint.winfo_children():
            child.destroy()
        s = self.e.settings
        pairs = (("Record", "hotkey_record"), ("Play / Stop", "hotkey_play"))
        for label, key in pairs[1:] if self.player_mode else pairs:
            line = tk.Frame(self.hint, bg=BG)
            line.pack(anchor="e")
            tk.Label(line, text=label, bg=BG, fg=MUTED, font=_font(9)).pack(side="left")
            tk.Label(line, text=format_combo(s[key]), bg=CARD_HI, fg=TEXT, font=_font(8, True),
                     padx=_px(self.root, 7)).pack(side="left", padx=(_px(self.root, 6), 0), pady=1)

    # ----- status card
    def _draw_card(self):
        cv, w, h = self.card, self.cw, self.ch
        p = lambda n: _px(cv, n)
        cv.delete("all")
        _round_rect(cv, 0, 0, w, h, p(14), fill=CARD, outline=CARD)
        mode, s = self._mode, self.e.settings
        color = {"recording": RED, "playing": ACCENT}.get(mode, GREEN if self.e.events else AMBER)
        title = {"recording": "RECORDING", "playing": "PLAYING"}.get(mode, "READY")
        if mode == "recording" and (self._frame // 12) % 2:
            dot = CARD_HI  # blink
        else:
            dot = color
        cv.create_oval(p(16), p(16), p(25), p(25), fill=dot, outline="")
        cv.create_text(p(32), p(20), text=title, anchor="w", fill=color, font=_font(9, True))
        if mode == "playing":
            cv.create_text(w - p(16), p(20), text=self._cycle_text, anchor="e", fill=MUTED,
                           font=_font(9))

        seconds = self.e._t() if mode == "recording" else self.e.duration()
        cv.create_text(p(16), p(52), anchor="w", fill=TEXT, font=_font(22, True),
                       text="%02d:%04.1f" % divmod(int(seconds * 10) / 10.0, 60))
        repeat = "\u221e" if s["cycles"] == 0 else "%d\u00d7" % s["cycles"]
        cv.create_text(w - p(16), p(44), anchor="e", fill=TEXT, font=_font(10, True),
                       text=f"{len(self.e.events):,} events")
        cv.create_text(w - p(16), p(62), anchor="e", fill=MUTED, font=_font(9),
                       text=f"{s['speed']:g}\u00d7 speed \u00b7 repeat {repeat}")

        message = self._message or self._ready_text()
        if len(message) > 44:
            message = message[:43] + "\u2026"
        cv.create_text(p(16), p(83), anchor="w", text=message, fill=MUTED, font=_font(9))

        x1, x2, y = p(16), w - p(16), p(97)
        cv.create_line(x1, y, x2, y, fill=LINE, width=p(4), capstyle="round")
        if mode == "playing":
            total = self.e.duration() / max(0.01, s["speed"])
            done = min(1.0, (time.perf_counter() - self._cycle_start) / total) if total > 0 else 1.0
            if done > 0:
                cv.create_line(x1, y, x1 + (x2 - x1) * done, y, fill=ACCENT, width=p(4),
                               capstyle="round")

    def apply_window_prefs(self):
        try:
            self.root.attributes("-topmost", bool(self.e.settings["always_on_top"]))
        except Exception:
            pass

    # ----- own-window tracking (clicks on our window are not recorded)
    def _update_rect(self, *_):
        try:
            if self.root.state() != "normal":
                self._rect = None
                return
            x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
            w, h = self.root.winfo_width(), self.root.winfo_height()
            self._rect = (x - 10, y - 45, x + w + 10, y + h + 10)
        except Exception:
            self._rect = None

    # ----- engine -> UI
    def _pump(self):
        try:
            while True:
                kind, kw = self.q.get_nowait()
                try:
                    self._handle(kind, kw)
                except Exception as ex:  # keep the pump alive no matter what
                    self.set_status(f"Error: {ex}")
        except queue.Empty:
            pass
        self._frame += 1
        if self._mode != "ready" and self._frame % 2 == 0:
            try:
                self._draw_card()  # live timer, blinking dot, progress bar
            except Exception:
                pass
        self.root.after(30, self._pump)

    def _show_play_button(self, playing):
        if playing:
            self.btn_play.restyle("Stop", "stop", RED, RED_HI)
        else:
            self.btn_play.restyle("Play", "play", ACCENT, ACCENT_HI)

    def _handle(self, kind, kw):
        if kind == "record_started":
            self._mode = "recording"
            self.btn_rec.restyle("Stop", "stop")
            self.set_status("Capturing mouse and keyboard\u2026")
        elif kind == "record_stopped":
            self._mode = "ready"
            self.btn_rec.restyle("Record", "record")
            self.set_status(f"Recorded {kw['count']} events ({kw['duration']:.1f}s)")
            save_macro(LAST_PATH, self.e.events, self.e.playback_settings())
            self._restore()
        elif kind == "play_started":
            self._mode = "playing"
            self._cycle_text = ""
            self._cycle_start = time.perf_counter()
            self._show_play_button(True)
            self.set_status("Starting\u2026")
        elif kind == "play_progress":
            total = kw["cycles"] or "\u221e"
            self._cycle_text = f"Run {kw['cycle']} of {total}"
            self._cycle_start = time.perf_counter()
            self.set_status("Replaying your macro\u2026")
        elif kind == "play_stopped":
            self._mode = "ready"
            if not self.player_mode:
                self._show_play_button(False)
            self.set_status("Finished" if kw["completed"] else "Stopped")
            self._restore()
            if self.player_mode:
                self.quit()
        elif kind == "captured":
            cb, self._on_capture = self._on_capture, None
            if kw.get("invalid"):
                messagebox.showinfo(APP, "That key can't be used as a hotkey. Try another one.")
            if cb:
                cb(kw.get("combo"))

    def _restore(self):
        if self._minimized_by_us:
            self._minimized_by_us = False
            try:
                self.root.deiconify()
                self.root.lift()
            except Exception:
                pass

    def _minimize_for_button(self, which):
        """Get out of the way when started from a button - only safe if a hotkey can stop us."""
        if self.e.settings["minimize"] and self.e.settings[which] and not self.player_mode:
            self._minimized_by_us = True
            self.root.iconify()
            return True
        return False

    # ----- actions
    def toggle_record(self):
        if self.e.playing:
            return
        if self.e.recording:
            self.e.stop_record()
        elif self._minimize_for_button("hotkey_record"):
            self.root.after(600, self.e.start_record)
        else:
            self.e.start_record()

    def toggle_play(self):
        if self.e.playing:
            self.e.stop_play()
        elif self.e.recording:
            return
        elif not self.e.events:
            self.set_status("Nothing to play - record something first")
        elif self._minimize_for_button("hotkey_play"):
            self.root.after(600, self.e.play)
        else:
            self.e.play()

    def autoplay(self):
        if not self.e.play():
            self.set_status("Nothing to play")

    def open_file(self):
        if self.e.recording or self.e.playing:
            return
        path = filedialog.askopenfilename(
            title="Open macro",
            filetypes=[("MiniTask macro", "*.macro *.mtc"), ("All files", "*.*")])
        if not path:
            return
        try:
            self.e.events, _ = load_macro(path)
        except Exception as ex:
            messagebox.showerror(APP, f"Could not open file:\n{ex}")
            return
        self.set_status(f"Opened {Path(path).name}")

    def save_file(self):
        if not self.e.events:
            messagebox.showinfo(APP, "Nothing to save - record something first.")
            return
        path = filedialog.asksaveasfilename(
            title="Save macro", defaultextension=".macro",
            filetypes=[("MiniTask macro", "*.macro"), ("All files", "*.*")])
        if not path:
            return
        try:
            save_macro(path, self.e.events, self.e.playback_settings())
        except OSError as ex:
            messagebox.showerror(APP, f"Could not save:\n{ex}")
            return
        self.set_status(f"Saved {Path(path).name}")

    def compile(self):
        if not self.e.events:
            messagebox.showinfo(APP, "Nothing to compile - record something first.")
            return
        ext = ".exe" if FROZEN and sys.platform == "win32" else (
            "" if FROZEN else (".bat" if os.name == "nt" else ".sh"))
        path = filedialog.asksaveasfilename(
            title="Compile macro to a stand-alone player", defaultextension=ext,
            filetypes=[("Player", "*" + (ext or ".*")), ("All files", "*.*")])
        if not path:
            return
        try:
            files = compile_macro(self.e.events, self.e.playback_settings(), path)
        except Exception as ex:
            messagebox.showerror(APP, f"Could not compile:\n{ex}")
            return
        names = "\n".join("  " + str(f) for f in files)
        messagebox.showinfo(APP, f"Created:\n{names}\n\nKeep these files together. "
                                 "Run the first one to play the macro.")
        self.set_status("Compiled " + Path(files[0]).name)

    def open_prefs(self):
        s = self.e.settings
        win = tk.Toplevel(self.root)
        win.title("Preferences")
        win.configure(bg=BG)
        win.resizable(False, False)
        win.transient(self.root)
        p = lambda n: _px(win, n)
        body = tk.Frame(win, bg=BG)
        body.pack(padx=p(14), pady=p(12))

        def section(title):
            tk.Label(body, text=title, bg=BG, fg=MUTED, font=_font(8, True)).pack(
                anchor="w", pady=(p(8), p(4)))
            card = tk.Frame(body, bg=CARD, padx=p(12), pady=p(8))
            card.pack(fill="x")
            card.columnconfigure(0, weight=1)
            return card

        def label(card, text, row):
            tk.Label(card, text=text, bg=CARD, fg=TEXT, font=_font(10)).grid(
                row=row, column=0, sticky="w", pady=p(4), padx=(0, p(14)))

        # --- hotkeys
        hk = {"hotkey_record": tk.StringVar(value=s["hotkey_record"]),
              "hotkey_play": tk.StringVar(value=s["hotkey_play"])}
        shown = {k: tk.StringVar(value=format_combo(v.get())) for k, v in hk.items()}

        def set_hotkey(which, combo):
            hk[which].set(combo or "")
            shown[which].set(format_combo(combo))

        def capture(which):
            cap = tk.Toplevel(win)
            cap.title("Set hotkey")
            cap.configure(bg=BG)
            cap.transient(win)
            cap.resizable(False, False)
            tk.Label(cap, text="Press your key or combination", bg=BG, fg=TEXT,
                     font=_font(13, True)).pack(padx=p(28), pady=(p(20), p(6)))
            tk.Label(cap, text="For example:  Q,  F6,  Ctrl+1,  Ctrl+Shift+R\nEsc cancels",
                     bg=BG, fg=MUTED, font=_font(9)).pack(pady=(0, p(18)))

            def done(combo):
                self._on_capture = None
                try:
                    cap.destroy()
                    win.grab_set()
                except Exception:
                    pass
                if combo:
                    set_hotkey(which, combo)

            def closed():
                self.e.cancel_capture()
                done(None)

            cap.protocol("WM_DELETE_WINDOW", closed)
            _dark_titlebar(cap)
            try:
                cap.grab_set()
                cap.focus_set()  # so Space / Enter don't press a button behind this window
            except Exception:
                pass
            self._on_capture = done
            self.e.begin_capture()

        card = section("HOTKEYS")
        for i, (which, text) in enumerate((("hotkey_record", "Record"),
                                           ("hotkey_play", "Play / Stop"))):
            label(card, text, i)
            tk.Label(card, textvariable=shown[which], width=18, bg=CARD_HI, fg=TEXT,
                     font=_font(9, True), pady=p(4)).grid(row=i, column=1, padx=p(4))
            FlatButton(card, "Change", lambda w=which: capture(w), width=68, height=28,
                       size=9).grid(row=i, column=2, padx=p(2), pady=p(2))
            FlatButton(card, "Clear", lambda w=which: set_hotkey(w, ""), width=54, height=28,
                       size=9).grid(row=i, column=3, padx=p(2), pady=p(2))
        tk.Label(card, text="A single key works everywhere, so pick one you won't need to type.",
                 bg=CARD, fg=MUTED, font=_font(8)).grid(row=2, column=0, columnspan=4, sticky="w")

        # --- numbers
        speed = tk.StringVar(value=f"{s['speed']:g}")
        cycles = tk.StringVar(value=str(s["cycles"]))
        interval = tk.StringVar(value=f"{s['interval']:g}")
        pause = tk.StringVar(value=str(s["click_pause_ms"]))

        def stepper(card, row, var, lo, hi, step):
            box = tk.Frame(card, bg=CARD)
            box.grid(row=row, column=1, sticky="e", pady=p(3))

            def bump(delta):
                try:
                    value = float(var.get())
                except ValueError:
                    value = lo
                var.set(f"{round(min(hi, max(lo, value + delta)), 2):g}")

            FlatButton(box, "\u2212", lambda: bump(-step), width=28, height=28).pack(side="left")
            tk.Entry(box, textvariable=var, width=7, justify="center", bg=CARD_HI, fg=TEXT,
                     insertbackground=TEXT, relief="flat", font=_font(10),
                     highlightthickness=1, highlightbackground=CARD_HI,
                     highlightcolor=ACCENT).pack(side="left", padx=p(4), ipady=p(3))
            FlatButton(box, "+", lambda: bump(step), width=28, height=28).pack(side="left")

        card = section("PLAYBACK")
        rows = [("Speed (0.1 \u2013 10\u00d7)", speed, 0.1, 10, 0.1),
                ("Repeat count (0 = until stopped)", cycles, 0, 999999, 1),
                ("Delay between repeats (seconds)", interval, 0, 3600, 0.5),
                ("Pause before each click (ms)", pause, 0, 1000, 5)]
        for i, (text, var, lo, hi, step) in enumerate(rows):
            label(card, text, i)
            stepper(card, i, var, lo, hi, step)

        # --- switches
        moves = tk.BooleanVar(value=s["record_moves"])
        minimize = tk.BooleanVar(value=s["minimize"])
        topmost = tk.BooleanVar(value=s["always_on_top"])
        admin = tk.BooleanVar(value=s["run_as_admin"])
        switches = [("Record mouse movement", moves),
                    ("Minimize when started from a button", minimize),
                    ("Always on top", topmost)]
        if sys.platform == "win32":
            switches.append(("Run as administrator (applies next start)", admin))
        card = section("OPTIONS")
        for i, (text, var) in enumerate(switches):
            label(card, text, i)
            Toggle(card, var).grid(row=i, column=1, sticky="e")

        def ok():
            rec, play = hk["hotkey_record"].get(), hk["hotkey_play"].get()
            if rec and rec == play:
                messagebox.showerror(APP, "The Record and Play hotkeys must be different.")
                return
            new = sanitize_settings({
                "speed": speed.get(), "cycles": cycles.get(), "interval": interval.get(),
                "click_pause_ms": pause.get(), "hotkey_record": rec, "hotkey_play": play,
                "record_moves": moves.get(), "minimize": minimize.get(),
                "always_on_top": topmost.get(), "run_as_admin": admin.get()})
            self.e.settings = new
            save_settings(new)
            self.apply_window_prefs()
            self.refresh_hint()
            self._draw_card()
            win.destroy()

        btns = tk.Frame(body, bg=BG)
        btns.pack(anchor="e", pady=(p(12), 0))
        FlatButton(btns, "Cancel", win.destroy, width=90).pack(side="left", padx=(0, p(8)))
        FlatButton(btns, "Save", ok, width=90, color=ACCENT, hover=ACCENT_HI).pack(side="left")
        _dark_titlebar(win)
        try:
            win.grab_set()
        except Exception:
            pass

    def quit(self):
        self.e.stop_play()
        self.e.stop_listeners()
        try:
            self.root.destroy()
        except Exception:
            pass


# --------------------------------------------------------------------------- entry point
def _fatal(message):
    try:
        if tk is not None:
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror(APP, message)
            r.destroy()
            return 1
    except Exception:
        pass
    sys.stderr and sys.stderr.write(message + "\n")
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="MiniTask macro recorder")
    parser.add_argument("file", nargs="?", help="macro file to open (.mtc plays automatically)")
    parser.add_argument("--play", action="store_true", help="start playing immediately")
    parser.add_argument("--speed", type=float)
    parser.add_argument("--cycles", type=int)
    parser.add_argument("--interval", type=float)
    parser.add_argument("--make-icon", metavar="PATH", help="write the app icon (.ico) and exit")
    try:
        args, _ = parser.parse_known_args(argv)
    except (SystemExit, Exception):
        args = parser.parse_args([])

    if args.make_icon:
        write_icon(args.make_icon)
        return 0
    if PYNPUT_ERROR is not None:
        return _fatal(f"The 'pynput' library could not be loaded:\n{PYNPUT_ERROR}\n\n"
                      "Install it with:  pip install pynput")
    if tk is None:
        return _fatal("tkinter is not available in this Python installation.")

    settings = load_settings()
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MiniTask.App")
        except Exception:
            pass
        if settings["run_as_admin"] and not is_admin():
            if relaunch_as_admin(list(sys.argv[1:] if argv is None else argv)):
                return 0  # the elevated copy takes over
    events, playback, player_mode, path = [], None, False, None

    sidecar = Path(sys.executable).with_suffix(".mtc") if FROZEN else None
    if sidecar is not None and sidecar.exists():
        path, player_mode = sidecar, True  # compiled player
    elif args.file:
        path = Path(args.file)
        player_mode = path.suffix.lower() == ".mtc"

    try:
        if path is not None:
            events, playback = load_macro(path)
        elif LAST_PATH.exists():
            events, _ = load_macro(LAST_PATH)
    except Exception as ex:
        if path is not None:
            return _fatal(f"Could not open {path}:\n{ex}")

    if player_mode and playback:
        settings.update({k: playback[k] for k in ("speed", "cycles", "interval") if k in playback})
    for key in ("speed", "cycles", "interval"):
        if getattr(args, key) is not None:
            settings[key] = getattr(args, key)

    engine = Engine(settings)
    engine.events = events
    root = tk.Tk()
    app = App(root, engine, player_mode=player_mode)
    engine.start_listeners()
    if player_mode or args.play:
        root.after(800, app.autoplay)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
