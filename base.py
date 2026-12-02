"""Platform set-up, colours and themes, helpers, textures and the local data stores (chats, library, profile).

Part of S.A.I (main.py was split into 10 files; see README).
"""

import io  # was missing in the original main.py (avatar_texture needs it)

# -*- coding: utf-8 -*-
"""
S.A.I Android Assistant
Kivy + Buildozer compatible. Uses built-in urllib for network tasks.
"""


from datetime import datetime


import copy


import json


import math


import os


import random


import re


import sys


import time


import threading


import traceback


import uuid


import urllib.request


import urllib.error


from kivy.app import App


from kivy.base import ExceptionHandler, ExceptionManager


from kivy.animation import Animation


from kivy.clock import Clock


from kivy.core.window import Window


from kivy.metrics import dp


from kivy.properties import NumericProperty


from kivy.storage.jsonstore import JsonStore


from kivy.utils import get_color_from_hex


from kivy.utils import platform as kv_platform


from kivy.graphics import (Color, Ellipse, Line, Point, Rectangle,
                           RoundedRectangle, Triangle, PushMatrix, PopMatrix, Rotate,
                           RenderContext, Mesh)


from kivy.graphics.texture import Texture


from kivy.graphics.fbo import Fbo


from kivy.graphics import ClearColor, ClearBuffers, Scale, Translate


from kivy.core.text import LabelBase


from kivy.uix.boxlayout import BoxLayout


from kivy.uix.anchorlayout import AnchorLayout


from kivy.uix.floatlayout import FloatLayout


from kivy.uix.gridlayout import GridLayout


from kivy.uix.label import Label


from kivy.uix.button import Button


from kivy.uix.textinput import TextInput


from kivy.uix.popup import Popup


from kivy.uix.scrollview import ScrollView


from kivy.uix.widget import Widget


from kivy.uix.behaviors import ButtonBehavior


def microphone_permission_state():
    try:
        from android.permissions import check_permission, Permission
    except ImportError:
        return "not_android"
    try:
        return "granted" if check_permission(Permission.RECORD_AUDIO) else "denied"
    except Exception:
        return "unknown"


def request_microphone(callback):
    try:
        from android.permissions import request_permissions, Permission
    except ImportError:
        callback(True)
        return

    def done(permissions, grants):
        callback(bool(grants) and all(grants))

    try:
        request_permissions([Permission.RECORD_AUDIO], done)
    except Exception:
        callback(False)


LANG_TAGS = {"tg": "tg-TJ", "ru": "ru-RU", "en": "en-US"}


def android_available():
    try:
        import jnius  # noqa: F401
        import android  # noqa: F401
    except Exception:
        return False
    return True


class LocalAccountService(object):
    def is_configured(self):
        return False
    def current_user(self):
        return None


def get_service(private_dir=None):
    return LocalAccountService()


CRASH_FILE = "jarvis_crash_log.txt"


APP_VERSION = "2026.11.17"


def crash_dirs():
    priv = os.environ.get("ANDROID_PRIVATE")
    return [priv if priv else os.getcwd()]


def save_crash(text):
    for d in crash_dirs():
        try:
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, CRASH_FILE)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return path
        except Exception:
            pass
    return None


def read_last_crash():
    path = os.path.join(crash_dirs()[0], CRASH_FILE)
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()
            os.replace(path, path + ".old")
            return text
    except Exception:
        pass
    return None


class JarvisExceptionHandler(ExceptionHandler):
    def handle_exception(self, inst):
        try:
            text = "".join(traceback.format_exception(type(inst), inst, inst.__traceback__))
            save_crash(text)
            app = App.get_running_app()
            if app is not None:
                app.report_error(text)
        except Exception:
            pass
        return ExceptionManager.PASS


THEMES = [
    {"name": "AURA ORB", "accent": "#93C5FD", "accent2": "#3B82F6",
     "background": "#030A1C", "panel": "#0A1A3C", "text": "#E0F2FF"},
    {"name": "PARTICLE CORE", "accent": "#6DE7C1", "accent2": "#14A085",
     "background": "#020B09", "panel": "#07302A", "text": "#E8FFF5"},
    {"name": "GLASS ORB", "accent": "#C9AEFF", "accent2": "#8F6CF0",
     "background": "#0A0614", "panel": "#1A1033", "text": "#F2ECFF"},
]


_ACTIVE_THEME = [0]      # index of the theme that is on screen (muted() reads it)


BASE_THEMES = copy.deepcopy(THEMES)


LIGHT_THEMES = [
    {"accent": "#1857D6", "accent2": "#78C6FF", "background": "#D6F0FF", "panel": "#EAF7FF", "text": "#0A1A3C"},
    {"accent": "#0D6E5D", "accent2": "#2EC7A4", "background": "#B5F5DB", "panel": "#E8FFF5", "text": "#06302A"},
    {"accent": "#5B35C9", "accent2": "#B79AFF", "background": "#E6D9FF", "panel": "#F2ECFF", "text": "#2A1A5E"},
]


UI_LIGHT = False


def apply_mode(light):
    """Light/dark mode: the theme dictionaries are updated in place, every screen reads them when it is built."""
    global UI_LIGHT
    UI_LIGHT = bool(light)
    for i, base in enumerate(BASE_THEMES):
        THEMES[i].update(base)
        if UI_LIGHT:
            THEMES[i].update(LIGHT_THEMES[i])


def muted():
    # secondary text: the theme's own text colour, softened towards its background
    try:
        theme = THEMES[_ACTIVE_THEME[0]]
        t = theme["text"].lstrip("#")
        b = theme["background"].lstrip("#")
        k = 0.34 if UI_LIGHT else 0.40
        mixed = [int(int(t[i:i + 2], 16) * (1 - k) + int(b[i:i + 2], 16) * k) for i in (0, 2, 4)]
        return "#%02X%02X%02X" % tuple(mixed)
    except Exception:
        return "#4A5B79" if UI_LIGHT else "#9BB0CF"


def accent_rgb():
    # accent colour of the current theme as (r, g, b) in 0..1, the default tint of glass widgets
    try:
        h = THEMES[_ACTIVE_THEME[0]]["accent"].lstrip("#")
        return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except Exception:
        return (0.55, 0.78, 1.0)


def ok_color():
    return "#1E8E4E" if UI_LIGHT else "#7CE3A1"


def warn_color():
    return "#B26A00" if UI_LIGHT else "#FFC66B"


def danger_color():
    return "#C62828" if UI_LIGHT else "#FF9AA0"


_LAST_BUZZ = [0.0]


def buzz():
    """A very light tick on a button press (the system's own haptic feedback: no permission needed)."""
    try:
        if kv_platform != "android" or time.time() - _LAST_BUZZ[0] < 0.06:
            return
        _LAST_BUZZ[0] = time.time()
        from jnius import autoclass
        from android.runnable import run_on_ui_thread

        @run_on_ui_thread
        def tick():
            autoclass("org.kivy.android.PythonActivity").mActivity.getWindow().getDecorView().performHapticFeedback(1)
        tick()
    except Exception:
        pass


def visible_chars(words, position_ms):
    """How many characters of the spoken text should be visible at this playback position.
    `words` is [[start_ms, end_char], ...] from the server, in order."""
    shown = 0
    for start_ms, end_char in words:
        if start_ms > position_ms:
            break
        shown = end_char
    return shown


def hex_color(value):
    return get_color_from_hex(value)


_TEX = {}


def _lerp_stops(stops, t):
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t <= t1:
            k = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return [int(c0[j] + (c1[j] - c0[j]) * k) for j in range(4)]
    return list(stops[-1][1])


def _make_texture(size, data):
    tex = Texture.create(size=size, colorfmt="rgba")
    tex.blit_buffer(bytes(data), colorfmt="rgba", bufferfmt="ubyte")
    tex.mag_filter = "linear"
    tex.min_filter = "linear"
    return tex


def radial_texture(name, stops, size=96):
    if name not in _TEX:
        data = bytearray()
        half = (size - 1) / 2.0
        last = stops[-1][1]
        for yy in range(size):
            for xx in range(size):
                d = math.hypot(xx - half, yy - half) / half
                if d > 1.0:
                    data.extend((last[0], last[1], last[2], 0))
                else:
                    data.extend(_lerp_stops(stops, d))
        _TEX[name] = _make_texture((size, size), data)
    return _TEX[name]


def linear_texture(name, stops, rows=64):
    if name not in _TEX:
        data = bytearray()
        for i in range(rows):
            data.extend(_lerp_stops(stops, i / (rows - 1.0)))
        _TEX[name] = _make_texture((1, rows), data)
    return _TEX[name]


GLASS_ERRORS = []


def markup_escape(s):
    return s.replace("&", "&amp;").replace("[", "&bl;").replace("]", "&br;")


_TLDS = "com|org|net|io|ru|tj|uz|kz|kg|info|me|app|dev|ai|edu|gov|co|ly|tv|xyz|site|online|store|shop|by|ua|de|uk|fr|eu|us|cc|pro|biz"


LINK_RE = re.compile(
    r"\[([^\]\n]{1,120})\]\((https?://[^)\s]+)\)"                                   # [text](https://…)
    r"|((?:https?://|www\.)[^\s<>\"'«»]+)"                                              # https://… , www.…
    r"|([\w.+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})"                       # e-mail
    r"|(\b[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:" + _TLDS + r")\b(?:/[^\s<>\"'«»]*)?)")   # site.com/path


def open_url(url):
    """Open a link in the phone's browser / mail app."""
    url = url.strip()
    if "@" in url and not url.lower().startswith(("http", "mailto:")) and "/" not in url:
        url = "mailto:" + url
    elif not re.match(r"^[a-z]+:", url, re.I):
        url = "https://" + url
    try:
        from jnius import autoclass
        Intent = autoclass("android.content.Intent")
        Uri = autoclass("android.net.Uri")
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
        activity.startActivity(intent)
    except Exception:
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:
            save_crash("Open link failed:\n" + traceback.format_exc())


def link_markup(text, links):
    """Escape text for markup and turn links into coloured, underlined, tappable [ref] pieces."""
    try:
        acc = THEMES[App.get_running_app().theme_index]["accent"].lstrip("#")
    except Exception:
        acc = "5CB8FF"
    out, last = [], 0
    for m in LINK_RE.finditer(text):
        shown, url = m.group(0), None
        if m.group(1):
            shown, url = m.group(1), m.group(2)
        else:
            shown = m.group(0)
            trail = ""
            while shown and shown[-1] in ".,;:!?)]}»\"'":
                trail = shown[-1] + trail
                shown = shown[:-1]
            url = shown
            if not shown:
                continue
        prefix = text[last:m.start()]
        end = m.start() + len(m.group(0)) - (len(trail) if not m.group(1) else 0)
        if not m.group(1):
            if re.match(r"^(?:https?://|www\.)", shown):  # суроғаи хом: танҳо номи сайтро нишон медиҳем
                shown = re.sub(r"^(?:https?://)?(?:www\.)?", "", shown).split("/")[0]
            if prefix.endswith("(") and trail.startswith(")"):  # қавсҳои гирду атрофро мебарем
                prefix = prefix[:-1]
                end += 1
        out.append(markup_escape(prefix))
        out.append("[color=%s][u][ref=l%d]%s[/ref][/u][/color]" % (acc, len(links), markup_escape(shown)))
        links.append(url)
        last = end
    out.append(markup_escape(text[last:]))
    return "".join(out)


ORB_FILES = {0: "orb_aura.png", 1: "orb_particle.png", 2: "orb_glass.png"}


_ORB_TEXTURES = {}


_ORB_PROBLEM = {}


def orb_texture(index):
    """Realistic orb image for a theme, or None (then the drawn orb is used)."""
    if index in _ORB_TEXTURES:
        return _ORB_TEXTURES[index]
    tex = None
    name = ORB_FILES[index]
    folders = [os.path.dirname(os.path.abspath(__file__)), os.getcwd()]
    try:
        app = App.get_running_app()
        if app is not None and getattr(app, "directory", None):
            folders.append(app.directory)
    except Exception:
        pass
    # Folders the user can reach with a file manager (Pydroid keeps main.py in a private folder).
    for shared in ("/storage/emulated/0/Download", "/storage/emulated/0/SAI", "/storage/emulated/0/JARVIS", "/storage/emulated/0",
                   "/storage/emulated/0/Documents", "/storage/emulated/0/Pydroid3", "/sdcard/Download"):
        folders.append(shared)
    tried = []
    candidates = []
    for folder in folders:
        candidates.append(os.path.join(folder, "assets", name))
        candidates.append(os.path.join(folder, name))
    for path in candidates:
        if path in tried:
            continue
        tried.append(path)
        try:
            if os.path.exists(path):
                from kivy.core.image import Image as CoreImage
                tex = CoreImage(path).texture
                if tex is not None:
                    break
                _ORB_PROBLEM[index] = "файл хонда нашуд: " + path
        except Exception as exc:
            _ORB_PROBLEM[index] = "хатои хондан (%s): %s" % (type(exc).__name__, path)
    # PNG orb artwork is optional: AnimatedCore draws a procedural orb when
    # no image is found. Missing files are therefore not an application error.
    # Keep genuine image-read errors in _ORB_PROBLEM for diagnostics.
    _ORB_TEXTURES[index] = tex
    return tex


AURA_LAYER_NAMES = ("aura_body", "aura_ribbon1", "aura_ribbon2", "aura_ribbon3", "aura_glare")


_LAYER_TEXTURES = {}


def aura_layers():
    """Separate Aura layers (body, 3 ribbons, glare) for the multi-layer animation, or None.

    Looks in the same folders as orb_texture(); if any layer is missing the single
    orb_aura.png (or the drawn orb) is used instead, so nothing breaks.
    """
    if "aura" in _LAYER_TEXTURES:
        return _LAYER_TEXTURES["aura"]
    folders = [os.path.dirname(os.path.abspath(__file__)), os.getcwd()]
    try:
        app = App.get_running_app()
        if app is not None and getattr(app, "directory", None):
            folders.append(app.directory)
    except Exception:
        pass
    folders += ["/storage/emulated/0/Download", "/storage/emulated/0/SAI", "/storage/emulated/0/JARVIS", "/sdcard/Download"]
    layers = {}
    for name in AURA_LAYER_NAMES:
        for folder in folders:
            for path in (os.path.join(folder, "assets", name + ".png"), os.path.join(folder, name + ".png")):
                try:
                    if os.path.exists(path):
                        from kivy.core.image import Image as CoreImage
                        tex = CoreImage(path).texture
                        if tex is not None:
                            layers[name] = tex
                            break
                except Exception:
                    pass
            if name in layers:
                break
    result = layers if len(layers) == len(AURA_LAYER_NAMES) else None
    _LAYER_TEXTURES["aura"] = result
    return result


LANG_NAMES = {"tg": "Тоҷикӣ", "ru": "Русский", "en": "English"}


def format_time(iso):
    try:
        return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%S").strftime("%d.%m.%Y %H:%M")
    except Exception:
        return ""


FACT_PATTERNS = [re.compile(x, re.IGNORECASE) for x in (
    # Tajik
    r"номи ман\b", r"^\s*ман\s+.{2,}\s(ҳастам|будам|зиндагӣ мекунам|кор мекунам|мехонам|мехонам|дорам|дӯст медорам|таваллуд шудам)\b",
    r"\b(ёд гир|дар ёд дор|фаромӯш накун|дар хотир дор)\b",
    # Russian
    r"меня зовут", r"^\s*я\s+.{2,}\s(живу|работаю|учусь|люблю|занимаюсь|родил(ся|ась)|студент|врач|программист)\b",
    r"\b(запомни|не забудь)\b", r"\bмо(й|я|и)\s+\w+\s+(—|-|это)\s",
    # English
    r"\bmy name is\b", r"^\s*i\s+(am|live|work|study|like|love|have|was born)\b", r"\bremember (that|this)\b",
)]


def extract_facts(text):
    """Sentences in which the user tells something lasting about himself (no questions)."""
    facts = []
    for sentence in re.split(r"(?<=[.!\n])\s+", str(text)):
        sentence = " ".join(sentence.split())
        if not (4 <= len(sentence) <= 220) or sentence.endswith("?"):
            continue
        if any(rx.search(sentence) for rx in FACT_PATTERNS):
            facts.append(sentence)
    return facts


GREETINGS = {
    "tg": {
        "morning": ["Субҳатон бахайр{n}! Хуш омадед. Чӣ хизмате аз дастам меояд?",
                    "Субҳатон бахайр{n}! Аз дидани шумо шодам. Бигӯед, чӣ тавр ёрӣ расонам?"],
        "day": ["Рӯзатон бахайр{n}! Хуш омадед. Бигӯед, ба шумо чӣ тавр ёрӣ расонам?",
                "Ассалому алайкум{n}! Хуш омадед. Чӣ хизмате аз дастам меояд?"],
        "evening": ["Шоматон бахайр{n}! Хуш омадед. Чӣ хизмате барои шумо анҷом диҳам?",
                    "Шоматон бахайр{n}! Аз дидани шумо шодам. Бигӯед, чӣ лозим аст?"],
        "night": ["Шабатон бахайр{n}! Хуш омадед. Чӣ хизмате аз дастам меояд?",
                  "Шабатон бахайр{n}! Бигӯед, ба шумо чӣ тавр ёрӣ расонам?"],
    },
    "ru": {
        "morning": ["Доброе утро{n}! Рад вас видеть. Чем могу быть вам полезен?",
                    "Доброе утро{n}! Добро пожаловать. Чем я могу вам помочь?"],
        "day": ["Добрый день{n}! Рад вас видеть. Чем могу быть вам полезен?",
                "Здравствуйте{n}! Добро пожаловать. Чем я могу вам помочь?"],
        "evening": ["Добрый вечер{n}! Рад вас видеть. Чем могу быть вам полезен?",
                    "Добрый вечер{n}! Добро пожаловать. Что я могу для вас сделать?"],
        "night": ["Доброй ночи{n}! Рад вас видеть. Чем могу быть вам полезен?",
                  "Доброй ночи{n}! Чем я могу вам помочь?"],
    },
    "en": {
        "morning": ["Good morning{n}! Welcome back. How may I assist you today?",
                    "Good morning{n}! It is a pleasure to see you. What can I do for you?"],
        "day": ["Good afternoon{n}! Welcome back. How may I assist you today?",
                "Hello{n}, and welcome. How may I be of help?"],
        "evening": ["Good evening{n}! Welcome back. How may I assist you?",
                    "Good evening{n}! It is a pleasure to see you. What can I do for you?"],
        "night": ["Good evening{n}! Welcome back. How may I assist you?",
                  "Hello{n}, and welcome. How may I be of help tonight?"],
    },
}


NAME_PATTERNS = [re.compile(x, re.IGNORECASE) for x in (
    r"номи ман\s+([A-Za-zА-Яа-яЁёҒғӢӣҚқӮӯҲҳҶҷ\-]{2,20})", r"меня зовут\s+([A-Za-zА-Яа-яЁё\-]{2,20})",
    r"my name is\s+([A-Za-z\-]{2,20})")]


def profile_person(facts):
    """(first name, last name) from the profile facts the user gave himself (never the account login)."""
    first = last = ""
    for fact in reversed(facts):
        if not first:
            for rx in NAME_PATTERNS:
                m = rx.search(fact)
                if m:
                    first = m.group(1).strip().capitalize()
                    break
        if not last:
            m = re.search(r"(?:насаби ман|моя фамилия|my surname is|my last name is)\s+([A-Za-zА-Яа-яЁёҒғӢӣҚқӮӯҲҳҶҷ\-]{2,30})", fact, re.IGNORECASE)
            if m:
                last = m.group(1).strip().capitalize()
        if first and last:
            break
    return first, last


def greeting_for(language, facts, hour):
    """A respectful greeting for the time of day, with the user's first name when he has told it."""
    name = ""
    for fact in reversed(facts):
        for rx in NAME_PATTERNS:
            m = rx.search(fact)
            if m:
                name = m.group(1).strip().capitalize()
                break
        if name:
            break
    period = "morning" if 5 <= hour < 11 else "day" if 11 <= hour < 17 else "evening" if 17 <= hour < 22 else "night"
    options = GREETINGS.get(language, GREETINGS["tg"])[period]
    return random.choice(options).replace("{n}", (", " + name) if name else "")


class ProfileStore(object):
    """The "about the user" folder: facts the user told the assistant. Stored only on this phone."""

    def __init__(self, path):
        self.path = path
        self.facts = []
        self.note = ""            # short biography / collaboration note written by the AI
        self.note_time = ""
        self.note_count = 0       # how many facts the note was written from
        self.on_save = None       # the app pushes the profile to the account when it changes
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            self.facts = [f for f in data.get("facts", []) if isinstance(f, dict) and f.get("text")]
            self.note = str(data.get("note", ""))
            self.note_time = str(data.get("note_time", ""))
            self.note_count = int(data.get("note_count", 0) or 0)
        except Exception:
            self.facts = []

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as handle:
                json.dump({"facts": self.facts, "note": self.note, "note_time": self.note_time, "note_count": self.note_count}, handle, ensure_ascii=False)
            os.replace(tmp, self.path)
        except Exception:
            pass
        if self.on_save is not None:
            try:
                self.on_save()
            except Exception:
                pass

    def add(self, text):
        text = " ".join(str(text).split())[:220]
        if not text or any(f["text"].lower() == text.lower() for f in self.facts):
            return False
        self.facts.append({"text": text, "time": datetime.now().strftime("%Y-%m-%d")})
        self.facts = self.facts[-80:]
        self.save()
        return True

    def remove(self, index):
        if 0 <= index < len(self.facts):
            del self.facts[index]
            self.save()

    def set_note(self, note):
        self.note = str(note).strip()
        self.note_time = datetime.now().strftime("%Y-%m-%d")
        self.note_count = len(self.facts)
        self.save()

    def clear_note(self):
        self.note, self.note_time, self.note_count = "", "", 0
        self.save()


MSG_READ_RE = re.compile(r"(паём|паем|сообщени|письм|message|\bsms\b|смс|whatsapp|ватсап|телеграм|telegram)", re.I)


MSG_ASK_RE = re.compile(r"(\bнав|\bнов[ыиоае]|\bnew\b|unread|воридот|входящ|омад|пришл|came in|incoming|"
                        r"(хон|прочита|прочти|read).{0,25}(ман|мои|моих|my|ҳама|все|all)|"
                        r"(паём|сообщени)\S*\s*(?:ро)?\s*(хон|прочита|прочти))", re.I)


MSG_APPS = {"com.whatsapp": "WhatsApp", "com.whatsapp.w4b": "WhatsApp Business", "org.telegram.messenger": "Telegram",
            "org.telegram.messenger.web": "Telegram", "com.viber.voip": "Viber", "com.google.android.apps.messaging": "SMS",
            "com.android.mms": "SMS", "com.samsung.android.messaging": "SMS", "com.instagram.android": "Instagram",
            "com.facebook.orca": "Messenger", "com.google.android.gm": "Gmail"}


NOTE_RE = re.compile(r"^\s*(ёддошт(?:\s+кун)?|ёддоштҳо|заметк[аиу]|заметки|запиши|notes?)\b[\s:,\-\u2014]*(.*)$", re.I | re.S)


class LibraryStore(object):
    """Saved texts, code and tables. Items: {id, kind: text|code|table, title, payload, lang, t, del}. Deleted items stay as small
    tombstones so a deletion also reaches the account and the other phone."""

    def __init__(self, path):
        self.path = path
        self.items = []
        try:
            if path and os.path.exists(path):
                with open(path, "r", encoding="utf-8") as handle:
                    data = json.load(handle)
                if isinstance(data, list):
                    self.items = [i for i in data if isinstance(i, dict) and i.get("id")]
        except Exception:
            self.items = []

    def save(self):
        if not self.path:
            return
        try:
            with open(self.path + ".tmp", "w", encoding="utf-8") as handle:
                json.dump(self.items, handle, ensure_ascii=False)
            os.replace(self.path + ".tmp", self.path)
        except Exception:
            save_crash("Library not saved:\n" + traceback.format_exc())

    def alive(self):
        return sorted([i for i in self.items if not i.get("del")], key=lambda i: i.get("t", 0), reverse=True)

    def add(self, kind, payload, title="", lang="", sig=""):
        import binascii
        text = payload
        if not title:
            if kind == "table":
                title = " | ".join(str(c) for c in (payload[0] if payload else []))[:60]
            elif kind in ("image", "file"):
                title = re.sub(r"^[0-9a-f]{8}__", "", os.path.basename(str(payload)))[:60]
            else:
                title = " ".join(str(text).split())[:60]
        item = {"id": binascii.hexlify(os.urandom(6)).decode(), "kind": kind, "title": title or "-", "payload": payload,
                "lang": lang, "t": time.time(), "del": False, "sig": sig}
        self.items.append(item)
        alive = self.alive()
        for old in alive[200:]:                      # at most 200 items: the oldest ones go
            old["del"], old["payload"] = True, ""
        self.save()
        return item

    def has_sig(self, sig):
        return bool(sig) and any(i.get("sig") == sig and not i.get("del") for i in self.items)

    def remove(self, item_id):
        for i in self.items:
            if i["id"] == item_id:
                i["del"], i["payload"], i["t"] = True, "", time.time()
        self.save()

    def merge(self, remote):
        """The newer version of every id wins (tombstones included). Returns True when this phone changed."""
        mine = {i["id"]: i for i in self.items}
        changed = False
        for r in remote:
            if not isinstance(r, dict) or not r.get("id"):
                continue
            cur = mine.get(r["id"])
            if cur is None or float(r.get("t", 0)) > float(cur.get("t", 0)):
                mine[r["id"]] = r
                changed = True
        self.items = list(mine.values())
        if changed:
            self.save()
        return changed

    def dump(self):
        keep = [i for i in self.items if i.get("kind") not in ("image", "file")          # pictures and files stay on this phone
                and (not i.get("del") or time.time() - float(i.get("t", 0)) < 90 * 86400)]
        return json.dumps(keep[-400:], ensure_ascii=False)


class ChatStore(object):
    def __init__(self, path=None):
        self.path = path
        self.chats = []
        self.current_id = None
        self.deleted = []         # ids removed on this phone, still to be removed from the account
        self.synced = {}          # chat id -> signature last saved to the account
        self.load()

    @staticmethod
    def now():
        return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    def load(self):
        data = None
        if self.path and os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                try:
                    os.replace(self.path, self.path + ".bad")
                except Exception:
                    pass
                data = None
        if isinstance(data, dict) and isinstance(data.get("chats"), list):
            for c in data["chats"]:
                if not (isinstance(c, dict) and c.get("id") and isinstance(c.get("messages", []), list)):
                    continue
                c.setdefault("title", "")
                c.setdefault("created", self.now())
                c.setdefault("updated", c["created"])
                c["messages"] = [m for m in c.get("messages", []) if isinstance(m, dict)
                                 and m.get("role") in ("user", "jarvis") and isinstance(m.get("text"), str)]
                self.chats.append(c)
            self.current_id = data.get("current")
            if isinstance(data.get("deleted"), list):
                self.deleted = [str(x) for x in data["deleted"]][:500]
            if isinstance(data.get("synced"), dict):
                self.synced = {str(k): str(v) for k, v in data["synced"].items()}
        if self.get(self.current_id) is None:
            ordered = self.sorted_chats()
            self.current_id = ordered[0]["id"] if ordered else None
        if self.current_id is None:
            self.new_chat()

    def save(self):
        if not self.path:
            return True
        try:
            folder = os.path.dirname(self.path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"version": 1, "current": self.current_id, "chats": self.chats, "deleted": self.deleted, "synced": self.synced},
                          f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            return True
        except Exception:
            return False

    def get(self, chat_id):
        for c in self.chats:
            if c["id"] == chat_id:
                return c
        return None

    def current(self):
        chat = self.get(self.current_id)
        return chat if chat is not None else self.new_chat()

    def sorted_chats(self):
        return sorted(self.chats, key=lambda c: c.get("updated", ""), reverse=True)

    def new_chat(self):
        cur = self.get(self.current_id)
        if cur is not None and not cur["messages"]:
            return cur
        now = self.now()
        chat = {"id": uuid.uuid4().hex[:12], "title": "", "created": now, "updated": now, "messages": []}
        self.chats.append(chat)
        self.current_id = chat["id"]
        self.save()
        return chat

    def open_chat(self, chat_id):
        if self.get(chat_id) is not None:
            self.current_id = chat_id
            self.save()

    def add_message(self, chat_id, role, text):
        chat = self.get(chat_id) or self.current()
        chat["messages"].append({"role": role, "text": text, "time": self.now()})
        chat["updated"] = self.now()
        if role == "user" and not chat["title"]:
            title = " ".join(text.split())
            chat["title"] = title[:28] + ("..." if len(title) > 28 else "")
        self.save()
        return chat

    @staticmethod
    def signature(chat):
        return "%s|%d|%s" % (chat.get("updated", ""), len(chat.get("messages", [])), chat.get("title", ""))

    def delete_chat(self, chat_id):
        if chat_id not in self.deleted:
            self.deleted.append(chat_id)
        self.synced.pop(chat_id, None)
        self.chats = [c for c in self.chats if c["id"] != chat_id]
        if self.current_id == chat_id:
            ordered = self.sorted_chats()
            self.current_id = ordered[0]["id"] if ordered else None
        if self.get(self.current_id) is None:
            self.current_id = None
            self.new_chat()
        else:
            self.save()


# ---- Local information commands (need internet, no API keys): prayer times, weather, exchange rates.
INFO_COMMANDS = []


def info_command(name, *keywords):
    def register(fn):
        INFO_COMMANDS.append((name, tuple(k.lower() for k in keywords), fn))
        return fn
    return register


SERVER_BASE = "https://jarvis-ai-server-3vuo.onrender.com"


def dotted_name(name):
    """SAI -> S.A.I, Jarvis -> J.A.R.V.I.S (a dot after every letter, words stay apart)."""
    words = []
    for word in str(name).replace(".", "").split():
        words.append(".".join(word.upper()))
    return "  ".join(words) or "S.A.I"


TEXT_FILE_EXTS = (".txt", ".md", ".csv", ".json", ".log", ".py", ".html", ".css", ".js", ".xml", ".yaml", ".yml", ".ini", ".kv")


def is_text_file(name, mime):
    return str(mime).startswith("text/") or str(name).lower().endswith(TEXT_FILE_EXTS)


def clean_md(text):
    """Plain reading text from light Markdown (headings, bold, inline code, bullets); media markers stay untouched."""
    out = []
    for piece in re.split(r"(\[\[(?:img|file):[^\]]+\]\])", str(text)):
        if piece.startswith("[[img:") or piece.startswith("[[file:"):
            out.append(piece)
            continue
        piece = re.sub(r"\*\*(.+?)\*\*", r"\1", piece, flags=re.S)
        piece = re.sub(r"(?<![\w_])__(.+?)__(?![\w_])", r"\1", piece, flags=re.S)
        piece = re.sub(r"`([^`\n]+)`", r"\1", piece)
        piece = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", piece)
        piece = re.sub(r"(?m)^\s*[-*+]\s+", "\u2022 ", piece)
        piece = re.sub(r"(?m)^\s*(?:-{3,}|\*{3,}|_{3,})\s*$", "", piece)
        piece = re.sub(r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)", r"\1: \2", piece)
        out.append(piece)
    return "".join(out)


class LocalizedError(Exception):
    """An error whose text is already written in the app language."""


def http_json(url, timeout=12):
    import ssl
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ctx = None
    req = urllib.request.Request(url, headers={"User-Agent": "SAI-Android"})
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as response:
        return json.loads(response.read().decode("utf-8"))


@info_command("prayer", "намоз", "вақти намоз", "вақти намозҳо", "намозҳо", "намоз кай аст", "намози имрӯз",
              "время намаза", "намаз", "молитва", "prayer times", "prayer time", "namaz")
def info_prayer(app):
    # Hanafi school (the common one in Tajikistan); times come already in Dushanbe local time.
    data = http_json("https://api.aladhan.com/v1/timingsByCity?city=Dushanbe&country=Tajikistan&method=13&school=1")
    timings = data["data"]["timings"]
    lines = [app.t("prayer_title")]
    for key in ("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"):
        lines.append("%s: %s" % (app.t("pr_" + key), str(timings[key]).split()[0]))
    try:
        h = data["data"]["date"]["hijri"]
        lines.append("%s: %s %s %s" % (app.t("hijri"), h["day"], h["month"]["en"], h["year"]))
    except Exception:
        pass
    return "\n".join(lines)


def weather_text(app, code):
    if code == 0:
        return app.t("wc_clear")
    if code in (1, 2):
        return app.t("wc_cloud")
    if code == 3:
        return app.t("wc_overcast")
    if code in (45, 48):
        return app.t("wc_fog")
    if code in (51, 53, 55, 56, 57):
        return app.t("wc_drizzle")
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return app.t("wc_rain")
    if code in (71, 73, 75, 77, 85, 86):
        return app.t("wc_snow")
    if code in (95,):
        return app.t("wc_thunder")
    if code in (96, 99):
        return app.t("wc_showers")
    return app.t("wc_cloud")


@info_command("weather", "ҳаво", "обу ҳаво", "ҳавои имрӯз", "ҳаво чӣ хел аст", "ҳаво чи хел аст",
              "погода", "погода сегодня", "weather")
def info_weather(app):
    data = http_json("https://api.open-meteo.com/v1/forecast?latitude=38.56&longitude=68.77"
                     "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m"
                     "&timezone=auto")
    cur = data["current"]
    return "%s\n%s, %+.0f°C (%s %+.0f°C)\n%s: %.0f%%\n%s: %.0f %s" % (
        app.t("weather_title"), weather_text(app, int(cur["weather_code"])), cur["temperature_2m"],
        app.t("feels"), cur["apparent_temperature"], app.t("humidity"), cur["relative_humidity_2m"],
        app.t("wind"), cur["wind_speed_10m"], app.t("wind_unit"))


@info_command("rates", "қурб", "қурби асъор", "қурби доллар", "курс", "курс валют", "курс доллара",
              "exchange rate", "exchange rates", "currency", "rates")
def info_rates(app):
    data = http_json("https://open.er-api.com/v6/latest/USD")
    rates = data["rates"]
    tjs = float(rates["TJS"])
    lines = [app.t("rates_title"), app.t("rates_note")]
    for code in ("USD", "EUR", "RUB", "CNY", "KZT", "UZS"):
        if code in rates and float(rates[code]) > 0:
            value, unit = tjs / float(rates[code]), 1
            while value < 0.5 and unit < 1000:      # small currencies are shown per 100 / 1000 units
                value, unit = value * 10, unit * 10
            lines.append("%s%s: %.2f" % ("%d " % unit if unit > 1 else "", code, value))
    return "\n".join(lines)


# Pre-rendered icon masks (alpha only, zlib + base64): drawn as plain textures, which is safe
# inside a ScrollView (line-based canvas icons left stray dots outside the chat area).
ICON_SIZE = 96


ICON_DATA = {
    "dots": "eNrtmLENhDAMRRkgA7AAA9CmYAEWoE3BLjTZgwUyAVukYQI2iJQT3HFJfeI1p/8GeALHtmw3jRBCCCEEijGgvPV7zrtvIf145ItjRPR9yh9ST/hD/hIAfZcruuf9U+2fnvfPtX8Gsqf2AxlkUtEnosp88XukALZbv0G9Z33rV6wHDT4EP6jLix+xzlnO7uKZ/tFB+uWu34X5+tJ/kD+IxR+Jp637v0XDgwSI9tPxod8Xz0+6vvD+gPc38eew8xU9H8LzLTyf0/sFvR/R+x29n9L7NX0fwO8b9H0Gvy9dVUbex4QQQgghTl7ixYEk",
    "copy": "eNrt2MEJgzAUgOFMUcFBdIWcPBVcwEuHcA4XUGdwAzfoIDl5KFikhxYq8fESQcL/3wKP75Qc8owhIiJKs+pxXJOr+WGV5AolX66yeqVvhf50ZX8evYX73pEaHz8lv3PLt/h++/f44/oT/rFfZ5/sWf559xMfHx8fHx9f5Ge+wv24/7uk/NtL5rdK39yfy07byM/RdUbr7zZvI1b5ZcHHv7zv3yiF+4Ku6vdCv1T6hRPxg3plmzeClXBliIiIEu0NWAHXCQ==",
    "check": "eNrtmD9EhGEcx78N0ZAaoqHkRENpOG44Go6GuCEaoiGSdBEncUdqaIgikmiIhmiIhmiIhmhoSA2RpIZoSA1xw3HD8Q7Rrz/3e/SHnnjvvrX8Psv7vr/n8fnyeofv8wKGYRiGYRjG/9BcxbQP30uwwNOPyRtzXL3IEFcvz11UvchtI1UvcsDVi6yx9EW9Zjj6q35310fRRzClt4VOih5Y14fzGooeONTHHY4eTXc6WKTogYQbpSh6YMQNuyl6YF6nDy0UPbCt8yOOHtVnurJB0QPteV2boeiBXrc6EFLf4dUDk7ocxML5s349sKobruvL8f+oB/Y1YK+M9+PRo+FGA1ZCBaQCkZOIb0f8SQPSoQLqkr8VhUH3DSRJlWhW/bk2UsCmBpyyeumxBmyR/K2PGsCqpT3CraUYp9bSV5aItfSdXVotLVF7Saqljiinln5AqaWfIdTSr1S8ln7H1dJlkt/V0gvW8TVRicrlo1RLR3nn+4mcFKa5vz/sD5BhGIZhGMZf8AIu1A4D",
    "speaker": "eNrtmE0oRUEUx49IWFAKCUkiFj6Tj8hHWUhYSCyUCLGxkGRFSjYKKykrFmJBkiILJUWxodiIQj42iBRFMpxzDe+963rcN0ep+e/+55z7qzt35tyZAdDS0tLS0tLSMqm5O0MRKba+wBxcFEJUKcHXvpGGXIP5b0HxUqQA34YkEeUSLaToZbLH+B4CiVTX+CqF9yM8xA8LC37oLsU3/DzCjwsrPiReUGLBA7rvvLDmQ94jZRps48PWxHd8qKDMiY9NfMKegT6y4kMD5fvs4XPODXynM7+1N/uzZokq4u3gSx8MfCM48ZFY81GURSWTNhctrtBKcOLnUbT4o2yEfInNRSuusQE48qktiJs0WRdyh37K5qI9JKrT+KwYiQBZ2YH23tsdMGXl1lEGfisaTPzgHUoNyAf9n9FWuuNvC7OWA8HMh7hTSiZJP4tuwg0+/Av8tEy6zP9sys5IW0cf5Pf8UbDgwxDl899dELmy3/L7wZIfdIWBQWkX0I39gP8Q/alAsOZDO00h6ZrQrf+Eb5E08WPpDWWbyERzrJIPG44jGInmSSm/y7HreNHbhKnkV2NkVbozdOkq+bkYOZBuE125Sn4MNR3p5tC1/Cc+9/hwf1/u+cm8vuz2B+b+xt2f//T/ovb/yP1/Z9+fcO+v/nh/yL6/Zd+fs58v2M9H7Oc79vMp+/ma/36A/X6D/X6G/X6J/X6M/X5PS0tLS0tL61/oFd0WXc0=",
}


ICON_EXTRA = {
    "chat": "eNrtWU9onEUUfzPfbJoidfdbjWj1IljEP1U8JDQKsasJvUg9qXg3ZxsoCordBb1VrRQPJSAongqCt9BgWhMUJUoV8U/Bg2DEYtvsJnhQdr+ZeZ0/u+vS9pudGb+esu8Q8mDmN+/95n3vzyzASEYykpHsNCEBEgyesCRkOWVJyBlm8e5KJfWSSlrub/IjBmC6sbzR8pYrqycO71Je+PkK8OJXGCwX3hgDH04T2LuEKDMupL/wjCP+9AQwD/jJi8h5uP0iw2x+qAcUplqY2R0B9pv1XOKwAyi98xIa42UmA4znwuzhOOc+gMKytV6f0dryi56tLW43oJB/pa6PLYEXLLzAS/Wpauop1Qfnf0RpzXrf5QAl540hAk/vDfvexxrKeH1l/94FJN/8aUMkx08AGPVPP5QRWDCWZfhKfpAyeFPTI+XmBEkCk2EJ1tBcwyql+bd7xq6pe3wo1/l+UCjfJV6+NY8gAns29DXJ7NFQ83XSGv8d9QHZZN4NE6huK3yJzQqEZ3QKK9p5gbP5+GnT4LfSKPxzFv+gA79VAH5tR+EnbLC0OrQ4fDLw163F4KtcOP16/TCzldWlReETCqd0VvyyqnWXFodPySnkWZbhNyklTi0KP4HH0VSxNr4KzKXF4TM4JmwxEyuqQ3NosfhvdTHkmkbM12L5edZWyw6+pxnJ1+LwCR3/Gtucd7C1j1CXFhufUF3XNjYnNQUuLfL7orDn6Jmzx/f1GM7XIvMD6be8w7TY/MMSyvoF26Xt0Px/U/CrUfifD8ffsv1JOQr/M4v/VD5+5bLpr/65j9BgfFL6WfdXQszkdtCUfGH7w5fC+0NKHuho23B7Itd5Bidlpl28UGKhBI3BR5ae88zRnz9jmmyODQgayAktwaxub1VOfSffd0J2/yaFmXMWzDDmK2rxoU0z5Qn+kGPMTuA1m9Ulrszd4m8/2/8BmgGJ47Jriid07Fc7qak/G+e85ReBxnrJ+f3OVwIKB6SQ3WE2ROxA3sEjQwbgBOa7w6yi0lusSbKDi0MHeKYOwEyGvw9ojxeBDo06Bof+VCeE8SN1M9E+4gGvKbrj5N9mj+xtFkIMQN1AtPlLD3vB6wPg7qMrV655HnHav71+/BEA36HQTI/lA7WP7Rf/Q21uduZTewIX39eerl0rM7fbbjjgvU4vXtL4Gb6r/n27y1AbX76xSSw049JkQlcDdcRzkH6IvQeYtXE1tFwn4eVCkVmTZiBvp+Vvu68qAuuliNKTE6cNjcpx9Z519WHaK54HUhC8irVuvT77Ry8ltZ6HUlHwqr9sohyITQU/GV7WhtFvnvls6vruMSgV97rdpb8nes6CpDj4Hv1d6eDpYuEH6ddhv+j7uhxMvwn7BtBC4QfpN2GfkELhe91qP+yL/m0Ebmv2XkwLDfs+/U9a+osO+/9eGw09naLDvt/JlS9iOxNFh/3g7wCbyv4TBYf94A3fu1Cf8qzYcR7ATTO+W4NZAiMZyUj+h1wFqmr04g==",
    "plus": "eNrtmEFOhDAUhkspxmvoIdSVkZnxAmaWHgImcTtG91xFVy7UYdQL6E2MG5MJFJ4gDDGZQifVt/L/Fmzafi1taX4qBAAAAH6kUj6nvnsw6ffjywPhsenPP4goYXoD6e19UpZpOhMsa6DEBWVEeXHH5Z+XOZGmZ54J8sWEitqfcvlPGv+Syx/CDz/88MMP/7/11xnTxI4/bvxPfmCssF02HRjbYeN/cGr8I2POT8NRuMEknFFJVRdv4XiztGoRbZFN24zpii2bNhkz14WZRlL2lOb2bNpmTFes2VSJqzpjuqILSzaV1R7Rue5hPT995XpFcTXE4Q6SXywvvex6nm0DTW8W6dLIa70/S3o3l6bpfRzYf54GKhw139ejW+vunPGlkUCuzwepzDV85eF8hh9++OGHH/4/9o+Y/cesfiWiSs7pv6b6/rNg8rfZdEUzS8Z07yDZLmO6dzC9XUQB2wV9K2bTf2dTxagHAADQ8QXnqy83",
    "book": "eNrtmT1v1DAYxx/bOamdekkZeVHZiliQeJsQuRY2BlBHBsQXoJVghJYZ3RdgADEhMcCE4NRe2uuARMvL1KGV4Bs0x0uB3sUv2PG1UtXk7NwlS5X/kMn+2bGf/O08D0CpUqWShR2HFInffxSEPz03fxFQIXCECNz+IYSoA0FmZV131eHUH9HtUnHTpgfJsk+qbfVY9aGIhIhYwx13+6talT2w7TsgDGeffAzDdocLJRqatfHsum0kyLWc74jseunZDUDQU8EjxqV6PblZLKJibdxmmwnMiw4fYP4dsYixRcxPdinvTdp+/qpZV9wBYxQ5UFdRk1VqAMrXzS+AnM+cqR4sDH/rvlHY7h887fCvfs2dk6YtRuC11WT4P991bwg5EhWrrmeIf29iSzVlYsq0QAjcUPK52B4BuKL5TYuga8h2srVvzQ9lsNU0P0AmAyJ4OTPfBfB7fON3gyEo+UXz1VmcIHVC58Hv8w44B746ix9d82v+QdX8WXlCk6H5WJ/FyarDsHyMJuRZHFF2WJE8oWegNRzfgQfSflMUsXfD8x/zVNembBVWhlwfuCRoRJO1K+7D6tD7W08/XFqjsDx8fM68XmoGh9RsNuYqKIfvC/W9E+TgD4TgRBEHlf55NP1/7++sQP/HOfET/F97P8qFn+r/dT14Mf6vvP8W5HD+pvp/xN7mw0/xf8pW4tULCvL/XTEnfxny2N8U/2+NyJ+uXOLzsP/H3q8CFBfo/ygvf0jyfxLnEUr/LPklv+SX/JJvzfey8FGG/69tnR8bw3hK85exg/urAouaf9XM934qPv91HOCy5i9a5N/WdX5v2shHo5uqKRffguBLnEkUYWDUJ50E7ZwxLiWBF3yA/GqcMeVbFWMCmkBN528ZpayXm6VGMZ0fXpB3OfMAr8Qg6Xk5q+9jFjUGhL01oVPcWfLPrCvC81YFAAzee7U+jPG9vmbJZpsXwK4GIydx98NOxsXZWBgD2xKPKkOc8Kf95+qjoeyrP+WbNEkyFeJIvE/n1J1/V9zL0MW+AkZIRd/5W6PJic8DwoMU+eSd/83SbKWgAuH+nb8wfHzndwrElyp1xPUfn/MPEQ==",
    "gear": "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",
    "info": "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",
    "user": "eNrtWF9oHEUY/2Z2L2mUNLmzrSbaB0EtxkQRSdMYKI1tzItUBEEKogjGF18uUH2wyEV8DEUIPhXSGkEhIC2+lOZPQ0pRaKAv1qQqKjTUkrbJJiq1ye3MfH4zs3eXgDZ72TkEue9hb2/Z/X3//w1AlapUpSpVqUr/NTGiioF7vqd/uO9VgocBrWtMNxT/uDUMQOfA2HwQ3J7+5HAtaeEUntCOfItFuvphDXgubQPNZxFVKKRSSoQC8fsu8B3Ct99AIUryyxDDPmcacNgbYGiRSX7zKxS6YsD5QzfRCK9CDS6kuRfY44YBhzErveYRLAt7g1ItpF0kmwevWXiJN3N7M5mWviuoLLtPXSjA2WUjsMTRZvukZoCE16642wQsufidxuACvwLwOWPcZ9BvOIb4fvIg9eFjbR6lFneyyBosBRfQuGGa8+TePWexciVZPTggSSeFt7YnNRCD+nntThU+w7xSMdp2DTWDsD2phxlkVghfYZBeJypn57VSEg8mx08HBn+pYT0+TFj87uT4jbeMff56jJV8yVKz2j5S7k+cAZxdtP59u+Rfzp7Ma564sjNxAvgwpEJtiqspv4BVAyPWPJd9B/n1kkkmgQNgGi/jKTikw5PS4njy/GKs7lclTT3rN8WULr2LpkpL8ZSDNunBB7a+KZzsuZ8M1jaMpsAJHHPRhRmv+clWZLrMT03NSTTSKyH2OOnyHPYpqaKmVegDiHnMOmpgHvRFTYtMLiwrlccTzhqwTwwwVKX+rjU5QWkAzhj0/kYcrH0UTQ+4lnUIr020a+gPg20iX5xtdQqvGcDDRydva/lXLg0+DU7HNxOmGrChvbt7/w4TtO4HaO5HoMyvAHqkBFHlFoz/xfpVoQWM0fYVuZWXbh2HDk83NqbrXAeRp0M/c/DYqfOzAdG1qdO5V3YblVyYSteBR976ehE30J1vjraAgyzWadvz+e9mJ7Lrl6IaHZrxdvyNGkg4gBJ6x7guaEJtlJ+2PLpeOZJMBR+aT+apqRTBtfyqyIK0GO/YeiGlIqbLfrQ3ShHVf20pGT2TGGa3qgJZdqDQtlTUH5eXlwNZWvVMIxvNbIkBh/rh0q6IeP30sRfb00QtL2RPzWKRc4gzj2+BAYf0JZoRonlhbeTw9g1+f35woWC5EJfKXwMYu2/GwpPwaydb7fGMp8sPt+c0D+YW7CBEbIK2chn48FkEj3iuVecw2+h6Gjx3DWFh8PrugfKiyCfX5u2nJkD+IYsYcei9YUfHECfKUsCDnsJOHXT9a44Sh6YZ+15eT9flnDgsKLv0zj17r+98SJ+JTKQOxdfAI+OHZtpZaru3WB7UzaCZ3vFHP64LODy3qlOVCkDnZlpTGP+CVtV34yrAYTpaWbKQ2lzXfXl7GhHsiNc6PXYggp+I4zMdavY0IhfPxSn40pw4yNUn4uwPzEv9oIMhzP9cH0cBD9r+pLyUeRyJZ1Af3kRbUbtifMDh9RW7QtzdE2/KZLx2Tp9ZDnamNhefs0fvUDwonL0+GjcefHhnafjl2pjvvqcLg8Av6nfHnaQYa2zSn3qx8D/S67qQF8udYVjM2O9AaoSr2M9S5VTzMvrKce3cC9sqddDP4dUzk9kUVGzMZ+uuFSHP4351SalSlapUcfobRCe6gQ==",
    "palette": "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",
    "globe": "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",
    "mic": "eNrtWkFoXEUY/mfm7aaL1PSt1kotRQUPanuQECs9aJ9pjQZMQTz0oNgeSg9S2IjetIkYj1XwVCKGXgUb2oNi6u4mEQuSi1SqUhDE1JZY202MFrL75s3vPzNvt9pmk+y+WSjyfgL79u3b75/5Z+b/vv/fAKSW2v/FGFnHwLkn9IvweEeGrsHFpk05fe3eA6FvK5z6oVKZmxzZad46ht86voSxybNPAWdu4fuvIIYyUiqSIV0VnDoQcJgwFTYmoHCMCYfw+1BGBllZJ6qGI+C52pfs/nll4LUTJY2DUO11tcgCTmKoQQl9sULY9vpizs1ZY7D1bxOWCIuDm/O7x60HiS+6mYAHBTP8CN+2NwaqkdJrfNoNvoBTNFj6m6LUwJjIwqh+H+GlHDAXKS13UUdequeZ2TGcb17QEVLLjwF3Ef78nwSncCEfD5fDtJ2Akx3EwL9u8Ct+A79k8fc4wq/cil+2+EGKn+Kn+Cl+ip/i38H4MT/e5N8pp/yYXzT417sb+EWn/L5xTsuRKOyxkpnxuy4ZfRL2OhFYHL60+uokZEnvsC54Tb9XePVuF/qK9OGo1YfRgBZXANuNmpZqhjspwzjsDCMj/avvbQPYeOhyrG+POKoAYr2mbWmm/JuVzyqq3OOoFubQI01xZEsLafR/DV93VkQKUuhVg6pkXCdV8TNwWYCN1Quwevk16zssIKleH6bAyMhGicL0aR5c1vDkoP+CKbuMi9+PAjhuEXiQ3T/xq17gq8XD9zku3+MGBOQeDYLebnDffrANFFHv07gaPLttGYQQbI2HWugnree7DNrrN+lobFjf8YbbJ7V2VQrwwLFfnllrJRnzz3/wOLSxXXd/soQ4s1aK9OB9ShZnnmttQ3HWU6SdHuokllkd/okqPYX4/UArPTkODy7LGpGu/Kt3NQcC/PPEw0qGuL+lM+HBO4azSDWQA9b0KX9Wtw6IHcqtLQDj3T+bb0ZY6W9yXIkdH5m1o5C1nhYXWECfCm3TB4ezdHbZCof5wDXLazUcbjljeDCCtbjjduEF07YVlg8ZE6aRu+ML413Df9VGQtKcUrPdQsRzlDJtTGLN0DV4uoomV1OEZtthYtpvYzHXapz5icLT9+aMY7/30PhP1q+F99siA1JrJ2JKx8i8LM6VyX5csHdiQsZv/Da5hhwcCeMp6D3eIODGtaLdcyLTPpUJ2PUtRaAOrCIpYxKuo18+kIgpBWSOzmtmv9kbbvgi9OpHSZmSxrZlRC9mFP5r4DLU6zH/8Y7kTKk1ederZ67dOv4b597cQuguGpR6iPnB0cm5ZTuB8I/pDw9u19FzpFGYZcCc0ekSv+62N11KFMoJWegzfVYsged14DcewfZY/DLryA9IAoIYH1L8/8gsT2jLinh9p0TG3PA8N+Vpw3ZZ/LMrftg2/MNDx/YFzwbB3uANU2fjd0FfENCdwvCTiQtgDq8sYnM7nnAGnD10A2uU2qzVU6e1sCbxpWQJzoO3YhJe0cLo86T476qwOb6MppMFiNOeoWTfzJZxKGGPgMPxVZYXZzYk7RFweHmiWCqvYKXS5FAmeYeGJfh0nYUSb2LC69w/E9wp9g/oLQdj",
    "lock": "eNrtmU1sVFUUgM/9YZoSsTOPQQnYmBpTwOiChaCSYsdpA2sXLowKLghxYdKFxEYNsnPhXyRxQYkNsDEuTHSBpEUo/kTITKwbiUWjiQaMgJ0fbHXa9+49vnvvK7adaXPfmzuJizmLmXT65jvnnnPuOefeAWhLW9ry/xASSsvglDP1xsybc7qisnS6Uy3DvYaQuHXo48ul0m9jRx4N/3TrJkJhy2gNF2Q8H67HpW8AXqwg+oGQUgS+RDy6DphDvPdRSJe37Q8ETm53poBSr4Dzhi4jJT6WHnakgDByEec13BfRS7gELPW4iQGDY6G5oShutazZ+qV4h4ssYvCUwQdYeTO/wdvx0hWtKfzwfQceonTjdSE07ute81HXcaPQx4HmFTA4oWkBnuDAGSGUA7ygXSTwSgdt0kOUbKkJqVjFtQvGEh5GJNA69zW7AAYnFUqKas9/KMLotyoGQk6lmqunFLZp8wN8BfhirX06SwPc39wCOLylvC/w59QST3P4UH0eyAJtag+Q1JRyRICHl9rJSL9OKlnrbWaTMdipMBKrdy/zM4VLKi4+Hlrst4TuCfD0cis5HDL/ucSasJ+EeRKYPOTLA99bk2pls5uBJM+e7pkQIfGvTXUQQosmMk8mzyAGe3Wa42R9IeNwVDnIxzeSB4DDsGGM1tvIYZ9x3ZnkCcTgPcMfrreRwWNSr624JrH/ObugbBS4p95+AhsqOjaVbNIaFzInNF/2NeJ33dT8ciphACjc9/ItqRHZBjlIyRem8h3bmShDKTxT0U03EDfTjfhwVkRN/+0EIaakZ9Z0dcQ5ryH/YjRKJNoDqgDMq9h+l8v3NXIwge0DuVO6CInTSfiHpS4w46s9FRWhC/EdxGDQ7P8JnuKkobAOvtc8cy4Bnz2+8N1VZNeCDXH9Q9bAQbP2LzNeZgXJZoZNjRhTA3bMgXnwK2nGqFK5tIKUS2ZslL88l4oVYQqbPsNY8v2uGAoo7PgddX815q0i0SM++gesFVCy8bqZAO0lkDhoq4DCmMFLS9HDtfwjazdrMXjCTODC2ngz7b5uV0gZnFI7N6ybYuXUWZxEf6PUC/gpZWU/4ZOm6559aP2Kqb9IvO531PNSzt5rs40JeGVlkPznfuuE+8EYlLeJMIFMSTem6TspJTbCybhpo7lY/JJn2ZcomUjEz9jy4bwzfqMUd8dXs2z93YkzfkjvykCdVld8CvlPb0x/8zzUnQWc8CkcMOVghLIW8Bn0Y+BLGczhq0s5jvjkjDTXEOJGeomHnPAJpP9E004E7l4CcsT3Krf5A+75QHlRBGYgnbkHSAviux/nVB2u4clWxBcoHUHd9QvrKWkBP8yZ164iVkc9IK2pDwTW7c5thvqy4ay+mY3QuvpMWIPrAJf132V/se6PELM/Tpv+nia2/fdzw++343tVxZe3ssCphYQRKRi+1XUlIZ3RndW7Kcvx5+noLusBq2MSg0+i+XDq3MR5CylEVe9ap1XAODwbc76VZr79wG5AJ6Tjx0hBYCemqgZbLU+RFB6RQsQ7X8h5HLI+wDDVyX0hreHSlzgS4wDGYM813WntRF1RDEGcayAGdx25PGNrv//r8Qch3i1TuFbWnbOUbWsh9gVHvJ/oklyyEsoshbbuN8+2tKUtq8i/GxyB3g==",
    "bell": "eNrtWU1oXFUUPvdnRpDWZJI20UqFVAQRF/6RUYOxg4lbtUpRsGAWQxdVyKJduLGTxp1ooSt1UZONYNGCVKSddiaxYkEtVQQLAYmIMLQ1JmlNazPvvnu8P2/MiDNv7pt5gwjvLCYvvHu/83/uPecBJJRQQgnFQURTd6Ap48xCU85pzExIAN3b25th5onRONHVz/bn3jz1zbKii6XDr9zHY+Sg0AfzX13HOvJ+LNyrXpBYXAqDhUsKU3hCSEW+elD/3jx6v3JFHMK/dlmB+7JefsUEcf1ID7CO4e84qcxRA9fy1x4Vh4WRDhlwGKnU0H1P+BbY8y0HD729HTmBQ95DYcCE+bO6vLJieRieymjvQvu5wCCvLG2A1O+vH0w8uTWTyQzvOnxRMwyM9H7bJmLwmPQNvMIq7rmtTq/x2Sp6Rq8qTio12yoIZPCyld7DhRc1P1UgFDGm8bJn0ISUcsJ4exowKAZGwI/6Vfkh9QmtEAv6jfbBpQFC24HfZ00gZAH+bQJVHXYvGQ0EHmtDAUL6l812DwvAG4VIGsZs6ArcGZ0BU/p7ZvPHkG4cgWmYNAYUci5yoSBky5JOVV8uZpqeKBw+MQz86AqozLKy4QvNt1IytKpt6OGHUfEp+1oXGIFzYTu5NaKUf2yDSFlM4M41HX0CXyI8LEV23JBm2bPRFEjx57V5JFY2hZ7nFD7T6zw8wtNRrANwSCvu4Wy4XJxMoDHjWYigAIW7Jxd0aRC4J7y4ULjnT6n1vDaddfYAhZdX7Rniy8fDxSKw+QoGJ87bjkmgou46VrVUQvy+tYVUlM77VZPmAne5mYjDAVV1Ld3MtMKHc7Urhf+5K/4bquiqpPwu99QTqZaB/OBYbtb6+IybgZiqW8a3Rdd4eN3G2rTbQcNgp8WfYykHhektLIjlg674OYtfdtM3KBKmjif4CX6Cn+An+An+f4ZP2sUn3G39qMUvueIftPhTkHJYThj90uJ/4Yo/bS/plSGXDRze0/CqtXrH1V/PmA0+fntr616ewd6gbcRht/sYIZt+M224hzMtJdI9u7Bt4zHqeONm8Kq9ULbu5SkZsD27wB/6nAcXDGaMzupaORbKgDByzrR1Eq8+QNLMkXhq8wXjAukvhfqYKd8aeLH2dLR+cMvPZvAU7uM6354YGc9FoPHRQxiMQmaaRgWFh3zxjzFbG1TFfc0Y0PT5YFhlJkrRaGMsd21H43EKg6zVsTPy8EDjGNJ1U3SOX5VTjfEJ6anguggn32+xwPMx2yREKQwvdS4/5ptmAIGh/SdLpXJjKs2Vj584f+HU8dPzzZaUS6W3wvrsVuV196eLv5T385bDhebvOG1GnA0UrQF+ehTClrX7/YKexqqQ0q/ildtJjF8XatE7geu1FJ3teG7eoHKflaI2RL/aD3F/gIHevwclqnaMxq0Agb6VDXx1jMRtIMK/37DPjbsgbgdzmKpNbTycp7HHD6E9i3bq5En5cOzi67R8pGI/NHj5LsBrBtuOqvq3VszGH/21wtI3mtsOXYIPvhMCodA1Iox1ET2h/x/9Bb+j8r8=",
    "chevron": "eNrtmTFOw0AQRWd3nAJEJFwmx0BJqJEQnCQlEvchl6DKHYCKCyCgiJAi04LjnWGyRuEC+wUR8wu7e28962J2lsjj8Xj+bUKA0pmIIw5PdHicXyD8+OZlfXtKFaj0o2e1dOc0QPCZFvoh0sp6iviCQMOViK0/aYMQBKqbzEcJOCy1VZwg0kQMjRMEumigAqYpVjBACyoXuMAFLnCBC35DwFjBjCJQ0OnbqPwBwQTvmhs7a78W5StkgpOnvnMUWQ3LHw8iHdxL6vlNXZwfqX743oCNLgOXx9/ZzublJ5mU/oEyftPjO52j8ZXjHe94xzve8X8Oz3u9+kBjKH47/+xg+Dz//MThd/NPDP5n/mmt5hwxwN3OP60+qcXgt/PPpMka2WvMfNsqdPmo+npFFegGIFKcnR0R7oqEdw9QAjP0gsfj8Xj2M18JnqXd",
    "key": "eNrtV0toVFcY/s9jRl2ZCTWYal3VIumum7QISuIjCKVF6aYbS8CuRJi0uz60KC7FfcSgghTBx8qNhmgLXZjSbqqVbgottMZHJtgSbec8/v7nnJncm5l7ZwbmBro4H0zyz8nN9z/O/7oAEREREREREREREf8XMMJacXMpuNchJC+eXQj3c2NlYCDoKDguxLd1cubuk1qtdu9adYROivSB2Pdceo4rULcO+8PC6F+dIVattCVorejL7Cjwgq5awsSfaJRN7LekQlULUiDgY4pIg5gQJG1xuhAFjl6bYLX2zMETWycFogD6fc5Wx+s+S0svGiJiHb+i2PVZVHzzgjWB/t+LkyOVyrZDZx+jj5JVdm+/Hgi4EGJv8MqbzcOhU0Tuz34p93cFAnYb7UOPU5RIkjPGBcVkYtF7oPCz/hwQ8LU3X2MVkq7DSvCONqTA2F839NPwGAz/7QzVeBVKaZ4SVP0lG3xXlkUGpEwkknMr67Cjsfbl68BX9yPxkMhR2fO9pUleeC658Ci83BpmCUe8Zvz98/1j42MtGB+bOrHPH5P0xafHRyE7iJx951g0fsRkq0Hb66mG0Q1nMj1gMPDEJaJ9+Ubb31n5gQsQFYE2GVArx0qpusZDWXnGoLJE/BYXN7Y5yOF2o4x7gDI3c/gXA/9ABv9s7/za3M0KEIPBYP9fW9r4mbiHofLaYZpdvCm56szqVEz+4IKs8WDrwGWwdRl7vWCD36zPLEMB152RCs+2qpfsvZCfz+fa8aNPCqw1JIPfl7ITVMKUy39rFwZb+pgI4Vf2Rsa/vR2cvp2SRE7Z7fDDRONpagmrR6bPTo2TvMxXo8T3BNY7fEXK2zY4u2P9XDF70w1IwtAjNxWsfbqpzXMBY4F1DhKJ5zWgD33/tPbZTvrmg8RpjRue9+YrPNfueZp/vAs/LYXfhjTEerXs55lTceCPULumNtyeF2n+XV354a0wz+nz05ERl0XbDt5CT08D+GjGxYnE6tDFO/HT01XiCSMM9c9zc/PLGMYvHV/NqhqRWA0nXXS16cBPj09jaJWm0Q90c32Yr2RNX5lYDaNu6fsHP+mwZ1BqTTcWIAo4VX+oWuvoM82SidUlOOOezaneRMEJ1wLTFW+J4Mpgttc8ZTWHD27MVnOqN6Vg4r7b24xtOoH4+Fju1OMpq1mjW3XbcMtfPvRXQHC/F85t6bB8pq0WgkvWw54C696febDkuJd/uzY51Hn9783q1hcYEK/sopH92gYnsi5vU71Y3aJhxWIh1+YlkjG3MPE1e0ONiIiIiIiIiIiIKBr/AazS7T8=",
    "sparkle": "eNrtmc1rE0EYxmd216bEDzD0IJTmJCnEo6n3bkC82Ra8CTboWYJnITkLkp5Vmhy9GPEPaCreDLWeCg2CEPWkBoptIGV353Vms7tONks+NvMehLyXQCDPs3l+M7Mz7xAyr3nNa6KiJGMSDU9fJ49qxMDTN8iLr5Qi5qMdsmuE4sW//Afu8pTQ4t8AqOABMMgOwIGGl49+AOxsBWuE8vjPmAW3sQCI+G0LSlgARPyWDQ2q4cXvMOikcGaAiB8Yd1jHAeDGD2BBGQeAGz9wi4amocUPPKFfVzAAePFzA+smxgzz4hcAihgAvPgFgLcYA8iLXwD4cVE9gCB+bmAjAAjiRwIQxI8EIIgf+Mf3pGoAUvwcQC+jGoAUvwhoWzUAKX4BuKYagBS/AHC8QPHi5wDOV9UCGIhfOQCqL1IpfgGgShM6VaNtuElI8QsALfGdZszm4Wun8qWGlI7rsF/Kp2bxCLTN8l4HIquzVzZjeQxpO5YdFrctJ+yhxdVm0c/Pwh50jMcU2kMe7yub6VEeMbTDHt1mZcv3iOSRMkvTaksetu+xEiGtpe89//A7nnbY4/Tw5cMbi4P/wMg9+9zz5J2Y+uB4BtaXV3cuD58zL+WKb9r+4Js2H67NvMG0fjUqoD7e5Fqx3ran82D+9PhWf5r3BqoWPYTct0YyW9g96m+lJhmf/adp14tryfGT2fcwhEd3tEegfbRbyLra+kQLBdX6Hnp6s9Lsjl4fuh8rhawxuXbYg6S3Ks2T6Oc/8ecT145zKKaabrg/WzJL+87Q+mwu9VEaMx24fY9WxPuFTrhmjl9TE7SK9H70tz/biO93nhJZPZdGqfL9CaELx/L+qqV4f8U3QDV5f1hVvT8cAGDBY9X72wEAzM4pPyBJAFAOeBIAlPORBADlfCcBwGkQBACQGhwBAKQGTQAAqcEUAMBqkHkA0Bp8HgC0BqUHAK3B6gFw0BrELgAGaA1uF4CN16B3AViwg9XfdgFYsIF2QSIAsNNltAseAQA+6Wj3IwKA+taPDCDTYw8QL/DohRZcR7yA1Mnrnwbi/aBBnrzDi18AuHUfU5//gwT5v4uSec3rX/0F9Mz8Fw==",
    "grid": "eNrtl89Kw0AQh2e3uSdpD4KgL6HorVB9EgXfQ19E8C1EPYi33nr14lHwX0UQwbTZMR5qdrOZZJOb+vuOzTe/nTKQzRABAAD4RSiH/k49A11JilQvR+qLKE6SdEWSFj/q7o4UT3R49Ti3eJkex25xiCN2Pzpnj9sduzjEkdD6krOlccgzflhTupMjjZYO+NPvLeOz4lEHR2xf3ZilX2vM24hUB0ccbvLExq/lPB+vmgtx5Pz0tb6W98r8dqchfy7UTqz8Vgf5yEf+X8wfSu+W/TK/3ZEPiGb1796PzZ/bKcSRiOikuCg8FnytdRdH7F/Hd5xV/r1ZGLNVthbiyBcYbd9/XxU2RW9HdmmI03DA+umz29v7xa47uBCn4QAajic2G1QtDXHkGQz8qfRxmk5w0H0dALB/Yf/C/oX9C9+fyEc+8rF/Yf/C/oX9CwAA/jdfQlSmWQ==",
    "camera": "eNrtWU9oXEUc/s3M22Bq2+zbzUYURME/GLEo2kSrNHRpi6CHooeCoGAuXkpvEbzI9m71IJ48pOClNCjoQbBN3CZSD8lBoVhogxRT6mHT7G6a1uruezPj/Hlvzb6d97Kd97ztB0s28977Zt5vfvP9vpkFGGCAAQawByJGoKzo4y7gTOgxoImyAVO7gWRCX/yJG/HHRAYdYPTEKqcmeLz2RvoOCCzwtnn8Pr81hnFa+hNx9Jx7fA6ctNHZokxQMT8Cqjs4ni5CMjq+efCyV0prqSIko+NJLvZ3tQsXq3+qDvxUEepEx+MnotdebPssbYTC6Ph8AXIEb0cOTqk3kxFC9xshpOGE0aF3n8QEdQE7Q79yGkYoaOxXzMKvj+vo+PwD04377gWxe6vzvg7qIybik8+7rjua/1hFh/JL7qgbRX5092c6eOy8W5QN+eHg8SQ4MHRs9kpDotlsMZ2Kt5vNRhTN5uZGuI6DprVvpsdETiRL8eu/8RSonUyQc/F2qCKG41EWIFxKMeDd16kvsuFcMX6eHZF0euHbgrX5PCKxU3uEtVnSgJOhemjxSswkIzR8TaV0nOLsBC2EtD1uLpwE3gyZ7xkSZgeIfApF+7RZkgicYWrJs5lHC+79o/T2htQ8yq/mkDk8qzI8Pv/QVq9ebcnwstazpgAhKNwW/TO+VSIRsekTOViWAab8iGmGEbh1xV/Pxy+RRBXDaEHzH4rhbyj+RiGGHzsk+BNzHS5q/nIyv2vkV8IynHdHIE7GMFTt+cUT4zPn1xqNW4ufHCBGGUvBL0rUKxe8zkq6/I7pFez5xf+nBLvnS+XzPZHlZ93eHLTmR8g9JxzQNiXw+S8v9HRgze+gr3lQa0JRbvPrxegc2PITqAhZVCZOrE/mMd3BfJTFkh/DS9rryM9mU1XkwBORTPjxotJVxr3Zw6XCZKWmOmC0UUIoPT+Gp1VEGKu/plseWQmcz/vdQmzH78BH0mUx2jogTJxwVjko/M6k0LLvu72t7fgvyKd8Pgs53ZKD92QL4xt7I3da8CPYc0OVDXYQk3A57FWVhHndGzBL/sKmam6WOs0YL2miw1nwB83bygKGeRORJX9+XQfjedSJzwNrMoMonUrPL5T4kp7fSji/BA5RuZBFJU0/vyI/P1X5yTbGQBoD6d+XdI/LTgb5SeBlme3isZWinFrR9KVaX54wGhmsL0BDV4MOVqdFDw8eXQj0wXsKMhi/uPe42iZJ1vpS9UbgHz3+RTb6Jm6e03t46muV1h71+p5IAbDlR6RwOTgkYMHGXfD8tT9awKzrF4Z9q9xj22y+x7fe7SGxr+8Yij/I8q43B3Kbcm2y1ySn8CciEidrKmnkyuL/fD6SqT+RmgAPTX+3Lse/+fPMM8azt1T+TT0yMlEuT42qjWDW/lDcEKoBcjBY+c96In94EBp/XIl+TPTnYSHJY7uTUwKLprLzXyG8qQvhMXCwBRx4uCntHfMnjf6dwLdy6TO2ftBu+/XYMldl4eYuY4AdmA58FFupWmDpjnJ4HvvKvP1AqNSgoQ+022BrZSrHbOA7Z509h5H9IfC9cxB/ANHx4bYQvr0Qm35iHyFljNp2QT1R4/YnHNvLfVBLnQraQA7rbDHxVwEhY8+dvmJ5fsLXzhzd8UcHMTdkvGyFiV0AOy99nOJEnPR1lIswsUNWP/gMMMAAAwzw/+NfTaB41w==",
    "bolt": "eNrtmT2IE0EUx2dmNyqHJ9m7s7a4xkoULSxELh6KgliJjYVge8LZCkoULbQV7K3NaWkhJyI2NnrYWMhZWvhxCZzgx2Z3nvM2u5vZLCG7w3vCQf5Fyv++/N5nskJMNdV/luS2Z32AJy6cMR9s0avgy1lGf188g318hDxxEb432fyVXNzSW3Ns/r5YB8b4fbECf+C1VEx0xKHtqA8vBY+/9BobEEXwisnfF7ehDxG84PH3xLKOwDzhnnkSB53ZTYjRv83i74tHhg363+Hwx8btQ+J/k8Ffyf3fdIz+MZxmGG++6CR00H+J3t8zjZvQQf9T5P5KLG5HOvXXJ8n9Pbme0gENvQXq8eaLdkbH+Hepx6cnjoQZHYw/oPU3jfsBYsj9qcc/Nm5GB0waiMe/GWuWvfGnHf9SzW3q2PanHf++eJKVZupPOv49ccmmQz3+8R6JddGfcvzjPWLTIR7//nCsDf1vyYYsy/ke0UV/HJ+k9wiM+p8P5oOimkFzYY/rPVLSz26vW1TvR/ddUBtReo9U04naTZHdIyXpkkJYrb9ysntksiJYq1+y+T0yUbH+HChZu3Gze2SSdBQdd6HTqUinD9dd6KxUpOME375HGODb9wgP/HZFOk7wlX2P0MOXcmYjDuOSyOCrx9Vmjht884DWUmtUy63LvzUF/LE6NjrsnOAPvkBZu73VkZJygz++ZB8W/V3hj6tZ9abYcbTwpZj9CpoE/piWO1goH1r4OE/P2eVDDB/Te8NOLy38JP6nVnqJ4WN+G++HfKjhY/kEvbx8yOFj+RwONRt8TO/VHD89fPR/kP/9QA4/4fM8jZ8BPuZ318e0fBjgY/gHfmnNBR+7qzUInwU+pvdakl4e+MPlwgJ/uFx44OfLhQl+tly44GfLhQt+uly44KfL5S8X/HS5hFzwB8tFs8Ef/ByADpu9Mb4Cn9jgG395H44yvnFU4m2bj45J7/xdxRe90cxe/lfWO9l+qh2rf1u67hQ=",
    "doc": "eNrtmT9v00AYxt+7c1DLksRhhEqwFbHxZ8Yp8AFQVyTEJ2gkRkS6o/ABGJCYkBjYEFQlSdMBiRbGDq0E36AOLVVp7PuDz2YwUuK8d3Ulgu5Zc/7d67s3z1n3ADg5zaQIXuZw6pk8xJghXo+v1eoo1WrJaGpSDqFw7dnnEK2dl/eSGQwWHtojZabXPn4CRl4oGQuJloi52mpgt5lBW42kYf0jtU5xL0BhMeIaj69fTxCph4DqIg86KjYrXk/A5TbuBYj3VQr9lAiHmOYZhsfpHPJoAbPFBPyhLkj+CuoNVP/7l/dUUpBQS5gFIlAPE75U+3Pohl5TXPMDI37YIBRlPoz2rfh1IMiG6zm+4/+PfOp5rFDJ76fgo/yWWvMJXGk9vRs0g0lqBivtWwnUjn8BHvxAmH8H7PgH5xeOVRRzUaQ44moZBjb8n7CSHHpTFYv3tvwnEnFOcrEJGzb8w3PXFY/5NJ2ox7Bpub/PMYf7YB76tv25/PZjt1egbnetVSHW/y/cBxOz9wfG6BQxjzh/dv7v/N/5v/N/5//On2ff/7Xnl8Nnk0sugz/W/zPPJyXwC/y/k38DWrL/a8+/n0NZ8gv8PxbvyuBP9H8uNnILZMkv8P8T1QKvhP2d6P+Dudxl5yn6c5z/p56fb1B6Bv5PyvGH8f7P/r67d/48m3wfyyeG3z/72f1wlU79ekhVgfWMfxvH9w80Xx5eRN8/b2f323dQfDK/q4dL9a3X76H0JQsBRldRH2QMXknDfCFNC+ReBbVfDJpZfiE4UiLLR1Zznlo8wRtlGk8lFX2vIjM2Qv0tlUU82PxFRCq8gQ7AKPgf9PqglQzevQn4DDIp5NGnI4PF2VmtgknEqU+nSwFai8wkfvyTEZ7l8HSRGFrUImB2cvoH9BvgaQHI",
    "trash": "eNrtmU9P1EAYxudPu2JiQna5Igne9CxqPBC64BcwHD35CYDERDwgcCfxK3D1oCcTEXZBEz2o6MkDJBK/AAUNKux25rUzU9tZaEu7HS9mnmw2b2Y7v51OJ0/nfQchKyur/1mYpgqbwmf9QAzh8ZiXovFLyMQdYDz0BlL1bczEHRD3LQQsRQH4o7jyH1B0G7rp4+/AQ+RU5TtogWfwA75RfYIctKjGzwJNTPKhbZCfMn6DfA577c12rE9hg1F+Fx7prbeAmeYvkRqJ5JLJvvnEcXpM5gJdVvzlMIxUoxF/k7o9F4d9z8OfbZpX/Hm97abivyrrSQRdmV244zUTl5nyVkNQ+FkNw7htTjxfBp+9Sc2Qmt7M4xu5nkTQvUOoppWcOyB49Cd0uqfchquOvKcxrY2xbieAu4hmr5UHoalUUpe9yOMvZXlNUQVsK3uCSLgugm5sMrw4NdYxzOZ4KkErFR8vvB7AOG8BTT/baCmPWT+EgncQbKkerdbarJv/0tR+HDnkgs9zpeZ8ushuIHpfUeUxNfwECjxrLn16OzQG2Ys6RV/52NkGucqZf+Bn6MD/Jf+DH42UNTqMGgdicPy3Vx+qZ6kxuisGwWAS0bL8uh/yOewP5F63JsyJgdc33x/CBGMs17SDpZKYks3K/LpYEcJX/3qjFhPUNsKPfFV6Y29shK98VXmjHpviR74qvVGPzfHlHi6A0Bv12BSfoin1vm0hosfm+BPxfkSPzfE9je9ZvuVbvuVbvuVbvuUX4Dc1fvMf8Mc1/rhxvoNmVI2jLfaHSWyOL2tAAZP8JDa2P1d5/THMIUePDeYXK3Fu3hu3TeVH0883ZtwoKYpjE/yGhGItN0++Ca6Q3+2r/HSQiNSc1ly3FqX2SeyidcWfKM9vfBd8/mM497oPKr+eKs3HF3dEVw5f9brtaX1URYiTa6ULoRStFq1lMb7rlj7JED5ztm5+WkydAyz2cQ5A0VM4KVTSg71BUv4kBpPGe+icV4TjrAP+9b7K3AQ1Xor5yVV4wc5Y2cWTlJLvvzs6Z3K+LA72iReLFKHLXq6u0krHbAXOACseExKaK2LqENLKyqq8/gBsWpRU",
}


ICON_DATA.update(ICON_EXTRA)


_ICON_TEXTURES = {}


def icon_texture(kind):
    if kind in _ICON_TEXTURES:
        return _ICON_TEXTURES[kind]
    import base64
    import zlib
    tex = None
    try:
        alpha = zlib.decompress(base64.b64decode(ICON_DATA[kind]))
        buf = bytearray(b"\xff\xff\xff\xff" * (ICON_SIZE * ICON_SIZE))
        buf[3::4] = alpha
        tex = Texture.create(size=(ICON_SIZE, ICON_SIZE), colorfmt="rgba")
        tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
        if kind in ICON_EXTRA:                       # these masks were drawn top row first: turn them the right way up
            tex.flip_vertical()
        tex.mag_filter = "linear"
        tex.min_filter = "linear"
    except Exception:
        save_crash("Icon texture failed:\n" + traceback.format_exc())
        tex = None
    _ICON_TEXTURES[kind] = tex
    return tex


# ---------------------------------------------------------------------------------------------
# Frosted-glass look: layered translucent fills, a soft top sheen and a light edge (Kivy has no
# real live blur, so the "blur" is made from glow textures behind translucent panels).
# ---------------------------------------------------------------------------------------------
_GLOW = {}


_GRAD = {}


def glow_texture(rgb):
    """Soft round glow (colour fades to transparent at the edge)."""
    key = (round(rgb[0], 2), round(rgb[1], 2), round(rgb[2], 2))
    tex = _GLOW.get(key)
    if tex is None:
        n = 64
        buf = bytearray()
        half = (n - 1) / 2.0
        for y in range(n):
            for x in range(n):
                d = math.hypot(x - half, y - half) / (n / 2.0)
                a = max(0.0, 1.0 - d)
                a = a * a
                buf += bytes((int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), int(a * 255)))
        tex = Texture.create(size=(n, n), colorfmt="rgba")
        tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
        tex.mag_filter = "linear"
        tex.min_filter = "linear"
        _GLOW[key] = tex
    return tex


def vertical_gradient(top, bottom):
    key = (tuple(top), tuple(bottom))
    tex = _GRAD.get(key)
    if tex is None:
        n = 64
        buf = bytearray()
        for i in range(n):                      # row 0 is the bottom
            f = i / float(n - 1)
            buf += bytes((int((bottom[0] + (top[0] - bottom[0]) * f) * 255),
                          int((bottom[1] + (top[1] - bottom[1]) * f) * 255),
                          int((bottom[2] + (top[2] - bottom[2]) * f) * 255), 255))
        tex = Texture.create(size=(1, n), colorfmt="rgba")
        tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
        tex.mag_filter = "linear"
        tex.min_filter = "linear"
        _GRAD[key] = tex
    return tex


BLUR_FS = """$HEADER$
uniform vec2 step_dir;
void main(void) {
    vec2 uv = tex_coord0;
    vec4 c = texture2D(texture0, uv) * 0.2270270270;
    c += texture2D(texture0, uv + step_dir * 1.3846153846) * 0.3162162162;
    c += texture2D(texture0, uv - step_dir * 1.3846153846) * 0.3162162162;
    c += texture2D(texture0, uv + step_dir * 3.2307692308) * 0.0702702703;
    c += texture2D(texture0, uv - step_dir * 3.2307692308) * 0.0702702703;
    gl_FragColor = c * frag_color;
}
"""


_BLUR_KEEP = []          # the frame buffers must stay alive as long as their textures are shown


def _blur_pass(texture, dx, dy):
    width, height = texture.size
    fbo = Fbo(size=(width, height))
    fbo.shader.fs = BLUR_FS
    if not fbo.shader.success:
        raise RuntimeError("blur shader did not compile")
    fbo["step_dir"] = (dx / float(width), dy / float(height))
    with fbo:
        Color(1, 1, 1, 1)
        Rectangle(texture=texture, pos=(0, 0), size=(width, height))
    fbo.draw()
    _BLUR_KEEP.append(fbo)
    out = fbo.texture
    out.mag_filter = "linear"
    out.min_filter = "linear"
    return out


def capture_blur(widget, scale=0.16):
    """A frosted-glass picture of what `widget` shows now: a small snapshot is smoothed with a real gaussian
    blur (shader, several passes) and stretched back, so no blocky pixels are visible.
    Returns a texture or None (then only the dim layer is used)."""
    parent = widget.parent
    index = -1
    try:
        width, height = int(widget.width * scale), int(widget.height * scale)
        if width < 8 or height < 8:
            return None
        del _BLUR_KEEP[:]
        if parent is not None:
            index = parent.canvas.indexof(widget.canvas)
            if index > -1:
                parent.canvas.remove(widget.canvas)
        fbo = Fbo(size=(width, height))
        with fbo:
            ClearColor(0, 0, 0, 1)
            ClearBuffers()
            Scale(scale, scale, 1)
            Translate(-widget.x, -widget.y, 0)
        fbo.add(widget.canvas)
        fbo.draw()
        fbo.remove(widget.canvas)
        _BLUR_KEEP.append(fbo)
        texture = fbo.texture
        texture.mag_filter = "linear"
        texture.min_filter = "linear"
    except Exception:
        save_crash("Blur capture failed:\n" + traceback.format_exc())
        return None
    finally:
        try:
            if parent is not None and index > -1 and widget.canvas not in parent.canvas.children:
                parent.canvas.insert(index, widget.canvas)
        except Exception:
            save_crash("Blur capture could not restore the canvas:\n" + traceback.format_exc())
    try:
        for radius in (1.0, 2.0, 3.0):
            texture = _blur_pass(texture, radius, 0)
            texture = _blur_pass(texture, 0, radius)
    except Exception:
        save_crash("Blur shader failed (the small snapshot is used):\n" + traceback.format_exc())
    return texture


_AVATAR = {"key": None, "tex": None}


def avatar_texture(path):
    """Centre-cropped square texture of the profile photo (None when there is none)."""
    try:
        if not path or not os.path.exists(path):
            return None
        key = (path, os.path.getmtime(path))
        if _AVATAR["key"] == key:
            return _AVATAR["tex"]
        from kivy.core.image import Image as CoreImage
        with open(path, "rb") as handle:
            raw = handle.read()
        ext = "png" if raw[:4] == b"\x89PNG" else "jpg"
        tex = CoreImage(io.BytesIO(raw), ext=ext, nocache=True).texture
        side = min(tex.width, tex.height)
        tex = tex.get_region((tex.width - side) // 2, (tex.height - side) // 2, side, side)
        _AVATAR["key"], _AVATAR["tex"] = key, tex
        return tex
    except Exception:
        return None


_ASSET_TEX = {}


def asset_texture(name):
    """A texture from the assets folder (same search places as the orb pictures), or None."""
    if name in _ASSET_TEX:
        return _ASSET_TEX[name]
    tex = None
    folders = [os.path.dirname(os.path.abspath(__file__)), os.getcwd()]
    try:
        app = App.get_running_app()
        if app is not None and getattr(app, "directory", None):
            folders.append(app.directory)
    except Exception:
        pass
    for folder in folders:
        for path in (os.path.join(folder, "assets", name), os.path.join(folder, name)):
            try:
                if os.path.exists(path):
                    from kivy.core.image import Image as CoreImage
                    tex = CoreImage(path).texture
                    break
            except Exception:
                tex = None
        if tex is not None:
            break
    _ASSET_TEX[name] = tex
    return tex


def is_html_doc(code, lang=""):
    """A single-file web page / app the AI wrote (shown with a 'Run' button)."""
    c = str(code or "")
    if len(c) < 40:
        return False
    if re.match(r"\s*(<!doctype\s+html|<html)", c, re.I):
        return True
    return str(lang or "").strip().lower() in ("html", "htm") and "<" in c


# False: the ordinary Kivy text field (works everywhere). True: the Android EditText over it (experimental, needs testing on the phone).
NATIVE_INPUT = False


def pin_hash(pin, salt_hex, iters=120000):
    import hashlib
    return hashlib.pbkdf2_hmac("sha256", str(pin).encode("utf-8"), bytes.fromhex(salt_hex), int(iters)).hex()
