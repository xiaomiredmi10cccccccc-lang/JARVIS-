"""Buttons, labels, glass widgets, emoji, dialogs, viewers and the text input.

Part of S.A.I (main.py was split into 10 files; see README).
"""

import json
import math
import os
import random
import re
import threading
import time
import traceback
import urllib.error
import urllib.request
from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, PopMatrix, PushMatrix, Rectangle, RoundedRectangle, Scale, Triangle
from kivy.metrics import dp
from kivy.properties import NumericProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
import base
from kivy.graphics.texture import Texture
from base import GLASS_ERRORS, NATIVE_INPUT, SERVER_BASE, THEMES, _ACTIVE_THEME, accent_rgb, asset_texture, avatar_texture, buzz, capture_blur, clean_md, danger_color, dotted_name, glow_texture, hex_color, icon_texture, is_html_doc, is_text_file, linear_texture, link_markup, muted, open_url, save_crash, vertical_gradient
from orb import AnimatedCore


def make_label(text="", size=14, color=None, bold=False, **kwargs):
    if color is None:
        color = THEMES[_ACTIVE_THEME[0]]["text"]
    kwargs.setdefault("halign", "center")
    kwargs.setdefault("valign", "middle")
    label = Label(
        text=text,
        font_size=dp(size),
        color=hex_color(color) if isinstance(color, str) and color.startswith("#") else color,
        bold=bold,
        **kwargs
    )
    label.bind(size=lambda instance, value: setattr(instance, "text_size", value))
    return label


def register_app_fonts():
    """Use JarvisSans (Roboto + monochrome Noto Emoji merged) as the app's default font, so emoji
    and symbols are drawn instead of empty boxes. Falls back silently to the built-in Roboto if the
    font files are not found (put JarvisSans-Regular.ttf / JarvisSans-Bold.ttf in assets/)."""
    folders = [os.path.dirname(os.path.abspath(__file__)), os.getcwd(),
               "/storage/emulated/0/Download", "/storage/emulated/0/SAI", "/storage/emulated/0/JARVIS", "/sdcard/Download"]

    def find(name):
        for folder in folders:
            for path in (os.path.join(folder, "assets", name), os.path.join(folder, name)):
                try:
                    if os.path.isfile(path):
                        return path
                except Exception:
                    pass
        return None

    regular = find("JarvisSans-Regular.ttf")
    bold = find("JarvisSans-Bold.ttf") or regular
    if not regular:
        return False
    try:
        LabelBase.register(name="Roboto", fn_regular=regular, fn_bold=bold,
                           fn_italic=regular, fn_bolditalic=bold)
        return True
    except Exception:
        return False


FONT_OK = register_app_fonts()


# Emoji picker (works without the phone keyboard): (tab label, emoji characters)
EMOJI_GROUPS = (
    ('😀', '😀😃😄😁😆😅😂🤣😊😇🙂😉😌😍🥰😘😋😛😜🤪😎🤩🥳😏😒😞😔😟😕🙁😣😖😫😩🥺😢😭😤😠😡🤬🤯😳🥵🥶😱😨😰😥😓🤗🤔🤭🤫😶😐😑😬🙄😯😴🤤😪😵🤐🤢🤮🤧😷🤒🤕🤠🥸🤓🧐'),
    ('👍', '👍👎👌✌🤞🤟🤘🤙👈👉👆👇☝✋🤚🖐🖖👋🤝👏🙌👐🤲🙏✍💪🦾👀👂👃👄👅🧠'),
    ('❤', '❤🧡💛💚💙💜🖤🤍🤎💔💕💞💓💗💖💘💝💯💢💥💫💦💨🔥✨⭐🌟⚡🎉🎊🎁🏆🥇🎯'),
    ('🎉', '🤖👻💀👽🙈🙉🙊🐶🐱🐭🐹🐰🦊🐻🐼🦁🐯🐸🐵🐔🐧🐦🦋🐝🌸🌹🌻🌳🌍🌙☀🌈☁❄🍎🍌🍉🍕🍔🍟🍩🍰☕🍺⚽🏀🎵🎶🎮📱💻📷💡📚✏📌📎🔑🔒🔔📞✉🚗✈🚀🏠💰💳📈✅❌⚠❓❗➕➖➡⬅⬆⬇▶⏸⭕'),
)


# ---------------------------------------------------------------------------------------------
# Full-colour emoji in chat bubbles. Kivy cannot draw colour emoji fonts, so the emoji are taken as
# small PNG pictures from assets/emoji.dat (built from Noto Color Emoji) and drawn over blank spaces
# that EmojiLabel reserves inside the text. Without the file the monochrome font is used instead.
# ---------------------------------------------------------------------------------------------
_EMOJI = {"index": None, "data": None, "tried": False}


_EMOJI_TEX = {}


NBSP = " "


# Emoji_Presentation=Yes characters below U+1F000 (everything above is treated as an emoji already)
_EMOJI_DEFAULT_RANGES = ((0x231A, 0x231B), (0x23E9, 0x23EC), (0x23F0, 0x23F0), (0x23F3, 0x23F3),
                         (0x25FD, 0x25FE), (0x2614, 0x2615), (0x2648, 0x2653), (0x267F, 0x267F),
                         (0x2693, 0x2693), (0x26A1, 0x26A1), (0x26AA, 0x26AB), (0x26BD, 0x26BE),
                         (0x26C4, 0x26C5), (0x26CE, 0x26CE), (0x26D4, 0x26D4), (0x26EA, 0x26EA),
                         (0x26F2, 0x26F3), (0x26F5, 0x26F5), (0x26FA, 0x26FA), (0x26FD, 0x26FD),
                         (0x2705, 0x2705), (0x270A, 0x270B), (0x2728, 0x2728), (0x274C, 0x274C),
                         (0x274E, 0x274E), (0x2753, 0x2755), (0x2757, 0x2757), (0x2795, 0x2797),
                         (0x27B0, 0x27B0), (0x27BF, 0x27BF), (0x2B1B, 0x2B1C), (0x2B50, 0x2B50),
                         (0x2B55, 0x2B55),
                         # text-style by default in Unicode, but nearly always meant as a coloured emoji
                         (0x2600, 0x2601), (0x263A, 0x263A), (0x2639, 0x2639), (0x26A0, 0x26A0),
                         (0x270C, 0x270C), (0x2714, 0x2714), (0x2744, 0x2744), (0x2763, 0x2764))


def _emoji_default(cp):
    return cp >= 0x1F000 or any(a <= cp <= b for a, b in _EMOJI_DEFAULT_RANGES)


def emoji_pack():
    """Load assets/emoji.dat once: returns (index, bytes) or (None, None) when it is missing."""
    if _EMOJI["tried"]:
        return _EMOJI["index"], _EMOJI["data"]
    _EMOJI["tried"] = True
    try:
        import struct
        folders = [os.path.dirname(os.path.abspath(__file__)), os.getcwd(),
                   "/storage/emulated/0/Download", "/storage/emulated/0/SAI", "/storage/emulated/0/JARVIS", "/sdcard/Download"]
        for folder in folders:
            for path in (os.path.join(folder, "assets", "emoji.dat"), os.path.join(folder, "emoji.dat")):
                if os.path.isfile(path):
                    with open(path, "rb") as fh:
                        raw = fh.read()
                    if raw[:4] != b"JEMO":
                        continue
                    n = struct.unpack("<I", raw[4:8])[0]
                    _EMOJI["index"] = json.loads(raw[8:8 + n].decode("utf-8"))
                    _EMOJI["data"] = raw[8 + n:]
                    return _EMOJI["index"], _EMOJI["data"]
    except Exception:
        save_crash("Emoji pack failed:\n" + traceback.format_exc())
    return None, None


def emoji_texture(key):
    if key in _EMOJI_TEX:
        return _EMOJI_TEX[key]
    tex = None
    try:
        index, data = emoji_pack()
        if index and key in index:
            import io
            from kivy.core.image import Image as CoreImage
            off, length = index[key]
            tex = CoreImage(io.BytesIO(data[off:off + length]), ext="png", nocache=True).texture
    except Exception:
        save_crash("Emoji texture failed:\n" + traceback.format_exc())
        tex = None
    _EMOJI_TEX[key] = tex
    return tex


def split_emoji(text):
    """Split text into [("t", text) | ("e", key)] using the longest emoji sequence at each position
    (skin tones, flags, keycaps and ZWJ families are one picture)."""
    index, _data = emoji_pack()
    if not index:
        return [("t", text)]
    out, buf, i, n = [], [], 0, len(text)
    while i < n:
        c = text[i]
        o = ord(c)
        if o < 0x203C and c not in "#*0123456789":
            buf.append(c)
            i += 1
            continue
        cps, j, best = [], i, None
        while j < n and len(cps) < 12:
            cj = ord(text[j])
            if cj != 0xFE0F:
                cps.append(cj)
            j += 1
            key = "_".join("%x" % x for x in cps)
            if key in index:
                best = (j, key, len(cps))
            if j >= n:
                break
            nx = ord(text[j])
            more = (nx in (0xFE0F, 0x200D, 0x20E3) or 0x1F3FB <= nx <= 0x1F3FF or 0xE0020 <= nx <= 0xE007F
                    or cj == 0x200D or (len(cps) == 1 and 0x1F1E6 <= cps[0] <= 0x1F1FF and 0x1F1E6 <= nx <= 0x1F1FF))
            if not more:
                break
        if best is not None:
            end, key, count = best
            piece = text[i:end]
            if count == 1 and not _emoji_default(int(key, 16)) and "️" not in piece:
                best = None      # a plain symbol such as an arrow: keep it as text
        if best is None:
            buf.append(c)
            i += 1
            continue
        if buf:
            out.append(("t", "".join(buf)))
            buf = []
        out.append(("e", best[1]))
        i = best[0]
    if buf:
        out.append(("t", "".join(buf)))
    return out


class EmojiLabel(Label):
    """A Label whose emoji are shown as full-colour pictures. Set the text with set_plain()."""

    def __init__(self, **kwargs):
        kwargs["markup"] = True
        super().__init__(**kwargs)
        self._emoji = []
        self._plain = ""
        self._nb = None
        self._links = []
        self.bind(texture=self._draw_emoji, texture_size=self._draw_emoji, pos=self._draw_emoji,
                  size=self._draw_emoji)
        self.bind(on_ref_press=self._ref_pressed)

    def _ref_pressed(self, label, ref):
        if ref.startswith("l") and ref[1:].isdigit() and int(ref[1:]) < len(self._links):
            url = self._links[int(ref[1:])]
            try:
                App.get_running_app().confirm_link(url)  # аввал мепурсем: кушодан ё нусха
            except Exception:
                open_url(url)

    def _nbsp_count(self):
        if self._nb is None:
            try:
                from kivy.core.text import Label as CoreLabel
                w = CoreLabel(font_size=int(self.font_size)).get_extents(NBSP * 10)[0] / 10.0
                self._nb = max(2, int(round(1.25 * self.font_size / max(w, 1.0))))
            except Exception:
                self._nb = 5
        return self._nb

    def set_plain(self, text):
        self._plain = str(text)
        self._links = []
        index, _data = emoji_pack()
        if not index:
            self._emoji = []
            self.text = link_markup(self._plain, self._links)
            return
        parts, keys = [], []
        for kind, value in split_emoji(self._plain):
            if kind == "t":
                parts.append(link_markup(value, self._links))
            else:
                parts.append("[ref=e%d]%s[/ref]" % (len(keys), NBSP * self._nbsp_count()))
                keys.append(value)
        self._emoji = keys
        self.text = "".join(parts)

    def _draw_emoji(self, *_):
        self.canvas.after.clear()
        if not self._emoji or self.texture is None:
            return
        tw, th = self.texture_size
        left = int(self.center_x - tw / 2.0)
        top = int(self.center_y + th / 2.0)
        with self.canvas.after:
            Color(1, 1, 1, 1)
            for i, key in enumerate(self._emoji):
                boxes = self.refs.get("e%d" % i)
                tex = emoji_texture(key)
                if not boxes or tex is None:
                    continue
                x1, y1, x2, y2 = boxes[0]
                side = min((x2 - x1) * 0.94, (y2 - y1) * 0.96)
                cx = left + (x1 + x2) / 2.0
                cy = top - (y1 + y2) / 2.0
                Rectangle(texture=tex, pos=(cx - side / 2.0, cy - side / 2.0), size=(side, side))


def set_label_text(label, text):
    """Set the text of a chat label (EmojiLabel shows colour emoji; a plain Label just takes the text)."""
    if isinstance(label, EmojiLabel):
        label.set_plain(text)
    else:
        label.text = text


def _move_glass(w, *_):
    x, y = round(w.x), round(w.y)
    wd, ht = round(w.width), round(w.height)
    inset = max(dp(2), w._g_r * 0.8)
    w._g_fill.pos = (x, y)
    w._g_fill.size = (wd, ht)
    w._g_sheen.pos = (x + inset, y + ht * 0.52)
    w._g_sheen.size = (max(wd - 2 * inset, 1), max(ht * 0.46 - dp(1.5), 1))
    w._g_glow.pos = (x + inset, y + dp(1.5))
    w._g_glow.size = (max(wd - 2 * inset, 1), max(ht * 0.26, 1))
    w._g_line.rounded_rectangle = (x, y, wd, ht, w._g_r)
    halo = getattr(w, "_g_halo", None)
    if halo:
        for rr, grow in halo:
            rr.pos = (x - grow, y - grow - dp(1.5))
            rr.size = (wd + 2 * grow, ht + 2 * grow)
    grain = getattr(w, "_g_grain", None)
    if grain is not None:
        grain.pos = (x, y)
        grain.size = (wd, ht)
        tx, ty = max(1, wd / dp(64)), max(1, ht / dp(64))
        grain.tex_coords = (0, 0, tx, 0, tx, ty, 0, ty)
    rim = getattr(w, "_g_rim", None)
    if rim is not None:
        cx = x + wd / 2.0
        rim.points = [min(x + w._g_r, cx), y + ht - dp(1), max(x + wd - w._g_r, cx), y + ht - dp(1)]


def glass_style(widget, tint, radius, fill=0.18, sheen=0.5, border=0.4):
    # The command bar is real glassmorphism now: more body, a light top, a bright rim, fine grain, a soft glow.
    fill, sheen, border = max(fill, 0.10), max(sheen, 0.40), max(border, 0.26)
    try:
        light = base.UI_LIGHT
        sheen_tex = linear_texture("glass_sheen", ((0, (255, 255, 255, 0)), (1, (255, 255, 255, 120))))
        glow_tex = linear_texture("glass_glow", ((0, (255, 255, 255, 80)), (1, (255, 255, 255, 0))))
        with widget.canvas.before:
            widget._g_halo = []
            for grow, a in zip((dp(8), dp(4)), ((0.0, 0.0, 0.0, 0.07) if light else (tint[0], tint[1], tint[2], 0.07),
                                                 (0.0, 0.0, 0.0, 0.05) if light else (tint[0], tint[1], tint[2], 0.045))):
                Color(*a)
                rr = RoundedRectangle(pos=(widget.x - grow, widget.y - grow), size=(widget.width + 2 * grow, widget.height + 2 * grow),
                                      radius=[radius + grow])
                widget._g_halo.append((rr, grow))
            widget._g_fillc = Color(tint[0], tint[1], tint[2], fill)
            widget._g_fill = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
            Color(1, 1, 1, sheen)
            widget._g_sheen = RoundedRectangle(texture=sheen_tex, pos=widget.pos, size=(1, 1), radius=[radius * 0.85])
            Color(tint[0] * 0.5 + 0.5, tint[1] * 0.5 + 0.5, tint[2] * 0.5 + 0.5, 0.9)
            widget._g_glow = RoundedRectangle(texture=glow_tex, pos=widget.pos, size=(1, 1), radius=[radius * 0.85])
            Color(1, 1, 1, 0.04 if light else 0.035)
            widget._g_grain = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius], texture=_grain_texture())
            Color(1, 1, 1, border)
            widget._g_line = Line(rounded_rectangle=(widget.x, widget.y, widget.width,
                                                     widget.height, radius), width=dp(1))
        widget._g_r = radius
        widget.bind(pos=_move_glass, size=_move_glass)
        _move_glass(widget)
    except Exception:
        if not GLASS_ERRORS:
            GLASS_ERRORS.append(traceback.format_exc())
        try:
            with widget.canvas.before:
                Color(tint[0], tint[1], tint[2], fill + 0.1)
                widget._g_plain = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
            widget.bind(pos=lambda w, v: setattr(w._g_plain, "pos", w.pos),
                        size=lambda w, v: setattr(w._g_plain, "size", w.size))
        except Exception:
            pass


# Switch for the glass effects. If an old phone gets slow with very long chats, set this to False:
# panels, bubbles and buttons are then drawn the old, flat way (cheaper). Nothing else changes.
GLASS_FX = True


def _flat_style_plain(widget, rgba, radius):
    """Plain rounded fill (no glass): used everywhere except the command input."""
    with widget.canvas.before:
        widget._flat_c = Color(*rgba)
        widget._flat = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius])
    widget.bind(pos=lambda w, v: setattr(w._flat, "pos", w.pos),
                size=lambda w, v: setattr(w._flat, "size", w.size))


def flat_style(widget, rgba, radius, sheen_rgb=None):
    if not GLASS_FX:
        return _flat_style_plain(widget, rgba, radius)
    """Rounded translucent fill with a soft vertical depth (lighter top, deeper bottom) and a hairline border
    (glassmorphism-lite). One textured fill plus one border line, so it stays cheap even with many bubbles.
    The fill keeps the names _flat_c and _flat (other code changes its alpha)."""
    light = base.UI_LIGHT
    mix = [min(1.0, rgba[k] * 0.45 + 0.55) for k in range(3)]
    if light:
        edge = (rgba[0] * 0.5, rgba[1] * 0.5, rgba[2] * 0.55, 0.20)
        tex = _glass_gradient((1.0, 1.0, 1.0, 1.0), (0.90, 0.92, 0.96, 0.82))
    else:
        edge = (mix[0], mix[1], mix[2], 0.16)
        tex = _glass_gradient((1.0, 1.0, 1.0, 1.0), (0.74, 0.76, 0.82, 0.72))
    with widget.canvas.before:
        widget._flat_c = Color(*rgba)
        widget._flat = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[radius], texture=tex)
        Color(*edge)
        widget._flat_edge = Line(rounded_rectangle=(widget.x, widget.y, widget.width, widget.height, radius), width=dp(0.8))

    def update(w, *_):
        w._flat.pos = w.pos
        w._flat.size = w.size
        w._flat_edge.rounded_rectangle = (w.x, w.y, w.width, w.height, radius)
    widget.bind(pos=update, size=update)


class GlassButton(Button):
    def __init__(self, tint=None, active=False, radius=16, **kwargs):
        super().__init__(**kwargs)
        if tint is None:
            tint = accent_rgb()
        self.tint_rgb = tint
        self.is_active = active
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        # Flat style: plain tinted fill, no glass sheen/border (glass stays only on the command input).
        self.fill_base = 0.26 if active else 0.12
        flat_style(self, (tint[0], tint[1], tint[2], self.fill_base), dp(radius))
        self.bind(state=self.state_changed)

    def state_changed(self, *_):
        fc = getattr(self, "_flat_c", None)
        if fc is not None:
            t = self.tint_rgb
            fc.rgba = (t[0], t[1], t[2], self.fill_base + (0.16 if self.state == "down" else 0.0))


class SendWaveButton(Button):
    def __init__(self, tint_rgb=None, icon_rgba=(1, 1, 1, 1), **kwargs):
        super().__init__(**kwargs)
        if tint_rgb is None:
            tint_rgb = accent_rgb()
        self.tint_rgb = tint_rgb
        self.icon_rgba = icon_rgba
        self.icon_mode = "wave"
        self.text = ""
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.bind(pos=self.draw_icon, size=self.draw_icon, state=self.draw_icon)
        self.draw_icon()

    def set_mode(self, mode):
        if mode != self.icon_mode:
            self.icon_mode = mode
            self.draw_icon()

    def draw_icon(self, *_):
        self.canvas.after.clear()
        cx, cy = self.center
        down = self.state == "down"
        ic = self.icon_rgba
        t = self.tint_rgb
        with self.canvas.after:
            if self.icon_mode == "plane":
                d = max(min(self.width, self.height) - dp(10), 1)
                Color(t[0], t[1], t[2], 0.70 if down else 0.55)
                Ellipse(pos=(cx - d / 2, cy - d / 2), size=(d, d))
                Color(1, 1, 1, 0.22)
                Ellipse(pos=(cx - d / 2 + dp(2), cy), size=(d - dp(4), d / 2 - dp(1)))
                Color(1, 1, 1, 0.55)
                Line(circle=(cx, cy, d / 2), width=dp(1))
                s = dp(8.5) * (0.92 if down else 1.0)
                ca, sa = math.cos(0.5), math.sin(0.5)

                def rot(px, py):
                    return cx + (px * ca - py * sa) * s, cy + (px * sa + py * ca) * s

                a1 = rot(-1.0, -0.85)
                tip = rot(1.15, 0.0)
                b1 = rot(-1.0, 0.85)
                notch = rot(-0.35, 0.0)
                Color(ic[0], ic[1], ic[2], 0.75)
                Triangle(points=[a1[0], a1[1], tip[0], tip[1], notch[0], notch[1]])
                Color(ic[0], ic[1], ic[2], 1)
                Triangle(points=[b1[0], b1[1], tip[0], tip[1], notch[0], notch[1]])
            else:
                Color(*ic)
                for i, h in enumerate((0.35, 0.7, 1.0, 0.6, 0.4)):
                    x = cx + (i - 2) * dp(5)
                    half = dp(22) * h / 2
                    Line(points=[x, cy - half, x, cy + half], width=dp(1.5), cap="round")


class IconGlassButton(GlassButton):
    def __init__(self, icon_kind="dots", icon_rgba=(1, 1, 1, 1), **kwargs):
        super().__init__(**kwargs)
        self.icon_kind = icon_kind
        self.icon_rgba = icon_rgba
        self.bind(pos=self.draw_icon, size=self.draw_icon)
        self.draw_icon()

    def draw_icon(self, *_):
        self.canvas.after.clear()
        cx, cy = self.center
        with self.canvas.after:
            Color(*self.icon_rgba)
            if self.icon_kind == "dots":
                for dy in (-dp(7), 0, dp(7)):
                    Ellipse(pos=(cx - dp(2.2), cy + dy - dp(2.2)), size=(dp(4.4), dp(4.4)))
            else:
                k = dp(7)
                Line(points=[cx - k, cy - k, cx + k, cy + k], width=dp(1.6), cap="round")
                Line(points=[cx - k, cy + k, cx + k, cy - k], width=dp(1.6), cap="round")


class FlatIconButton(Button):
    """Icon-only flat button without any text. Kinds: dots, copy, check, speaker."""
    def __init__(self, icon_kind="copy", icon_rgba=(1, 1, 1, 1), fill=0.0, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self.icon_kind = icon_kind
        self.icon_rgba = icon_rgba
        with self.canvas:
            self._fill_color = Color(1, 1, 1, fill)
            self._fill_shape = Ellipse(pos=self.pos, size=self.size)
            self._icon_color = Color(*icon_rgba)
            self._icon_rect = Rectangle(texture=icon_texture(icon_kind), pos=self.pos, size=self.size)
        self.bind(pos=self._place, size=self._place, state=self._tint)
        self._place()

    def _place(self, *_):
        u = min(self.width, self.height)
        pos = (self.center_x - u / 2, self.center_y - u / 2)
        self._fill_shape.pos = pos
        self._fill_shape.size = (u, u)
        self._icon_rect.pos = pos
        self._icon_rect.size = (u, u)

    def _tint(self, *_):
        r, g, b, a = self.icon_rgba
        self._icon_color.rgba = (r, g, b, a * (0.55 if self.state == "down" else 1.0))

    def set_kind(self, kind):
        self.icon_kind = kind
        self._icon_rect.texture = icon_texture(kind)


def mk(text):
    """Escape text for Kivy markup."""
    return str(text).replace("&", "&amp;").replace("[", "&bl;").replace("]", "&br;")


_GLASS_TEX = {}


def _glass_gradient(top, bottom):
    """A 1 x 32 vertical gradient texture (rgba tuples 0..1), cached. Smooth, so no hard step is visible."""
    key = (tuple(round(v, 3) for v in top), tuple(round(v, 3) for v in bottom))
    tex = _GLASS_TEX.get(key)
    if tex is None:
        rows = 32
        data = bytearray()
        for i in range(rows):                      # i = 0 is the bottom row
            t = i / (rows - 1.0)
            data.extend(int(max(0, min(255, (bottom[k] + (top[k] - bottom[k]) * t) * 255))) for k in range(4))
        tex = Texture.create(size=(1, rows), colorfmt="rgba")
        tex.blit_buffer(bytes(data), colorfmt="rgba", bufferfmt="ubyte")
        tex.mag_filter = "linear"
        tex.min_filter = "linear"
        _GLASS_TEX[key] = tex
    return tex


def _grain_texture():
    """A small tileable noise texture: the faint 'frosted' grain of real glass."""
    tex = _GLASS_TEX.get("grain")
    if tex is None:
        import random as _r
        rnd = _r.Random(7)
        size = 64
        data = bytearray()
        for _ in range(size * size):
            v = rnd.randint(150, 255)
            data.extend((v, v, v, rnd.randint(0, 255)))
        tex = Texture.create(size=(size, size), colorfmt="rgba")
        tex.blit_buffer(bytes(data), colorfmt="rgba", bufferfmt="ubyte")
        tex.wrap = "repeat"
        tex.mag_filter = "linear"
        _GLASS_TEX["grain"] = tex
    return tex


def _frost_plain(widget, radius=22, tint=None, alpha=0.13, edge=0.34):
    if tint is None:
        tint = accent_rgb()
    r = dp(radius)
    if base.UI_LIGHT:
        if alpha >= 0.2:                                  # coloured (selected / primary) glass
            body = (tint[0], tint[1], tint[2], min(0.92, alpha * 2.2))
        else:                                             # neutral milk glass
            body = (1, 1, 1, min(0.85, 0.50 + alpha * 2.0))
        sheen = (1, 1, 1, 0.22)
        line = (tint[0] * 0.55, tint[1] * 0.55, tint[2] * 0.6, min(1.0, edge * 0.9 + 0.10))
    else:
        body = (tint[0], tint[1], tint[2], alpha)
        sheen = (1, 1, 1, alpha * 0.5)
        line = (tint[0] * 0.5 + 0.5, tint[1] * 0.5 + 0.5, tint[2] * 0.5 + 0.5, edge)
    widget._fr_a0 = body[3]
    with widget.canvas.before:
        widget._fr_body_c = Color(*body)
        widget._fr_body = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[r])
        widget._fr_sheen_c = Color(*sheen)
        widget._fr_sheen = RoundedRectangle(pos=(widget.x, widget.y + widget.height * 0.55),
                                            size=(widget.width, widget.height * 0.45), radius=[r, r, 0, 0])
        widget._fr_edge_c = Color(*line)
        widget._fr_edge = Line(rounded_rectangle=(widget.x, widget.y, widget.width, widget.height, r), width=dp(1))

    def update(w, *_):
        w._fr_body.pos = w.pos
        w._fr_body.size = w.size
        w._fr_sheen.pos = (w.x, w.y + w.height * 0.55)
        w._fr_sheen.size = (w.width, w.height * 0.45)
        w._fr_edge.rounded_rectangle = (w.x, w.y, w.width, w.height, r)

    widget.bind(pos=update, size=update)


def frost(widget, radius=22, tint=None, alpha=0.13, edge=0.34):
    if not GLASS_FX:
        return _frost_plain(widget, radius, tint, alpha, edge)
    """Glassmorphism: soft outer glow or shadow, translucent tinted body, smooth top light, fine grain,
    a bright upper rim and a darker lower rim. Everything is drawn once and only moved when the widget moves."""
    if tint is None:
        tint = accent_rgb()
    r = dp(radius)
    light = base.UI_LIGHT
    if light:
        if alpha >= 0.2:                                  # coloured (selected / primary) glass
            body = (tint[0], tint[1], tint[2], min(0.92, alpha * 2.2))
        else:                                             # neutral milk glass
            body = (1, 1, 1, min(0.85, 0.50 + alpha * 2.0))
        sheen_top, sheen_bot = (1, 1, 1, 0.55), (1, 1, 1, 0.0)
        line = (tint[0] * 0.55, tint[1] * 0.55, tint[2] * 0.6, min(1.0, edge * 0.9 + 0.10))
        rim_hi, rim_lo = (1, 1, 1, 0.80), (tint[0] * 0.3, tint[1] * 0.3, tint[2] * 0.4, 0.22)
        halo = (0.0, 0.0, 0.0)
        halo_a = (0.07, 0.045, 0.025)
        grain_a = 0.05
    else:
        body = (tint[0], tint[1], tint[2], alpha)
        sheen_top, sheen_bot = (1, 1, 1, min(0.30, alpha * 1.6 + 0.05)), (1, 1, 1, 0.0)
        line = (tint[0] * 0.5 + 0.5, tint[1] * 0.5 + 0.5, tint[2] * 0.5 + 0.5, edge)
        rim_hi, rim_lo = (1, 1, 1, min(0.55, edge + 0.20)), (0.0, 0.0, 0.0, 0.30)
        halo = tint
        halo_a = (0.060, 0.035, 0.018)
        grain_a = 0.035
    widget._fr_a0 = body[3]
    grain = _grain_texture()
    small = widget.width <= dp(64) and widget.height <= dp(64)       # small icon buttons stay light
    with widget.canvas.before:
        widget._fr_halo = []
        for k, (grow, a) in enumerate(zip((dp(7), dp(4), dp(2)), () if small else halo_a)):
            c = Color(halo[0], halo[1], halo[2], a)
            rr = RoundedRectangle(pos=(widget.x - grow, widget.y - grow - dp(1.5)),
                                  size=(widget.width + 2 * grow, widget.height + 2 * grow), radius=[r + grow])
            widget._fr_halo.append((c, rr, grow))
        widget._fr_body_c = Color(*body)
        widget._fr_body = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[r])
        widget._fr_sheen_c = Color(1, 1, 1, 1)
        widget._fr_sheen = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[r],
                                            texture=_glass_gradient(sheen_top, sheen_bot))
        Color(1, 1, 1, 0 if small else grain_a)
        widget._fr_grain = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[r], texture=grain,
                                            tex_coords=(0, 0, max(1, widget.width / dp(64)), 0,
                                                        max(1, widget.width / dp(64)), max(1, widget.height / dp(64)),
                                                        0, max(1, widget.height / dp(64))))
        widget._fr_edge_c = Color(*line)
        widget._fr_edge = Line(rounded_rectangle=(widget.x, widget.y, widget.width, widget.height, r), width=dp(1))
        widget._fr_rim_lo_c = Color(*rim_lo)
        widget._fr_rim_lo = Line(points=[widget.x + r, widget.y + dp(1), widget.right - r, widget.y + dp(1)], width=dp(0.9))
        widget._fr_rim_hi_c = Color(*rim_hi)
        widget._fr_rim_hi = Line(points=[widget.x + r, widget.top - dp(1), widget.right - r, widget.top - dp(1)], width=dp(0.9))

    def update(w, *_):
        for c, rr, grow in w._fr_halo:
            rr.pos = (w.x - grow, w.y - grow - dp(1.5))
            rr.size = (w.width + 2 * grow, w.height + 2 * grow)
        w._fr_body.pos = w.pos
        w._fr_body.size = w.size
        w._fr_sheen.pos = w.pos
        w._fr_sheen.size = w.size
        w._fr_grain.pos = w.pos
        w._fr_grain.size = w.size
        tx, ty = max(1, w.width / dp(64)), max(1, w.height / dp(64))
        w._fr_grain.tex_coords = (0, 0, tx, 0, tx, ty, 0, ty)
        w._fr_edge.rounded_rectangle = (w.x, w.y, w.width, w.height, r)
        w._fr_rim_lo.points = [w.x + r, w.y + dp(1), w.right - r, w.y + dp(1)]
        w._fr_rim_hi.points = [w.x + r, w.top - dp(1), w.right - r, w.top - dp(1)]

    widget.bind(pos=update, size=update)


class FrostButton(Button):
    """Glass button. `marker=True` draws a small glowing dot on the left (selected item)."""

    def __init__(self, tint=None, alpha=0.11, radius=18, edge=0.30, marker=False, **kwargs):
        if tint is None:
            tint = accent_rgb()
        kwargs.setdefault("markup", True)
        kwargs.setdefault("halign", "left")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)
        self.background_normal = ""
        self.background_down = ""
        self.background_color = (0, 0, 0, 0)
        self._base_alpha = alpha
        self._margin = dp(36) if marker else dp(18)
        frost(self, radius, tint, alpha, edge)
        self._fr_edge_a = self._fr_edge_c.a
        self._fr_sheen_a = self._fr_sheen_c.a
        if marker:
            with self.canvas.after:
                Color(tint[0] * 0.4 + 0.6, tint[1] * 0.4 + 0.6, tint[2] * 0.4 + 0.6, 1)
                self._dot = Ellipse(size=(dp(9), dp(9)), pos=(self.x + dp(15), self.center_y - dp(4.5)))
            self.bind(pos=self._move_dot, size=self._move_dot)
        self.bind(size=self._fit_text, state=self._feedback, disabled=self._dim, on_press=lambda *_: buzz())
        self._fit_text()

    def _move_dot(self, *_):
        self._dot.pos = (self.x + dp(15), self.center_y - dp(4.5))

    def _fit_text(self, *_):
        self.text_size = (max(0, self.width - 2 * self._margin), self.height)

    def _feedback(self, *_):
        """Pressed: the glass gets denser, the edge brighter, the sheen softer; released: it eases back."""
        down = self.state == "down"
        try:
            Animation.cancel_all(self._fr_body_c)
            Animation.cancel_all(self._fr_edge_c)
            Animation(a=min(1.0, self._fr_a0 + (0.22 if down else 0.0)), d=0.07 if down else 0.18, t="out_quad").start(self._fr_body_c)
            Animation(a=(0.95 if down else self._fr_edge_a), d=0.07 if down else 0.2).start(self._fr_edge_c)
            self._fr_sheen_c.a = 0.04 if down else self._fr_sheen_a
        except Exception:
            self._fr_body_c.a = min(1.0, self._fr_a0 + (0.16 if down else 0.0))

    def _dim(self, *_):
        """A button that cannot be used now is clearly faded."""
        self.opacity = 0.42 if self.disabled else 1.0


class Hair(Widget):
    """A thin horizontal light line."""

    def __init__(self, alpha=0.16, **kwargs):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(1))
        super().__init__(**kwargs)
        with self.canvas:
            Color(*((0.1, 0.2, 0.4, alpha) if base.UI_LIGHT else (1, 1, 1, alpha)))
            self._line = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._upd, size=self._upd)

    def _upd(self, *_):
        self._line.pos = self.pos
        self._line.size = self.size


class AvatarCircle(Widget):
    """Round profile photo; without a photo: a ring with the first letter of the name."""

    def __init__(self, app, letter="", **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        super().__init__(**kwargs)
        self.app = app
        self.letter = (letter or "?")[:1].upper()
        self._lab = make_label(self.letter, 20, "#FFFFFF", True, size_hint=(None, None))
        self.bind(pos=self._draw, size=self._draw)
        self._draw()

    def refresh(self, letter=None):
        if letter is not None:
            self.letter = (letter or "?")[:1].upper()
        self._draw()

    def _draw(self, *_):
        theme = THEMES[self.app.theme_index]
        acc = hex_color(theme["accent"])[:3]
        self.canvas.clear()
        if self._lab.parent is self:
            self.remove_widget(self._lab)
        d = min(self.width, self.height)
        if d < 2:
            return
        x, y = self.x + (self.width - d) / 2.0, self.y + (self.height - d) / 2.0
        tex = avatar_texture(self.app.avatar_path())
        with self.canvas:
            Color(acc[0], acc[1], acc[2], 0.95)
            Ellipse(pos=(x - dp(2), y - dp(2)), size=(d + dp(4), d + dp(4)))
            if tex is not None:
                Color(1, 1, 1, 1)
                Ellipse(pos=(x, y), size=(d, d), texture=tex)
            else:
                Color(acc[0] * 0.35, acc[1] * 0.35, acc[2] * 0.35, 1)
                Ellipse(pos=(x, y), size=(d, d))
        if tex is None:
            self._lab.font_size = d * 0.42
            self._lab.text = self.letter
            self._lab.size = (d, d)
            self._lab.pos = (x, y)
            self.add_widget(self._lab)


class TapOpenMixin:
    """A short tap (not a scroll, not a button inside) on a code box / table opens it on its own screen."""

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            touch.ud["blk_tap"] = (self, touch.pos[0], touch.pos[1], time.time())
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        info = touch.ud.get("blk_tap")
        handled = super().on_touch_up(touch)
        try:
            if (info and info[0] is self and not handled and not getattr(self, "full_view", False) and self.collide_point(*touch.pos)
                    and abs(touch.pos[0] - info[1]) < dp(10) and abs(touch.pos[1] - info[2]) < dp(10) and time.time() - info[3] < 0.7):
                touch.ud["blk_tap"] = None
                Clock.schedule_once(lambda dt: self._open_viewer(), 0)
        except Exception:
            save_crash("Block tap failed:\n" + traceback.format_exc())
        return handled


class CodeBlock(TapOpenMixin, BoxLayout):
    """A code box like in ChatGPT: language name, a copy button and the code, which scrolls sideways."""

    def __init__(self, app, code, lang, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(2),
                         padding=[dp(8), dp(4), dp(8), dp(8)], **kwargs)
        self.app = app
        self.code = code
        self.lang = lang
        self.full_view = False
        theme = THEMES[app.theme_index]
        self.opacity = 0
        Clock.schedule_once(lambda dt: setattr(self, "opacity", 1), 0.2)
        self.bind(minimum_height=self.setter("height"))
        with self.canvas.before:
            Color(0.03, 0.05, 0.09, 0.96) if not base.UI_LIGHT else Color(0.92, 0.94, 0.98, 1)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
            Color(1, 1, 1, 0.10) if not base.UI_LIGHT else Color(0, 0, 0, 0.10)
            self._ln = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(12)), width=dp(1))
        self.bind(pos=self._paint, size=self._paint)
        head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(30))
        head.add_widget(make_label((lang or "code").lower(), 11, muted(), False, halign="left", padding=(dp(4), 0)))
        copy = GlassButton(text=app.t("code_copy"), tint=hex_color(theme["accent"])[:3], active=False, radius=8,
                           size_hint=(None, None), size=(dp(104), dp(26)), font_size=dp(12), color=hex_color(theme["text"]))

        def do_copy(btn):
            try:
                from kivy.core.clipboard import Clipboard
                Clipboard.copy(code)
                btn.text = app.t("code_copied")
                Clock.schedule_once(lambda dt: setattr(btn, "text", app.t("code_copy")), 1.4)
            except Exception:
                save_crash("Code copy failed:\n" + traceback.format_exc())
        copy.bind(on_release=do_copy)
        if is_html_doc(code, lang):
            run = IconButton(kind="play", tint=hex_color(theme["accent"])[:3], alpha=0.18, radius=8, icon_rgba=hex_color(theme["text"]),
                             size_hint=(None, None), size=(dp(48), dp(26)))
            run.bind(on_release=lambda *_: app.open_artifact(code))
            head.add_widget(run)
        head.add_widget(copy)
        self.add_widget(head)
        lines = code.replace("\t", "    ").split("\n")
        label = Label(text="\n".join(lines), font_size=dp(12.5), color=hex_color(theme["text"]), halign="left", valign="top",
                      size_hint=(None, None), markup=False)
        label.bind(texture_size=lambda inst, ts: setattr(inst, "size", (max(ts[0], 1), max(ts[1], 1))))
        label.text_size = (None, None)
        label.texture_update()
        label.size = label.texture_size
        scroll = ScrollView(do_scroll_x=True, do_scroll_y=False, bar_width=dp(3), size_hint_y=None,
                            height=max(dp(24), label.texture_size[1] + dp(14)), scroll_type=["bars", "content"])
        scroll.add_widget(label)
        self.add_widget(scroll)

    def _paint(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size
        self._ln.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(12))

    def _open_viewer(self):
        self.app.open_block("code", self.code, self.lang)


class PinchScroll(ScrollView):
    """A scroll view that also zooms with two fingers: the picture follows the fingers at once, and when they are lifted
    on_zoom(factor) is called so the content can be built again at the new size."""

    def __init__(self, on_zoom=None, target=None, **kwargs):
        super().__init__(**kwargs)
        self.on_zoom_cb = on_zoom
        self.target = target
        self._pts = {}
        self._d0 = None
        self._factor = 1.0
        self._pinching = False
        self._saved = None
        self._scale = None

    def _dist(self):
        pts = list(self._pts.values())
        if len(pts) < 2:
            return 0.0
        return ((pts[0].x - pts[1].x) ** 2 + (pts[0].y - pts[1].y) ** 2) ** 0.5

    def _live(self, factor):
        t = self.target
        if t is None:
            return
        if self._scale is None:
            with t.canvas.before:
                PushMatrix()
                self._scale = Scale(1, 1, 1)
            with t.canvas.after:
                PopMatrix()
        pts = list(self._pts.values())
        mx = sum(p.x for p in pts) / max(1, len(pts))
        my = sum(p.y for p in pts) / max(1, len(pts))
        self._scale.origin = (mx, my)
        self._scale.x = self._scale.y = factor

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            self._pts[touch.uid] = touch
            if len(self._pts) == 2:
                self._d0 = self._dist() or None
                self._pinching = True
                self._factor = 1.0
                self._saved = (self.do_scroll_x, self.do_scroll_y)
                self.do_scroll_x = self.do_scroll_y = False
                return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if self._pinching:
            if self._d0:
                d = self._dist()
                if d:
                    self._factor = max(0.4, min(3.5, d / self._d0))
                    try:
                        self._live(self._factor)
                    except Exception:
                        pass
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        was = touch.uid in self._pts
        self._pts.pop(touch.uid, None)
        result = super().on_touch_up(touch)
        if was and self._pinching and len(self._pts) < 2:
            self._pinching = False
            if self._saved:
                self.do_scroll_x, self.do_scroll_y = self._saved
            factor = self._factor
            self._factor = 1.0
            try:
                if self._scale is not None:
                    self._scale.x = self._scale.y = 1.0
            except Exception:
                pass
            if self.on_zoom_cb and abs(factor - 1.0) > 0.04:
                Clock.schedule_once(lambda dt: self.on_zoom_cb(factor), 0)
            return True
        return result


class TableGrid(GridLayout):
    """The cells are plain labels; the backgrounds and the lines are drawn here, a few long lines instead of a frame per cell,
    and only after the cells have their place (no stray lines in a corner)."""

    def __init__(self, widths, heights, acc, **kwargs):
        super().__init__(cols=len(widths), size_hint=(None, None), spacing=0, **kwargs)
        self.col_w = widths
        self.row_h = heights
        self.acc = acc
        self.width = sum(widths)
        self.height = sum(heights)
        self._ready = False
        self.bind(pos=self._draw, size=self._draw)
        Clock.schedule_once(self._first, 0.05)

    def _first(self, *_):
        self._ready = True
        self._draw()

    def _draw(self, *_):
        if not self._ready:
            return
        try:
            self.canvas.before.clear()
            x0, top, w, h = self.x, self.top, self.width, self.height
            line_c = (0, 0, 0, 0.16) if base.UI_LIGHT else (1, 1, 1, 0.16)
            with self.canvas.before:
                y = top
                for r, rh in enumerate(self.row_h):
                    y -= rh
                    if r == 0:
                        Color(self.acc[0], self.acc[1], self.acc[2], 0.34)
                        Rectangle(pos=(x0, y), size=(w, rh))
                    elif r % 2 == 0:
                        Color(*((0, 0, 0, 0.04) if base.UI_LIGHT else (1, 1, 1, 0.05)))
                        Rectangle(pos=(x0, y), size=(w, rh))
                Color(*line_c)
                y = top
                lw = dp(0.8)
                Line(points=[x0, y, x0 + w, y], width=lw)
                for rh in self.row_h:
                    y -= rh
                    Line(points=[x0, y, x0 + w, y], width=lw)
                x = x0
                Line(points=[x, top, x, top - h], width=lw)
                for cw in self.col_w:
                    x += cw
                    Line(points=[x, top, x, top - h], width=lw)
        except Exception:
            pass


class TableBlock(TapOpenMixin, BoxLayout):
    """In the chat: a preview that moves sideways only (up/down belongs to the chat) with a hint to open it.
    On its own screen (full=True): the whole table, any direction, pinch to zoom."""

    def __init__(self, app, rows, full=False, zoom=1.0, on_zoom=None, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, **kwargs)
        self.app = app
        self.full_view = full
        theme = THEMES[app.theme_index]
        acc = hex_color(theme["accent"])[:3]
        text_c = hex_color(theme["text"])
        ncols = max(len(r) for r in rows)
        rows = [[clean_md(c) for c in r] + [""] * (ncols - len(r)) for r in rows]
        self.rows = rows
        z = max(0.6, min(3.0, float(zoom)))
        cw_char = dp(8.2) * z
        widths = []
        for c in range(ncols):
            longest = max(max((len(x) for x in rows[r][c].split("\n")), default=0) for r in range(len(rows)))
            widths.append(min(max(dp(84) * z, longest * cw_char + dp(22) * z), dp(250) * z))
        heights = []
        for r, row in enumerate(rows):
            hs = []
            for c in range(ncols):
                chars = max(4, int((widths[c] - dp(18) * z) / cw_char))
                lines = sum(max(1, -(-len(part) // chars)) for part in row[c].split("\n"))
                hs.append(lines * dp(19) * z + dp(14) * z)
            heights.append(max(hs))
        grid = TableGrid(widths, heights, acc)
        for r, row in enumerate(rows):
            for c in range(ncols):
                cell = Label(text=row[c], font_size=dp(13) * z, bold=(r == 0), color=text_c, halign="left", valign="middle",
                             size_hint=(None, None), size=(widths[c], heights[r]), padding=(dp(9) * z, dp(5) * z))
                cell.text_size = (widths[c] - dp(18) * z, None)
                grid.add_widget(cell)
        total_h = sum(heights)
        self.grid = grid
        if full:
            scroll = PinchScroll(on_zoom=on_zoom, target=grid, do_scroll_x=True, do_scroll_y=True, bar_width=dp(4),
                                 scroll_distance=dp(6), scroll_timeout=120, scroll_type=["bars", "content"])
            scroll.add_widget(grid)
            self.size_hint_y = 1
            self.add_widget(scroll)
            self.scroll = scroll
            return
        clip = dp(300)
        scroll = ScrollView(do_scroll_x=True, do_scroll_y=False, bar_width=dp(3), size_hint_y=None, scroll_distance=dp(8),
                            height=min(total_h + dp(4), clip), scroll_type=["bars", "content"])
        scroll.scroll_y = 1
        scroll.add_widget(grid)
        self.add_widget(scroll)
        hint = make_label("\u2922 " + app.t("open_full"), 11, muted(), False, halign="left", size_hint_y=None, height=dp(20))
        hint.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
        self.add_widget(hint)
        self.height = scroll.height + hint.height
        self.scroll = scroll

    def _open_viewer(self):
        self.app.open_block("table", self.rows, "")


class LiveOverlay(FloatLayout):
    """Live conversation screen: only the living orb in the middle over a frosted, darkened background."""

    def __init__(self, app, **kwargs):
        super().__init__(size_hint=(1, 1), opacity=0, **kwargs)
        self.app = app
        theme = THEMES[app.theme_index]
        tint = hex_color(theme["accent"])[:3]
        bg = hex_color(theme["background"])
        with self.canvas.before:
            Color(bg[0] * 0.5, bg[1] * 0.5, bg[2] * 0.5, 0.80)
            self._bg = Rectangle(pos=self.pos, size=self.size)
            Color(1, 1, 1, 0.50)
            self._glow = Rectangle(texture=glow_texture(tint), pos=(0, 0), size=(10, 10))
        self.bind(pos=self._layout, size=self._layout)
        self.orb = AnimatedCore(app.theme_index, size_hint=(None, None), size=(dp(290), dp(290)),
                                pos_hint={"center_x": 0.5, "center_y": 0.55})
        self.add_widget(self.orb)
        self.status = make_label(app.t("live_listen"), 17, theme["text"], True, size_hint=(None, None), size=(dp(300), dp(30)),
                                 pos_hint={"center_x": 0.5, "center_y": 0.33})
        self.add_widget(self.status)
        self.add_widget(make_label(app.t("live_hint"), 12, muted(), False, size_hint=(None, None), size=(dp(320), dp(24)),
                                   pos_hint={"center_x": 0.5, "center_y": 0.285}))
        end = FrostButton(tint=tint, alpha=0.20, radius=24, text=mk(app.t("live_end")), font_size=dp(16), halign="center",
                          size_hint=(None, None), size=(dp(190), dp(52)), pos_hint={"center_x": 0.5, "y": 0.07},
                          color=hex_color(theme["text"]))
        end.bind(on_release=lambda *_: app.stop_live())
        self.add_widget(end)
        self._ev = Clock.schedule_interval(self._poll, 0.4)
        Animation(opacity=1, d=0.35, t="out_quad").start(self)

    def _layout(self, *_):
        self._bg.pos, self._bg.size = self.pos, self.size
        d = max(self.width, self.height) * 1.1
        self._glow.size = (d, d)
        self._glow.pos = (self.center_x - d / 2.0, self.center_y - d / 2.0)

    def _poll(self, dt):
        app = self.app
        if app._busy:
            key = "live_speak" if app.orb_state == "speaking" else "live_think"
        elif app.orb_state == "listening":
            key = "live_listen"
        elif app.orb_state == "speaking" or app._stream_active:
            key = "live_speak"
        else:
            key = "live_listen"
        self.status.text = app.t(key)

    def close(self):
        try:
            self._ev.cancel()
        except Exception:
            pass
        anim = Animation(opacity=0, d=0.3, t="in_quad")
        anim.bind(on_complete=lambda *a: self.parent.remove_widget(self) if self.parent else None)
        anim.start(self)

    def on_touch_down(self, touch):
        super().on_touch_down(touch)
        return True                      # nothing behind the live screen can be touched

    def on_touch_move(self, touch):
        return True

    def on_touch_up(self, touch):
        super().on_touch_up(touch)
        return True


class GlassSheet(FloatLayout):
    """Frosted panel over a dim scrim: used for the menu and for every section opened from it."""

    def __init__(self, app, title, body, back=None, anchor="center", height=None, **kwargs):
        super().__init__(size_hint=(1, 1), **kwargs)
        self.app = app
        self.closing = False
        theme = THEMES[app.theme_index]
        tint = hex_color(theme["accent"])[:3]
        with self.canvas.before:
            self._bg_c = Color(1, 1, 1, 0)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
            self._scrim_c = Color(*((0.86, 0.92, 1.0, 0.62) if base.UI_LIGHT else (0.0, 0.01, 0.05, 0.66)))
            self._scrim = Rectangle(pos=self.pos, size=self.size)
            self._glow_c = Color(1, 1, 1, 0.30 if base.UI_LIGHT else 0.55)
            self._glow = Rectangle(texture=glow_texture(tint), pos=(0, 0), size=(10, 10))
        self.bind(pos=self._layout, size=self._layout)
        self._fit = (0.94, 0.9) if anchor == "center" else (0.80, None)
        panel = BoxLayout(orientation="vertical", padding=(dp(14), dp(10), dp(14), dp(14)), spacing=dp(8))
        panel.size_hint = (self._fit[0] * 0.92, self._fit[1] * 0.92) if self._fit[1] else (self._fit[0], None)
        if not self._fit[1]:
            panel.height = dp(height or 360)
        panel.pos_hint = ({"center_x": 0.5, "center_y": 0.5} if anchor == "center"
                          else {"right": 0.96, "top": 0.93})
        frost(panel, 28, tint, 0.15, 0.45)
        self.panel = panel
        head = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(44), spacing=dp(8))
        if back is not None:
            b = IconButton(kind="back", tint=tint, alpha=0.12, radius=14, icon_rgba=hex_color(theme["text"]),
                           size_hint_x=None, width=dp(44))
            b.bind(on_release=lambda *_: back())
            head.add_widget(b)
        head.add_widget(make_label(title, 17, theme["accent"], True, halign="left"))
        x = IconButton(kind="cross", tint=tint, alpha=0.12, radius=14, icon_rgba=hex_color(theme["text"]),
                       size_hint_x=None, width=dp(44))
        x.bind(on_release=lambda *_: self.dismiss())
        head.add_widget(x)
        panel.add_widget(head)
        panel.add_widget(Hair())
        panel.add_widget(body)
        self._body = body
        self.add_widget(panel)
        self.opacity = 0

    def _layout(self, *_):
        self._scrim.pos = self.pos
        self._scrim.size = self.size
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        size = max(self.width, self.height) * 1.2
        self._glow.size = (size, size)
        self._glow.pos = (self.right - size * 0.7, self.top - size * 0.6)

    def open(self):
        texture = capture_blur(self.app.root_layout) if hasattr(self.app, "root_layout") else None
        if texture is not None:                 # the app screen behind turns into fog
            self._bg_rect.texture = texture
            self._scrim_c.a = 0.30 if base.UI_LIGHT else 0.38
            Animation(a=1, d=0.30, t="out_quad").start(self._bg_c)
        Window.add_widget(self)
        self.app.sheet_opened(self)
        Animation(opacity=1, d=0.22, t="out_quad").start(self)
        if self._fit[1]:
            Animation(size_hint=self._fit, d=0.28, t="out_cubic").start(self.panel)
        body = getattr(self, "_body", None)
        if body is not None:                      # the rows float in one after another
            for i, row in enumerate(list(body.children)[::-1][:8]):
                row.opacity = 0
                Clock.schedule_once(lambda dt, w=row: Animation(opacity=1, d=0.24, t="out_quad").start(w),
                                    0.06 + 0.05 * i)

    def dismiss(self, *args, **kwargs):
        if self.closing:
            return
        self.closing = True
        self.app.sheet_closed(self)

        def remove(*_):
            if self.parent is not None:
                self.parent.remove_widget(self)

        anim = Animation(opacity=0, d=0.16, t="in_quad")
        anim.bind(on_complete=remove)
        anim.start(self)

    def on_touch_down(self, touch):
        if self.closing:
            return True
        if super().on_touch_down(touch):
            return True
        if not self.panel.collide_point(*touch.pos):
            self.dismiss()
        return True

    def on_touch_move(self, touch):
        super().on_touch_move(touch)
        return True

    def on_touch_up(self, touch):
        super().on_touch_up(touch)
        return True


class GlassDialog(GlassSheet):
    """Small frosted dialog (rename, confirm, emoji panel...): same look as the sheets."""

    def __init__(self, app, content, size_hint=(0.92, None), height=None, pos_hint=None, auto_dismiss=True, **kwargs):
        FloatLayout.__init__(self, size_hint=(1, 1))
        self.app = app
        self.closing = False
        self.auto_dismiss = auto_dismiss
        self._body = None
        theme = THEMES[app.theme_index]
        tint = hex_color(theme["accent"])[:3]
        with self.canvas.before:
            self._bg_c = Color(1, 1, 1, 0)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
            self._scrim_c = Color(*((0.86, 0.92, 1.0, 0.62) if base.UI_LIGHT else (0.0, 0.01, 0.05, 0.66)))
            self._scrim = Rectangle(pos=self.pos, size=self.size)
            self._glow_c = Color(1, 1, 1, 0.30 if base.UI_LIGHT else 0.55)
            self._glow = Rectangle(texture=glow_texture(tint), pos=(0, 0), size=(10, 10))
        self.bind(pos=self._layout, size=self._layout)
        sh = (size_hint[0], size_hint[1]) if size_hint else (0.92, None)
        self._fit = sh if sh[1] is not None else (sh[0], None)
        panel = BoxLayout(orientation="vertical")
        if sh[1] is not None:
            panel.size_hint = (sh[0] * 0.94, sh[1] * 0.94)
        else:
            panel.size_hint = (sh[0], None)
            panel.height = height or dp(240)
        panel.pos_hint = pos_hint or {"center_x": 0.5, "center_y": 0.5}
        frost(panel, 28, tint, 0.15, 0.45)
        panel.add_widget(content)
        self.panel = panel
        self.add_widget(panel)
        self.opacity = 0

    def on_touch_down(self, touch):
        if self.closing:
            return True
        if FloatLayout.on_touch_down(self, touch):
            return True
        if self.auto_dismiss and not self.panel.collide_point(*touch.pos):
            self.dismiss()
        return True


MONTHS = {
    "tg": ("Январ", "Феврал", "Март", "Апрел", "Май", "Июн", "Июл", "Август", "Сентябр", "Октябр", "Ноябр", "Декабр"),
    "ru": ("Январь", "Февраль", "Март", "Апрель", "Май", "Июнь", "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"),
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"),
}


class ListPicker(BoxLayout):
    """A short scrollable list: tap one value (day, month or year)."""

    def __init__(self, title, items, acc, text_color, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(4), **kwargs)
        self.value = None
        self.buttons = []
        self.acc = acc
        self.add_widget(make_label(title, 11, muted(), False, size_hint_y=None, height=dp(18)))
        from kivy.uix.scrollview import ScrollView
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(2))
        box = BoxLayout(orientation="vertical", spacing=dp(4), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        for i, label in enumerate(items):
            b = FrostButton(tint=acc, alpha=0.07, radius=12, text=mk(str(label)), font_size=dp(14), halign="center",
                            size_hint_y=None, height=dp(38), color=hex_color(text_color))
            b.bind(on_release=lambda inst, k=i: self.select(k))
            self.buttons.append(b)
            box.add_widget(b)
        self.scroll.add_widget(box)
        self.add_widget(self.scroll)

    def select(self, index):
        for i, b in enumerate(self.buttons):
            b._fr_a0 = 0.55 if i == index else 0.07
            b._fr_body_c.a = b._fr_a0
        self.value = index

    def show(self, index):
        Clock.schedule_once(lambda dt: self.scroll.scroll_to(self.buttons[index], padding=dp(60)), 0.15)


STEP_LABELS = {"tg": ("Забон", "Ном", "Ҳисоб", "Профил"), "ru": ("Язык", "Имя", "Аккаунт", "Профиль"), "en": ("Language", "Name", "Account", "Profile")}


class StepBar(FloatLayout):
    """Checkout-style progress: finished steps are filled circles with a tick, the current one glows, the rest are dim rings."""

    def __init__(self, acc, text_color, labels, **kwargs):
        super().__init__(size_hint=(0.88, None), height=dp(52), pos_hint={"center_x": 0.5, "top": 0.985}, **kwargs)
        self.acc = tuple(acc)[:3]
        self.step = 0
        self.labels = []
        for text in labels:
            lab = make_label(text, 10, "#FFFFFF", False, size_hint=(None, None), height=dp(14))
            self.labels.append(lab)
            self.add_widget(lab)
        self._dim = (0.1, 0.2, 0.4, 0.28) if base.UI_LIGHT else (1, 1, 1, 0.22)
        self._text = text_color
        self.bind(pos=self._draw, size=self._draw)

    def set_step(self, index):
        self.step = index
        self.opacity = 0 if index < 0 else 1
        self._draw()

    def _draw(self, *_):
        n = len(self.labels)
        if n == 0 or self.width < 10:
            return
        gap = self.width / n
        r = dp(11)
        cy = self.top - dp(16)
        a = self.acc
        self.canvas.before.clear()          # (not self.canvas: that would also drop the labels' canvases)
        with self.canvas.before:
            for i in range(n):
                cx = self.x + gap * (i + 0.5)
                if i < n - 1:
                    Color(*(a + (0.85,) if i < self.step else self._dim))
                    Line(points=[cx + r + dp(4), cy, cx + gap - r - dp(4), cy], width=dp(1.6), cap="round")
                if i < self.step:                                  # done: filled circle with a tick
                    Color(a[0], a[1], a[2], 0.95)
                    Ellipse(pos=(cx - r, cy - r), size=(2 * r, 2 * r))
                    Color(1, 1, 1, 1)
                    Line(points=[cx - r * 0.42, cy - r * 0.02, cx - r * 0.1, cy - r * 0.38, cx + r * 0.46, cy + r * 0.34],
                         width=dp(1.8), cap="round", joint="round")
                elif i == self.step:                                # current: glowing ring and dot
                    Color(a[0], a[1], a[2], 0.22)
                    Ellipse(pos=(cx - r - dp(4), cy - r - dp(4)), size=(2 * (r + dp(4)), 2 * (r + dp(4))))
                    Color(a[0], a[1], a[2], 1)
                    Line(circle=(cx, cy, r), width=dp(1.8))
                    Ellipse(pos=(cx - dp(4), cy - dp(4)), size=(dp(8), dp(8)))
                else:                                               # next: dim ring
                    Color(*self._dim)
                    Line(circle=(cx, cy, r), width=dp(1.4))
        for i, lab in enumerate(self.labels):
            cx = self.x + gap * (i + 0.5)
            lab.width = gap
            lab.pos = (cx - gap / 2, self.top - dp(46))
            lab.color = hex_color("#FFFFFF") if False else (hex_color(self._text) if i <= self.step else hex_color(muted()))
            lab.opacity = 1 if i <= self.step else 0.7


class AuroraScreen(FloatLayout):
    """First-run screen: moving glows, a living orb, a dotted wordmark and a frosted card per step."""

    def __init__(self, app, **kwargs):
        super().__init__(size_hint=(1, 1), **kwargs)
        self.app = app
        theme = THEMES[app.theme_index]
        self.acc = hex_color(theme["accent"])[:3]
        self.acc2 = hex_color(theme["accent2"])[:3]
        self.step = 0
        self._t = 0.0
        self._kick = 0.0
        with self.canvas.before:
            Color(1, 1, 1, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size,
                                 texture=(vertical_gradient((0.78, 0.84, 0.93), (0.86, 0.90, 0.95)) if base.UI_LIGHT
                                          else vertical_gradient((0.05, 0.11, 0.25), (0.008, 0.015, 0.05))))
            self._blobs = []
            for rgb, alpha in ((self.acc, 0.50), (self.acc2, 0.55), ((0.55, 0.35, 1.0), 0.42)):
                alpha = alpha * (0.55 if base.UI_LIGHT else 1.0)
                Color(1, 1, 1, alpha)
                self._blobs.append(Rectangle(texture=glow_texture(rgb), pos=(0, 0), size=(10, 10)))
            Color(1, 1, 1, 0.9)
            self._orb_glow = Rectangle(texture=glow_texture(self.acc), pos=(0, 0), size=(10, 10))
            Color(self.acc[0] * 0.3 + 0.7, self.acc[1] * 0.3 + 0.7, self.acc[2] * 0.3 + 0.7, 0.95)
            self._orb_core = Ellipse(pos=(0, 0), size=(10, 10))
            self._ring_c1 = Color(self.acc[0], self.acc[1], self.acc[2], 0.35)
            self._ring1 = Line(circle=(0, 0, 10), width=dp(1))
            self._ring_c2 = Color(self.acc[0], self.acc[1], self.acc[2], 0.18)
            self._ring2 = Line(circle=(0, 0, 10), width=dp(1))
            self._particles = []
            rnd = random.Random(7)
            for _i in range(22):
                Color(*((0.2, 0.4, 0.9, 0.45) if base.UI_LIGHT else (0.75, 0.9, 1.0, 0.55)))
                size = dp(rnd.uniform(5, 13))
                self._particles.append([Rectangle(texture=glow_texture((0.8, 0.92, 1.0)), pos=(0, 0), size=(size, size)),
                                        rnd.random(), rnd.random(), rnd.uniform(0.012, 0.04), rnd.uniform(0, 6.28), size])
            self._dim = (0.1, 0.2, 0.4, 0.2) if base.UI_LIGHT else (1, 1, 1, 0.18)
            self._dot_cols, self._dots = [], []
            for _i in range(0):
                self._dot_cols.append(Color(*self._dim))
                self._dots.append(RoundedRectangle(pos=(0, 0), size=(dp(26), dp(4)), radius=[dp(2)]))
        self.wordmark = make_label(dotted_name(app.assistant_name or "S.A.I"), 34, theme["accent"], True,
                                   size_hint=(1, None), height=dp(52), pos_hint={"center_x": 0.5, "top": 0.765})
        self.add_widget(self.wordmark)
        self.stage = FloatLayout(size_hint=(1, 1))
        self.add_widget(self.stage)
        self.stepbar = StepBar(self.acc, theme["text"], STEP_LABELS.get(app.language, STEP_LABELS["tg"]))
        self.add_widget(self.stepbar)
        self.bind(pos=self._layout, size=self._layout)
        self._layout()
        self._ev = Clock.schedule_interval(self._tick, 1 / 30.0)

    # -- geometry ---------------------------------------------------------------------------
    def _orb_center(self):
        return self.center_x, self.y + self.height * 0.85

    def _layout(self, *_):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._place(0)

    def _place(self, t):
        w, h = self.width, self.height
        base = max(w, h)
        for i, blob in enumerate(self._blobs):
            size = base * (0.95 - 0.12 * i)
            ox = math.sin(t * (0.23 + 0.07 * i) + i * 2.1) * w * 0.18
            oy = math.cos(t * (0.19 + 0.05 * i) + i * 1.3) * h * 0.08
            anchors = ((0.05, 0.92), (0.95, 0.35), (0.25, 0.08))
            cx = self.x + w * anchors[i][0] + ox
            cy = self.y + h * anchors[i][1] + oy
            blob.size = (size, size)
            blob.pos = (cx - size / 2, cy - size / 2)
        cx, cy = self._orb_center()
        pulse = (1.0 + 0.045 * math.sin(t * 1.7)) * (1.0 + 0.14 * self._kick)
        for part in self._particles:
            rect, px, py, speed, phase, psize = part
            yy = (py + t * speed) % 1.0
            rect.pos = (self.x + w * px + math.sin(t * 0.6 + phase) * dp(16), self.y + h * yy)
        r = dp(40) * pulse
        gsize = r * 5.2
        self._orb_glow.size = (gsize, gsize)
        self._orb_glow.pos = (cx - gsize / 2, cy - gsize / 2)
        self._orb_core.size = (r * 2, r * 2)
        self._orb_core.pos = (cx - r, cy - r)
        self._ring1.circle = (cx, cy, r * (1.35 + 0.05 * math.sin(t * 1.1)))
        self._ring2.circle = (cx, cy, r * (1.75 + 0.08 * math.sin(t * 0.8 + 1.0)))
        for i, rect in enumerate(self._dots):
            total = 3 * dp(26) + 2 * dp(8)
            rect.pos = (self.center_x - total / 2 + i * (dp(26) + dp(8)), self.top - dp(26))
            if i <= self.step:
                self._dot_cols[i].rgba = (self.acc[0], self.acc[1], self.acc[2], 0.95)
            else:
                self._dot_cols[i].rgba = self._dim

    def _tick(self, dt):
        if getattr(self.app, "app_paused", False):
            return
        self._t += dt
        self._kick = max(0.0, self._kick - dt * 2.2)
        self._place(self._t)

    def kick(self):
        """The orb answers every key the user types."""
        self._kick = 1.0

    # -- steps ------------------------------------------------------------------------------
    def set_step(self, index):
        self.step = index
        self.stepbar.set_step(index)
        self._place(self._t)

    def set_wordmark(self, name):
        shown = dotted_name(name or "S.A.I")
        self.wordmark.text = shown
        self.wordmark.font_size = dp(34 if len(shown) <= 9 else 24 if len(shown) <= 16 else 17)

    def stepbar_labels(self, code):
        for lab, text in zip(self.stepbar.labels, STEP_LABELS.get(code, STEP_LABELS["tg"])):
            lab.text = text

    def spin(self, on):
        sp = getattr(self, "_spin", None)
        if on and sp is None:
            sp = Spinner(color=self.acc2, size_hint=(None, None), size=(dp(38), dp(38)), pos_hint={"center_x": 0.5, "y": 0.09})
            self.add_widget(sp)
            self._spin = sp
        elif not on and sp is not None:
            if sp.parent is not None:
                sp.parent.remove_widget(sp)
            self._spin = None

    def new_panel(self, height):
        """A fresh frosted card; the previous one fades out."""
        for old in list(self.stage.children):
            Animation(opacity=0, d=0.12).start(old)
            Clock.schedule_once(lambda dt, o=old: self.stage.remove_widget(o) if o.parent else None, 0.14)
        panel = BoxLayout(orientation="vertical", padding=dp(18), spacing=dp(10), size_hint=(0.86, None),
                          height=dp(min(height, max(300, Window.height / dp(1) * 0.70))),
                          pos_hint={"center_x": 0.5, "top": 0.70}, opacity=0)
        frost(panel, 30, self.acc, 0.15, 0.45)
        self.stage.add_widget(panel)
        Animation(opacity=1, size_hint_x=0.92, d=0.3, t="out_cubic").start(panel)
        return panel

    def dismiss(self, *args, **kwargs):
        try:
            self._ev.cancel()
        except Exception:
            pass
        self.app.sheet_closed(self)
        if getattr(self.app, "_ob_screen", None) is self:
            self.app._ob_screen = None
        if self.parent is not None:
            self.parent.remove_widget(self)

    def on_touch_down(self, touch):
        super().on_touch_down(touch)
        return True

    def on_touch_move(self, touch):
        super().on_touch_move(touch)
        return True

    def on_touch_up(self, touch):
        super().on_touch_up(touch)
        return True


class Spinner(Widget):
    """A turning arc. Stops by itself when it is removed from the screen."""

    def __init__(self, color=(0.4, 0.7, 1), **kwargs):
        super().__init__(**kwargs)
        self._angle = 0
        with self.canvas:
            self._c = Color(color[0], color[1], color[2], 0.95)
            self._line = Line(circle=(0, 0, 10, 0, 270), width=dp(2.4), cap="round")
        self._ev = Clock.schedule_interval(self._tick, 1 / 40.0)

    def _tick(self, dt):
        if self.parent is None and self.get_root_window() is None:
            if getattr(self, "_seen", False):
                self._ev.cancel()
                return False
            return True
        self._seen = True
        self._angle = (self._angle + 330 * dt) % 360
        r = min(self.width, self.height) / 2 - dp(3)
        self._line.circle = (self.center_x, self.center_y, max(r, 1), self._angle, self._angle + 260)
        return True


class IndeterminateBar(Widget):
    """A thin bar with a sliding highlight: something is being sent."""

    def __init__(self, color=(0.4, 0.7, 1), **kwargs):
        super().__init__(size_hint_y=None, height=dp(4), **kwargs)
        self._t = 0.0
        with self.canvas:
            Color(color[0], color[1], color[2], 0.22)
            self._track = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(2)])
            Color(color[0], color[1], color[2], 0.95)
            self._seg = RoundedRectangle(pos=self.pos, size=(0, 0), radius=[dp(2)])
        self.bind(pos=self._draw, size=self._draw)
        self._ev = Clock.schedule_interval(self._tick, 1 / 40.0)

    def _tick(self, dt):
        self._t = (self._t + dt * 0.9) % 1.0
        self._draw()
        return True

    def _draw(self, *_):
        self._track.pos, self._track.size = self.pos, self.size
        w = self.width * 0.32
        x = self.x + (self.width + w) * self._t - w
        left, right = max(x, self.x), min(x + w, self.x + self.width)
        self._seg.pos = (left, self.y)
        self._seg.size = (max(right - left, 0), self.height)

    def stop(self):
        self._ev.cancel()


class SkeletonRect(Widget):
    alpha = NumericProperty(0.10)

    def __init__(self, color=(0.4, 0.7, 1), **kwargs):
        super().__init__(**kwargs)
        with self.canvas:
            self._c = Color(color[0], color[1], color[2], self.alpha)
            self._r = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
        self.bind(pos=self._draw, size=self._draw, alpha=self._draw)
        anim = Animation(alpha=0.30, d=0.9, t="in_out_sine") + Animation(alpha=0.08, d=0.9, t="in_out_sine")
        anim.repeat = True
        anim.start(self)

    def _draw(self, *_):
        self._c.a = self.alpha
        self._r.pos, self._r.size = self.pos, self.size


class TransitionCover(FloatLayout):
    """Full-screen cover with the logo, shown while one screen is swapped for the next."""

    def __init__(self, app, **kwargs):
        super().__init__(size_hint=(1, 1), opacity=0, **kwargs)
        theme = THEMES[app.theme_index]
        bg = hex_color(theme["background"])
        with self.canvas.before:
            Color(bg[0] * 0.55, bg[1] * 0.55, bg[2] * 0.55, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda *_: setattr(self._bg, "pos", self.pos), size=lambda *_: setattr(self._bg, "size", self.size))
        from kivy.uix.image import Image as KivyImage
        tex = asset_texture("adaptive_fg.png")
        if tex is not None:
            logo = KivyImage(texture=tex, size_hint=(None, None), size=(dp(190), dp(190)), fit_mode="contain",
                             pos_hint={"center_x": 0.5, "center_y": 0.56})
        else:
            logo = make_label("S.A.I", 40, theme["accent"], True, size_hint=(None, None), width=dp(190), height=dp(80),
                              pos_hint={"center_x": 0.5, "center_y": 0.56})
        pulse = Animation(opacity=0.65, d=0.8, t="in_out_sine") + Animation(opacity=1, d=0.8, t="in_out_sine")
        pulse.repeat = True
        pulse.start(logo)
        self.add_widget(logo)
        self.add_widget(Spinner(color=hex_color(theme["accent"])[:3], size_hint=(None, None), size=(dp(34), dp(34)),
                                pos_hint={"center_x": 0.5, "center_y": 0.38}))

    def on_touch_down(self, touch):
        return True

    def on_touch_move(self, touch):
        return True

    def on_touch_up(self, touch):
        return True


class DotsButton(FrostButton):
    """A round button with three vertical dots (drawn, so it does not depend on a font glyph)."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.after:
            self._dc = Color(1, 1, 1, 0.92)
            self._d = [Ellipse(pos=(0, 0), size=(0, 0)) for _ in range(3)]
        self.bind(pos=self._place, size=self._place)
        self._place()

    def _place(self, *_):
        r = dp(2.6)
        cx, cy = self.center_x, self.center_y
        for i, e in enumerate(self._d):
            e.size = (2 * r, 2 * r)
            e.pos = (cx - r, cy - r + (i - 1) * dp(7.5))


class IconRow(FrostButton):
    """A list row: a drawn icon on the left, the text, and a small chevron on the right (like the settings of a professional app)."""

    def __init__(self, icon="gear", chevron=True, icon_rgba=(1, 1, 1, 0.92), **kwargs):
        super().__init__(**kwargs)
        self._margin = dp(49)
        self._fit_text()
        with self.canvas.after:
            self._ic_col = Color(*icon_rgba)
            self._ic = Rectangle(texture=icon_texture(icon), size=(dp(24), dp(24)))
            self._ch_col = Color(icon_rgba[0], icon_rgba[1], icon_rgba[2], 0.55)
            self._ch = Line(points=[0, 0, 0, 0, 0, 0], width=dp(1.6), cap="round", joint="round") if chevron else None
        self.bind(pos=self._place_icons, size=self._place_icons)
        self._place_icons()
        for delay in (0.05, 0.3, 0.9):
            Clock.schedule_once(self._place_icons, delay)

    def _place_icons(self, *_):
        self._ic.pos = (self.x + dp(14), self.center_y - dp(12))
        if self._ch is not None:
            cx, cy, u = self.right - dp(22), self.center_y, dp(5)
            self._ch.points = [cx - u * 0.6, cy + u, cx + u * 0.6, cy, cx - u * 0.6, cy - u]


class AudioCard(BoxLayout):
    """A sent audio file in the chat: play / pause, name, time, a thin progress line and a 'to text' button."""

    def __init__(self, app, path, tint, text_color, **kwargs):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(60), spacing=dp(8),
                         padding=[dp(8), dp(6), dp(8), dp(6)], **kwargs)
        self.app, self.path, self.frac = app, path, 0.0
        frost(self, 16, tint, 0.14, 0.34)
        self.btn = IconButton(kind="play", tint=tint, alpha=0.34, radius=22, icon_rgba=(1, 1, 1, 0.95), size_hint=(None, None),
                              size=(dp(46), dp(46)), pos_hint={"center_y": 0.5})
        self.btn.bind(on_release=lambda *_: app.audio_toggle(self))
        col = BoxLayout(orientation="vertical", spacing=dp(1))
        name = os.path.basename(path).split("__", 1)[-1]
        self.name = make_label(name, 13, text_color, True, halign="left", shorten=True, shorten_from="right")
        self.name.bind(size=lambda w, sz: setattr(w, "text_size", (sz[0], None)))
        self.time = make_label("0:00", 11, muted(), False, halign="left")
        self.time.bind(size=lambda w, sz: setattr(w, "text_size", (sz[0], None)))
        col.add_widget(self.name)
        col.add_widget(self.time)
        self.to_text = FrostButton(tint=tint, alpha=0.14, radius=14, text=app.t("aud_text"), font_size=dp(12), color=hex_color(THEMES[app.theme_index]["text"]),
                                   halign="center", size_hint=(None, None), size=(dp(64), dp(36)), pos_hint={"center_y": 0.5})
        self.to_text.bind(on_release=lambda *_: app.audio_transcribe(self))
        self.add_widget(self.btn)
        self.add_widget(col)
        self.add_widget(self.to_text)
        with self.canvas.after:
            self._lc = Color(tint[0], tint[1], tint[2], 0.9)
            self._line = Line(points=[0, 0, 0, 0], width=dp(1.6), cap="round")
        self.bind(pos=self._place, size=self._place)

    def _place(self, *_):
        x0, x1, y = self.x + dp(14), self.right - dp(14), self.y + dp(4)
        self._line.points = [x0, y, x0 + max(0.0, (x1 - x0) * self.frac), y] if self.frac > 0 else [0, 0, 0, 0]

    def set_state(self, playing, frac=None, time_text=None):
        self.btn.set_kind("pause" if playing else "play")
        if frac is not None:
            self.frac = max(0.0, min(1.0, frac))
            self._place()
        if time_text is not None:
            self.time.text = time_text


class IconBadge(Widget):
    """A big round badge with a drawn icon (welcome pages)."""

    def __init__(self, kind, tint, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(104), dp(104)))
        super().__init__(**kwargs)
        with self.canvas:
            Color(tint[0], tint[1], tint[2], 0.20)
            self._halo = Ellipse(pos=self.pos, size=self.size)
            Color(tint[0], tint[1], tint[2], 0.34)
            self._disc = Ellipse(pos=self.pos, size=self.size)
            Color(1, 1, 1, 0.96)
            self._ic = Rectangle(texture=icon_texture(kind), pos=self.pos, size=self.size)
        self.bind(pos=self._place, size=self._place)
        self._place()

    def _place(self, *_):
        w, h = self.size
        self._halo.pos, self._halo.size = (self.x - dp(8), self.y - dp(8)), (w + dp(16), h + dp(16))
        self._disc.pos, self._disc.size = self.pos, self.size
        self._ic.size = (w * 0.5, h * 0.5)
        self._ic.pos = (self.x + w * 0.25, self.y + h * 0.25)


class StatusPill(Label):
    """A small rounded message that floats over the screen (for example: no internet)."""

    def __init__(self, text, rgb, **kwargs):
        super().__init__(text=text, font_size=dp(13), color=(1, 1, 1, 1), size_hint=(None, None), **kwargs)
        self.texture_update()
        self.size = (self.texture_size[0] + dp(28), dp(30))
        with self.canvas.before:
            Color(rgb[0], rgb[1], rgb[2], 0.94)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(15)])
        self.bind(pos=lambda *_: setattr(self._bg, "pos", self.pos), size=lambda *_: setattr(self._bg, "size", self.size))


class MediaTile(ButtonBehavior, FloatLayout):
    """A square tile: a picture, a video (with a play mark and length), a file (type + name), an audio file, or the camera button.
    Used in the attach panel (can be selected), above the field before sending, and in the chat after sending."""

    def __init__(self, side, tint=(0.45, 0.65, 1.0), icon=None, label="", **kwargs):
        super().__init__(size_hint=(None, None), size=(side, side), **kwargs)
        self.tint = tint
        self.selected = False
        self._img = None
        self._play = None
        with self.canvas.before:
            Color(tint[0], tint[1], tint[2], 0.16)
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
        with self.canvas.after:
            self._shade_c = Color(0, 0, 0, 0)
            self._shade = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
            self._ring_c = Color(tint[0], tint[1], tint[2], 0)
            self._ring = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(12)), width=dp(2))
            self._dot_c = Color(tint[0], tint[1], tint[2], 0)
            self._dot = Ellipse(pos=self.pos, size=(dp(22), dp(22)))
            self._chk_c = Color(1, 1, 1, 0)
            self._chk = Line(points=[0, 0, 0, 0, 0, 0], width=dp(1.8), cap="round", joint="round")
            self._pl_c = Color(1, 1, 1, 0)
            self._pl = Triangle(points=[0, 0, 0, 0, 0, 0])
            self._pd_c = Color(0, 0, 0, 0)
            self._ic_c = Color(1, 1, 1, 0.92 if icon else 0)
            self._ic = Rectangle(texture=icon_texture(icon) if icon else None, size=(dp(30), dp(30)))
        self._text = None
        if label:
            self.set_text(label)
        self.bind(pos=self._sync, size=self._sync)
        self._sync()

    def set_text(self, text, size=11):
        if self._text is None:
            self._text = make_label(text, size, "#FFFFFF", True, size_hint=(1, None), height=dp(22), pos_hint={"x": 0, "y": 0.02},
                                    shorten=True, shorten_from="right")
            self._text.bind(size=lambda w, sz: setattr(w, "text_size", (sz[0] - dp(8), None)))
            self.add_widget(self._text)
        else:
            self._text.text = text

    def set_center(self, text):
        lab = make_label(text, 15, "#FFFFFF", True, size_hint=(1, None), height=dp(28), pos_hint={"x": 0, "center_y": 0.58})
        self.add_widget(lab)

    def set_image(self, path):
        try:
            from kivy.uix.image import Image as KivyImage
            if self._img is None:
                self._img = KivyImage(source=path, fit_mode="cover", size_hint=(1, 1), pos_hint={"x": 0, "y": 0}, nocache=True)
                self.add_widget(self._img, index=len(self.children))
            else:
                self._img.source = path
            self._ic_c.a = 0
            self._shade_c.a = 0.10
        except Exception:
            pass

    def set_video(self, length=""):
        self._play = True
        self._pl_c.a = 0.95
        if length:
            self.set_text(length)
        self._sync()

    def set_selected(self, on):
        self.selected = bool(on)
        self._ring_c.a = 1 if on else 0
        self._dot_c.a = 1 if on else 0
        self._chk_c.a = 1 if on else 0
        self._shade_c.a = 0.30 if on else (0.10 if self._img is not None else 0)
        self._sync()

    def _sync(self, *_):
        x, y, w, h = self.x, self.y, self.width, self.height
        self._bg.pos, self._bg.size = (x, y), (w, h)
        self._shade.pos, self._shade.size = (x, y), (w, h)
        self._ring.rounded_rectangle = (x, y, w, h, dp(12))
        self._dot.pos = (x + w - dp(27), y + h - dp(27))
        cx, cy = x + w - dp(16), y + h - dp(16)
        self._chk.points = [cx - dp(4.5), cy, cx - dp(1.2), cy - dp(3.4), cx + dp(4.5), cy + dp(3.6)]
        self._ic.pos = (x + (w - dp(30)) / 2.0, y + (h - dp(30)) / 2.0 + (dp(6) if self._text is not None else 0))
        if self._play:
            mx, my, r = x + w / 2.0, y + h / 2.0 + dp(4), dp(11)
            self._pl.points = [mx - r * 0.55, my + r, mx - r * 0.55, my - r, mx + r, my]


class IconButton(FrostButton):
    """A glass button with a drawn icon (retry, share, copy, download, apps ...): no font glyph, so it looks the same everywhere."""

    def __init__(self, kind="retry", icon_rgba=(1, 1, 1, 0.95), **kwargs):
        kwargs.pop("text", None)
        super().__init__(**kwargs)
        self.kind = kind
        with self.canvas.after:
            self._ic = Color(*icon_rgba)
            self._lines = []
        self.bind(pos=self._draw, size=self._draw)
        self._draw()

    def set_kind(self, kind):
        self.kind = kind
        self._draw()

    def _draw(self, *_):
        for item in self._lines:
            try:
                self.canvas.after.remove(item)
            except Exception:
                pass
        self._lines = []
        try:
            cx, cy = self.center_x, self.center_y
            u = min(self.width, self.height) * 0.26
            w = max(dp(1.6), u * 0.16)
            kind = self.kind
            items = []
            if kind == "retry":
                items.append(Line(circle=(cx, cy, u, 40, 340), width=w, cap="round"))
                items.append(Line(points=[cx + u * 0.62, cy + u * 0.95, cx + u * 1.02, cy + u * 0.35, cx + u * 0.28, cy + u * 0.38],
                                  width=w, cap="round", joint="round"))
            elif kind == "share":
                pts = [(cx - u * 0.85, cy), (cx + u * 0.8, cy + u * 0.85), (cx + u * 0.8, cy - u * 0.85)]
                items.append(Line(points=[pts[1][0], pts[1][1], pts[0][0], pts[0][1], pts[2][0], pts[2][1]], width=w, cap="round", joint="round"))
                for px, py in pts:
                    items.append(Ellipse(pos=(px - u * 0.32, py - u * 0.32), size=(u * 0.64, u * 0.64)))
            elif kind == "copy":
                items.append(Line(rounded_rectangle=(cx - u * 0.35, cy - u * 0.2, u * 1.0, u * 1.2, dp(2)), width=w))
                items.append(Line(rounded_rectangle=(cx - u * 0.9, cy - u * 0.9, u * 1.0, u * 1.2, dp(2)), width=w))
            elif kind == "download":
                items.append(Line(points=[cx, cy + u, cx, cy - u * 0.55], width=w, cap="round"))
                items.append(Line(points=[cx - u * 0.6, cy - u * 0.05, cx, cy - u * 0.65, cx + u * 0.6, cy - u * 0.05], width=w, cap="round", joint="round"))
                items.append(Line(points=[cx - u * 0.95, cy - u * 0.95, cx + u * 0.95, cy - u * 0.95], width=w, cap="round"))
            elif kind == "check":
                items.append(Line(points=[cx - u * 0.9, cy, cx - u * 0.25, cy - u * 0.65, cx + u * 0.95, cy + u * 0.7], width=w * 1.2, cap="round", joint="round"))
            elif kind == "cross":
                items.append(Line(points=[cx - u * 0.75, cy - u * 0.75, cx + u * 0.75, cy + u * 0.75], width=w * 1.2, cap="round"))
                items.append(Line(points=[cx - u * 0.75, cy + u * 0.75, cx + u * 0.75, cy - u * 0.75], width=w * 1.2, cap="round"))
            elif kind == "back":
                items.append(Line(points=[cx + u * 0.35, cy + u * 0.9, cx - u * 0.45, cy, cx + u * 0.35, cy - u * 0.9], width=w * 1.2, cap="round", joint="round"))
            elif kind == "down":
                items.append(Line(points=[cx - u * 0.8, cy + u * 0.3, cx, cy - u * 0.5, cx + u * 0.8, cy + u * 0.3], width=w * 1.3, cap="round", joint="round"))
                items.append(Line(points=[cx - u * 0.8, cy - u * 0.9, cx + u * 0.8, cy - u * 0.9], width=w * 1.3, cap="round"))
            elif kind == "trash":
                items.append(Line(points=[cx - u * 0.95, cy + u * 0.55, cx + u * 0.95, cy + u * 0.55], width=w, cap="round"))
                items.append(Line(points=[cx - u * 0.3, cy + u * 0.55, cx - u * 0.3, cy + u * 0.85, cx + u * 0.3, cy + u * 0.85, cx + u * 0.3, cy + u * 0.55], width=w, cap="round", joint="round"))
                items.append(Line(points=[cx - u * 0.7, cy + u * 0.4, cx - u * 0.55, cy - u * 0.9, cx + u * 0.55, cy - u * 0.9, cx + u * 0.7, cy + u * 0.4], width=w, cap="round", joint="round"))
            elif kind == "pause":
                items.append(Line(points=[cx - u * 0.45, cy + u * 0.8, cx - u * 0.45, cy - u * 0.8], width=w * 1.5, cap="round"))
                items.append(Line(points=[cx + u * 0.45, cy + u * 0.8, cx + u * 0.45, cy - u * 0.8], width=w * 1.5, cap="round"))
            elif kind == "play":
                items.append(Triangle(points=[cx - u * 0.55, cy + u * 0.85, cx - u * 0.55, cy - u * 0.85, cx + u * 0.9, cy]))
            elif kind == "apps":
                for gx in (-0.8, 0.1):
                    for gy in (-0.8, 0.1):
                        items.append(Rectangle(pos=(cx + gx * u, cy + gy * u), size=(u * 0.7, u * 0.7)))
            for item in items:
                self.canvas.after.add(item)
            self._lines = items
        except Exception:
            pass


class PillSwitch(Widget):
    """A modern on/off switch: an empty ring with a cross when it is off, a filled coloured pill with a check mark when it is on."""

    _pos_k = NumericProperty(0.0)

    def __init__(self, active=False, on_change=None, tint=(0.4, 0.8, 1.0), **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(56), dp(30)))
        super().__init__(**kwargs)
        self.active = bool(active)
        self.on_change = on_change
        self.tint = tint
        self._pos_k = 1.0 if self.active else 0.0
        self.bind(pos=self._redraw, size=self._redraw)
        self._redraw()

    def set_active(self, value, notify=False):
        value = bool(value)
        if value == self.active:
            return
        self.active = value
        Animation(_pos_k=1.0 if value else 0.0, d=0.16, t="out_quad").start(self)
        if notify and self.on_change:
            self.on_change(value)

    def on__pos_k(self, *_):
        self._redraw()

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            touch.grab(self)
            return True
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            if self.collide_point(*touch.pos):
                self.set_active(not self.active, notify=True)
            return True
        return super().on_touch_up(touch)

    def _redraw(self, *_):
        try:
            self.canvas.clear()
            k = getattr(self, "_pos_k", 0.0)
            x, y, w, h = self.x, self.y, self.width, self.height
            r = h / 2.0
            with self.canvas:
                if k > 0.02:
                    Color(self.tint[0], self.tint[1], self.tint[2], 0.25 + 0.65 * k)
                    RoundedRectangle(pos=(x, y), size=(w, h), radius=[r])
                Color(1, 1, 1, 0.34 - 0.2 * k)
                Line(rounded_rectangle=(x, y, w, h, r), width=dp(1.4))
                kr = r - dp(4)
                kx = x + r + (w - 2 * r) * k
                Color(1, 1, 1, 0.55 + 0.45 * k)
                Ellipse(pos=(kx - kr, y + r - kr), size=(2 * kr, 2 * kr))
                mw = max(dp(1.4), kr * 0.18)
                if k > 0.5:
                    Color(self.tint[0] * 0.5, self.tint[1] * 0.5, self.tint[2] * 0.5, 1)
                    Line(points=[kx - kr * 0.45, y + r, kx - kr * 0.1, y + r - kr * 0.38, kx + kr * 0.5, y + r + kr * 0.4], width=mw, cap="round", joint="round")
                else:
                    Color(0.35, 0.35, 0.4, 1)
                    d = kr * 0.38
                    Line(points=[kx - d, y + r - d, kx + d, y + r + d], width=mw, cap="round")
                    Line(points=[kx - d, y + r + d, kx + d, y + r - d], width=mw, cap="round")
        except Exception:
            pass


SENSITIVE_APP_RE = re.compile(r"bank|wallet|finance|fintech|crypto|binance|paypal|sber|tinkoff|alif|eskhata|amonat|payme|kaspi|korti|money|credit|\bpay\b|\u0431\u0430\u043d\u043a|\u043a\u043e\u0448\u0435\u043b|\u0431\u0430\u043d\u043a", re.I)


class LetterDot(Widget):
    """A round coloured dot with the first letter of an app name."""

    def __init__(self, letter, tint, **kwargs):
        kwargs.setdefault("size_hint", (None, None))
        kwargs.setdefault("size", (dp(38), dp(38)))
        super().__init__(**kwargs)
        self._lab = make_label((letter or "?")[:1].upper(), 16, "#FFFFFF", True, size_hint=(None, None))
        self.add_widget(self._lab)
        self.tint = tint
        self.bind(pos=self._draw, size=self._draw)
        self._draw()

    def _draw(self, *_):
        try:
            self.canvas.before.clear()
            with self.canvas.before:
                Color(self.tint[0], self.tint[1], self.tint[2], 0.45)
                Ellipse(pos=self.pos, size=self.size)
            self._lab.size = self.size
            self._lab.pos = self.pos
        except Exception:
            pass


class AppsPicker(BoxLayout):
    """Search field + 'all on / all off' + a scrolling list of the installed apps, each with an on/off switch."""

    def __init__(self, app, **kwargs):
        kwargs.setdefault("orientation", "vertical")
        kwargs.setdefault("spacing", dp(8))
        super().__init__(**kwargs)
        self.app = app
        theme = THEMES[app.theme_index]
        self.tint = hex_color(theme["accent"])[:3]
        self.apps = sorted(app.installed_apps(), key=lambda a: a[0].lower())
        wrap, self.search = glass_input(app, app.t("apps_search"), "", size=14)
        self.search.bind(text=lambda inst, value: self._fill(value))
        self.add_widget(wrap)
        row = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(40))
        for key, val, kind in (("apps_all_on", True, "check"), ("apps_all_off", False, "cross")):
            b = FrostButton(tint=self.tint, alpha=0.12, radius=14, text=mk(app.t(key)), font_size=dp(13), halign="center",
                            color=hex_color(theme["text"]))
            b.bind(on_release=lambda inst, v=val: self._set_all(v))
            row.add_widget(b)
        self.add_widget(row)
        from kivy.uix.scrollview import ScrollView
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.grid = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        self.grid.bind(minimum_height=self.grid.setter("height"))
        self.scroll.add_widget(self.grid)
        self.add_widget(self.scroll)
        self._switches = {}
        self._fill("")

    def _visible(self, query):
        q = (query or "").strip().lower()
        return [a for a in self.apps if not q or q in a[0].lower()]

    def _fill(self, query):
        app = self.app
        theme = THEMES[app.theme_index]
        self.grid.clear_widgets()
        self._switches = {}
        shown = self._visible(query)
        if not self.apps:
            # the phone hides the list of installed apps from S.A.I (a separate switch on realme / Xiaomi / Oppo phones)
            lab = make_label(app.t("apps_hidden"), 13, theme["text"], False, halign="left", size_hint_y=None, height=dp(120))
            lab.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
            self.grid.add_widget(lab)
            for key, fn in (("apps_open_settings", lambda *_: app.open_app_details()),
                            ("apps_refresh", lambda *_: (setattr(self, "apps", sorted(app.installed_apps(refresh=True), key=lambda a: a[0].lower())),
                                                         self._fill(self.search.text)))):
                b = FrostButton(tint=self.tint, alpha=0.16, radius=14, text=mk(app.t(key)), font_size=dp(14), halign="center",
                                size_hint_y=None, height=dp(46), color=hex_color(theme["text"]))
                b.bind(on_release=fn)
                self.grid.add_widget(b)
            return
        if not shown:
            self.grid.add_widget(make_label(app.t("apps_none"), 13, muted(), False, size_hint_y=None, height=dp(40)))
        for label, pkg in shown:
            row = BoxLayout(orientation="horizontal", spacing=dp(10), size_hint_y=None, height=dp(50), padding=(dp(4), dp(4)))
            row.add_widget(LetterDot(label, self.tint))
            row.add_widget(make_label(label, 14, theme["text"], False, halign="left"))
            sw = PillSwitch(active=app.app_allowed(label, pkg), tint=self.tint,
                            on_change=lambda v, pk=pkg: app.set_app_allowed(pk, v))
            holder = AnchorLayout(size_hint=(None, 1), width=dp(60))
            holder.add_widget(sw)
            row.add_widget(holder)
            self.grid.add_widget(row)
            self._switches[pkg] = sw

    def _set_all(self, value):
        for label, pkg in self._visible(self.search.text):
            self.app.set_app_allowed(pkg, value)
            sw = self._switches.get(pkg)
            if sw is not None:
                sw.set_active(value)


def emoji_cell(ch, size, on_release):
    """A tappable full-colour emoji picture (None when the colour pack or this emoji is missing)."""
    from kivy.uix.behaviors import ButtonBehavior
    from kivy.uix.image import Image as KivyImage
    parts = [v for k, v in split_emoji(ch) if k == "e"]
    tex = emoji_texture(parts[0]) if parts else None
    if tex is None:
        return None

    class Cell(ButtonBehavior, KivyImage):
        pass

    cell = Cell(texture=tex, fit_mode="contain", **size)
    cell.bind(on_release=on_release)
    return cell


def make_zoom_image(path):
    from kivy.uix.scatter import Scatter
    from kivy.uix.image import Image as KivyImage

    class ZoomImage(Scatter):
        def on_touch_down(self, touch):
            if self.collide_point(*touch.pos) and getattr(touch, "is_double_tap", False):
                self.reset()
                return True
            return super().on_touch_down(touch)

        def reset(self):
            self.scale = 1
            self.pos = (0, 0)

        def on_touch_up(self, touch):
            result = super().on_touch_up(touch)
            if self.scale <= 1.02:
                self.reset()
            return result

    zoom = ZoomImage(do_rotation=False, do_translation=True, do_scale=True, scale_min=1.0, scale_max=8.0,
                     auto_bring_to_front=False, size_hint=(None, None))
    zoom.add_widget(KivyImage(source=path, fit_mode="contain", nocache=True, size_hint=(1, 1)))
    zoom.bind(size=lambda inst, sz: [setattr(c, "size", sz) for c in inst.children])
    return zoom


class MediaViewer(FloatLayout):
    """Full-screen picture/file viewer: back, title and a three-dot menu (copy / download)."""

    def __init__(self, app, path, **kwargs):
        super().__init__(size_hint=(1, 1), **kwargs)
        self.app = app
        self.path = path
        self.closing = False
        theme = THEMES[app.theme_index]
        tint = hex_color(theme["accent"])[:3]
        bg = hex_color(theme["background"])
        with self.canvas.before:
            Color(bg[0] * 0.6, bg[1] * 0.6, bg[2] * 0.6, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda *_: setattr(self._bg, "pos", self.pos), size=lambda *_: setattr(self._bg, "size", self.size))
        self.name = os.path.basename(path).split("__", 1)[-1]
        import mimetypes
        self.mime = mimetypes.guess_type(self.name)[0] or "application/octet-stream"
        bar = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(56), padding=(dp(8), dp(6)), spacing=dp(8),
                        pos_hint={"top": 1})
        back = IconButton(kind="back", tint=tint, alpha=0.14, radius=18, icon_rgba=hex_color(theme["text"]),
                          size_hint=(None, 1), width=dp(46))
        back.bind(on_release=lambda *_: self.dismiss())
        bar.add_widget(back)
        bar.add_widget(make_label(self.name, 15, theme["text"], True, halign="left"))
        share_top = IconButton(kind="share", tint=tint, alpha=0.14, radius=18, icon_rgba=hex_color(theme["text"]),
                               size_hint=(None, 1), width=dp(46))
        share_top.bind(on_release=lambda *_: self.app.share_media(self.path))
        bar.add_widget(share_top)
        self.bar = bar
        self.share_top = share_top
        menu = DotsButton(tint=tint, alpha=0.14, radius=18, size_hint=(None, 1), width=dp(46))
        menu.bind(on_release=lambda *_: self.show_menu())
        bar.add_widget(menu)
        self.area = FloatLayout(size_hint=(1, None))
        self.area.bind(size=self._fit_zoom)
        self.add_widget(self.area)
        self.add_widget(bar)
        self.bind(height=lambda *_: setattr(self.area, "height", max(1, self.height - dp(56))))
        self.zoom = None
        try:
            self._fill()
        except Exception:
            save_crash("Viewer failed:\n" + traceback.format_exc())
            self.area.add_widget(make_label(app.t("view_failed"), 15, theme["text"], False))
        self.toast_label = make_label("", 13, theme["text"], True, size_hint=(None, None), width=dp(240), height=dp(38),
                                      pos_hint={"center_x": 0.5, "y": 0.06}, opacity=0)
        frost(self.toast_label, 16, tint, 0.30, 0.5)
        self.add_widget(self.toast_label)

    def _fit_zoom(self, *_):
        if self.zoom is not None and hasattr(self.zoom, "reset"):  # zoom: виджети акс (на адад)
            self.zoom.size = self.area.size
            self.zoom.reset()

    def _fill(self):
        app = self.app
        theme = THEMES[app.theme_index]
        size = os.path.getsize(self.path)
        if self.mime.startswith("image/"):
            self.zoom = make_zoom_image(self.path)
            self.area.add_widget(self.zoom)
            self._fit_zoom()
            return
        if is_text_file(self.name, self.mime):
            with open(self.path, "rb") as handle:
                data = handle.read(30000)
            text = data.decode("utf-8", "replace")
            if size > 30000:
                text += "\n…"
            from kivy.uix.scrollview import ScrollView
            scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False, bar_width=dp(3))
            label = EmojiLabel(text="", font_size=dp(14), color=hex_color(theme["text"]), halign="left", valign="top",
                               size_hint_y=None)
            label.set_plain(text)
            label.bind(width=lambda inst, w: setattr(inst, "text_size", (w - dp(24), None)))
            label.bind(texture_size=lambda inst, ts: setattr(inst, "height", ts[1] + dp(24)))
            scroll.add_widget(label)
            self.area.add_widget(scroll)
            return
        ext = (os.path.splitext(self.name)[1][1:6] or "FILE").upper()
        card = BoxLayout(orientation="vertical", size_hint=(0.8, None), height=dp(190), padding=dp(16), spacing=dp(6),
                         pos_hint={"center_x": 0.5, "center_y": 0.55})
        frost(card, 26, hex_color(theme["accent"])[:3], 0.14, 0.4)
        card.add_widget(make_label(ext, 34, theme["accent"], True))
        card.add_widget(make_label(self.name, 14, theme["text"], True, size_hint_y=None, height=dp(34)))
        card.add_widget(make_label(app.t("view_type") + ": " + self.mime + "   ·   " + app.t("view_size") + ": " + human_size(size),
                                   11, muted(), False, size_hint_y=None, height=dp(34)))
        card.add_widget(make_label(app.t("view_nopreview"), 11, muted(), False, size_hint_y=None, height=dp(22)))
        self.area.add_widget(card)

    def show_menu(self):
        app = self.app
        theme = THEMES[app.theme_index]
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        sheet = GlassSheet(app, app.t("view_actions"), body, anchor="menu", height=236)

        def act(fn):
            def run(*_):
                sheet.dismiss()
                fn()
            return run

        tint = hex_color(theme["accent"])[:3]
        for kind, key, fn in (("share", "view_share", lambda: app.share_media(self.path)),
                              ("copy", "view_copy", lambda: app.copy_media(self.path)),
                              ("download", "view_download", lambda: app.save_media(self.path))):
            row = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(52))
            row.add_widget(IconButton(kind=kind, tint=tint, alpha=0.16, radius=16, icon_rgba=hex_color(theme["text"]),
                                      size_hint=(None, 1), width=dp(52)))
            app.frost_row(row, app.t(key), False, act(fn), height=52)
            body.add_widget(row)
        sheet.open()

    def toast(self, text):
        self.toast_label.text = text
        self.toast_label.width = min(Window.width - dp(24), max(dp(160), len(text) * dp(9) + dp(32)))
        Animation.cancel_all(self.toast_label)
        anim = Animation(opacity=1, d=0.15) + Animation(opacity=1, d=1.8) + Animation(opacity=0, d=0.3)
        anim.start(self.toast_label)

    def open(self):
        Window.add_widget(self)
        self.app.sheet_opened(self)

    def dismiss(self, *args, **kwargs):
        if self.closing:
            return
        self.closing = True
        self.app.sheet_closed(self)
        if self.parent is not None:
            self.parent.remove_widget(self)


CODE_EXT = {"python": "py", "py": "py", "javascript": "js", "js": "js", "typescript": "ts", "ts": "ts", "html": "html", "css": "css",
            "json": "json", "java": "java", "kotlin": "kt", "c": "c", "cpp": "cpp", "c++": "cpp", "csharp": "cs", "cs": "cs", "go": "go",
            "rust": "rs", "php": "php", "ruby": "rb", "swift": "swift", "sql": "sql", "bash": "sh", "sh": "sh", "shell": "sh",
            "xml": "xml", "yaml": "yml", "yml": "yml", "markdown": "md", "md": "md", "kivy": "kv", "kv": "kv", "dart": "dart", "r": "r",
            "lua": "lua", "powershell": "ps1", "bat": "bat", "csv": "csv", "ini": "ini", "toml": "toml", "txt": "txt", "text": "txt"}


def export_block(app, kind, payload, lang):
    """Turns a code box into a file with the right extension, a table into a .csv (opens in Excel / Sheets); returns its path."""
    import csv
    import io
    folder = os.path.join(app.user_data_dir, "exports")
    os.makedirs(folder, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    if kind == "table":
        path = os.path.join(folder, "table_" + stamp + ".csv")
        buf = io.StringIO()
        writer = csv.writer(buf)
        for row in payload:
            writer.writerow([str(c).replace("\n", " ") for c in row])
        with open(path, "wb") as handle:
            handle.write(b"\xef\xbb\xbf" + buf.getvalue().encode("utf-8"))        # BOM: Excel reads Tajik/Russian letters correctly
        return path
    ext = CODE_EXT.get((lang or "").strip().lower(), "txt")
    path = os.path.join(folder, "code_" + stamp + "." + ext)
    with open(path, "wb") as handle:
        handle.write(str(payload).encode("utf-8"))
    return path


class BlockViewer(MediaViewer):
    """A code box or a table on its own full screen: three-dot menu with download (choose where), copy, share."""

    def __init__(self, app, kind, payload, lang="", **kwargs):
        self.kind = kind
        self.payload = payload
        self.lang = lang
        path = export_block(app, kind, payload, lang)
        super().__init__(app, path, **kwargs)
        try:
            self.bar.remove_widget(self.share_top)          # share lives inside the three-dot menu here
        except Exception:
            pass

    def _fill(self):
        if not isinstance(getattr(self, "zf", None), (int, float)):  # масштаб (адад) ҷудо аз self.zoom-и виджет
            self.zf = 1.0
        self._build_content()

    def _on_zoom(self, factor):
        self.zf = max(0.6, min(3.0, self.zf * factor))
        old = getattr(self, "_scroll", None)
        pos = (old.scroll_x, old.scroll_y) if old is not None else (0, 1)
        self.area.clear_widgets()
        self._build_content()
        sc = getattr(self, "_scroll", None)
        if sc is not None:
            sc.scroll_x, sc.scroll_y = pos

    def _build_content(self):
        app = self.app
        theme = THEMES[app.theme_index]
        z = self.zf
        if self.kind == "table":
            block = TableBlock(app, self.payload, full=True, zoom=z, on_zoom=self._on_zoom, pos_hint={"x": 0, "y": 0})
            self._scroll = block.scroll
            self.area.add_widget(block)
            return
        lines = str(self.payload).replace("\t", "    ").split("\n")
        label = Label(text="\n".join(lines), font_size=dp(14) * z, color=hex_color(theme["text"]), halign="left", valign="top",
                      size_hint=(None, None), markup=False, padding=(dp(14), dp(10)))
        label.text_size = (None, None)
        label.texture_update()
        label.size = (label.texture_size[0] + dp(28), label.texture_size[1] + dp(20))
        scroll = PinchScroll(on_zoom=self._on_zoom, target=label, do_scroll_x=True, do_scroll_y=True, bar_width=dp(4),
                             size_hint=(1, 1), scroll_distance=dp(6), scroll_timeout=120, scroll_type=["bars", "content"])
        scroll.add_widget(label)
        self._scroll = scroll
        self.area.add_widget(scroll)

    def show_menu(self):
        app = self.app
        theme = THEMES[app.theme_index]
        tint = hex_color(theme["accent"])[:3]
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        html_ok = self.kind == "code" and is_html_doc(self.payload, self.lang)
        sheet = GlassSheet(app, app.t("view_actions"), body, anchor="menu", height=300 + (56 if html_ok else 0))

        def act(fn):
            def run(*_):
                sheet.dismiss()
                Clock.schedule_once(lambda dt: fn(), 0.15)
            return run
        is_table = self.kind == "table"
        extra = [("play", "art_run", lambda: app.open_artifact(self.payload))] if html_ok else []
        for kind, key, fn in extra + [("download", "view_download", (lambda: self._table_file(app.save_as)) if is_table else (lambda: app.save_as(self.path))),
                              ("apps", "lib_save", lambda: self._to_library()),
                              ("copy", "view_copy", lambda: self._copy()),
                              ("share", "view_share", (lambda: self._table_file(app.share_media)) if is_table else (lambda: app.share_media(self.path)))]:
            row = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(52))
            row.add_widget(IconButton(kind=kind, tint=tint, alpha=0.16, radius=16, icon_rgba=hex_color(theme["text"]),
                                      size_hint=(None, 1), width=dp(52)))
            app.frost_row(row, app.t(key), False, act(fn), height=52)
            body.add_widget(row)
        sheet.open()

    def _xlsx_path(self):
        """Blocking: the table as a coloured .xlsx made by the server (None when it cannot be made)."""
        import ssl
        try:
            try:
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except Exception:
                ctx = None
            rows = [[str(c) for c in r] for r in self.payload]
            body = json.dumps({"rows": rows, "title": "S.A.I"}, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(SERVER_BASE + "/export/xlsx", data=body, method="POST",
                                         headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.app.server_token})
            with urllib.request.urlopen(req, timeout=40, context=ctx) as response:
                raw = response.read(20 * 1024 * 1024)
            if raw[:2] != b"PK":
                return None
            path = os.path.join(self.app.user_data_dir, "exports", "table_" + time.strftime("%Y%m%d_%H%M%S") + ".xlsx")
            with open(path, "wb") as handle:
                handle.write(raw)
            return path
        except Exception:
            save_crash("XLSX export failed:\n" + traceback.format_exc())
            return None

    def _table_file(self, then):
        """Tables go out as .xlsx (colours, widths, filter); without the server the .csv is used."""
        def job():
            path = self._xlsx_path()
            Clock.schedule_once(lambda dt: then(path or self.path), 0)
        self.toast(self.app.t("xlsx_making"))
        threading.Thread(target=job, daemon=True).start()

    def _to_library(self):
        try:
            kind = "table" if self.kind == "table" else ("code" if (self.lang or "").strip() else "text")
            self.app.library_add(kind, self.payload, self.lang)
            self.toast(self.app.t("lib_saved"))
        except Exception:
            save_crash("Library save failed:\n" + traceback.format_exc())

    def _copy(self):
        try:
            from kivy.core.clipboard import Clipboard
            if self.kind == "table":
                text = "\n".join("\t".join(str(c) for c in row) for row in self.payload)     # pastes into Sheets/Excel as cells
            else:
                text = str(self.payload)
            Clipboard.copy(text)
            self.toast(self.app.t("code_copied"))
        except Exception:
            save_crash("Block copy failed:\n" + traceback.format_exc())


def human_size(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0


def glass_input(app, hint, text="", password=False, center=False, size=15):
    theme = THEMES[app.theme_index]
    wrap = BoxLayout(size_hint_y=None, height=dp(50), padding=(dp(14), 0))
    frost(wrap, 16, (1, 1, 1), 0.08, 0.28)
    ti = TextInput(text=text, hint_text=hint, password=password, multiline=False,
                   background_normal="", background_active="", background_color=(0, 0, 0, 0),
                   foreground_color=hex_color(theme["text"]), hint_text_color=(1, 1, 1, 0.38),
                   cursor_color=hex_color(theme["accent"]), font_size=dp(size),
                   padding=[0, dp(14.5), 0, 0], write_tab=False, input_type="null")
    if center:
        ti.halign = "center"
    wrap.add_widget(ti)
    return wrap, ti


EMOJI_OVERLAY = True     # coloured pictures over the field's text; the plain (single-colour) glyphs underneath are blanked


class EmojiInput(TextInput):
    """Text field that paints typed emoji as full-colour pictures (the same ones the chat shows).
    The text itself is untouched; the pictures are drawn over the plain glyphs. If anything about the
    geometry cannot be read, nothing is drawn and the plain glyphs stay visible."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._emoji_ev = None
        for prop in ("text", "pos", "size", "scroll_x", "scroll_y", "font_size", "padding"):
            self.bind(**{prop: self._emoji_later})

    def get_text(self):
        return self.text

    def clear_native(self):
        pass

    def insert_text(self, substring, from_undo=False):
        """Capital letter at the start of the text and after . ! ? (the keyboard does not do it for this field)."""
        try:
            if (not from_undo and substring and substring[0].isalpha() and substring[0].islower()
                    and not self.password):
                before = self.text[:self.cursor_index()]
                if before == "" or before.endswith("\n") or re.search(r"[.!?\u2026]\s+$", before):
                    substring = substring[0].upper() + substring[1:]
        except Exception:
            pass
        return super().insert_text(substring, from_undo=from_undo)

    def _blank_one(self):
        """Blank that takes the place of one emoji: ordinary spaces, as wide as the picture drawn over them."""
        key = round(float(self.font_size), 1)
        if getattr(self, "_blank_key", None) != key:
            try:
                sw = float(self._label_cached.get_extents(" ")[0]) or self.font_size * 0.3
            except Exception:
                sw = self.font_size * 0.3
            self._blank_n = max(1, int(round(self.font_size * 1.1 / max(1.0, sw))))
            self._blank_key = key
        return " " * self._blank_n

    def _blank_emoji(self, text):
        if EMOJI_OVERLAY and emoji_pack()[0] and any(ord(ch) >= 0x203C for ch in text):
            blank = self._blank_one()
            return "".join(blank if k == "e" else v for k, v in split_emoji(text))
        return text

    def _get_text_width(self, text, tab_width, _label_cached):
        try:
            text = self._blank_emoji(text)
        except Exception:
            pass
        return super()._get_text_width(text, tab_width, _label_cached)

    def _create_line_label(self, text, hint=False):
        """Draw the plain glyph of every emoji as blank space: only the coloured picture is visible."""
        try:
            text = self._blank_emoji(text)
        except Exception:
            pass
        return super()._create_line_label(text, hint)

    def _emoji_later(self, *_):
        if self._emoji_ev is not None:
            self._emoji_ev.cancel()
        self._emoji_ev = Clock.schedule_once(self._emoji_draw, 0.04)

    def _emoji_draw(self, *_):
        self.canvas.after.clear()
        try:
            if not EMOJI_OVERLAY or not self.text or not emoji_pack()[0]:
                return
            label = self._label_cached
            line_h = self.line_height + self.line_spacing
            left = self.x + self.padding[0] - self.scroll_x
            top = self.top - self.padding[1] + self.scroll_y
            side = self.font_size * 1.1
            with self.canvas.after:
                Color(1, 1, 1, 1)
                for row, line in enumerate(self._lines):
                    if not any(ord(ch) >= 0x203C for ch in line) and not any(ch in "#*0123456789" for ch in line):
                        continue
                    before = ""
                    bottom = top - (row + 1) * line_h
                    for kind, value in split_emoji(line):
                        if kind == "t":
                            before += value
                            continue
                        tex = emoji_texture(value)
                        blank = self._blank_one()               # what is really drawn in the field for this emoji
                        start = label.get_extents(before)[0] if before else 0
                        width = label.get_extents(blank)[0]
                        before += blank
                        if tex is None:
                            continue
                        cx = left + start + width / 2.0
                        cy = bottom + line_h / 2.0
                        if cy < self.y or cy > self.top:        # scrolled out of sight
                            continue
                        Rectangle(texture=tex, pos=(cx - side / 2.0, cy - side / 2.0), size=(side, side))
        except Exception:
            self.canvas.after.clear()


try:
    from android.runnable import run_on_ui_thread
except Exception:                                   # not on a phone
    def run_on_ui_thread(func):
        return func


try:
    from jnius import PythonJavaClass, java_method

    class _NativeTextWatcher(PythonJavaClass):
        __javainterfaces__ = ["android/text/TextWatcher"]
        __javacontext__ = "app"

        def __init__(self, callback):
            super().__init__()
            self.callback = callback

        @java_method("(Ljava/lang/CharSequence;III)V")
        def beforeTextChanged(self, s, start, count, after):
            pass

        @java_method("(Ljava/lang/CharSequence;III)V")
        def onTextChanged(self, s, start, before, count):
            pass

        @java_method("(Landroid/text/Editable;)V")
        def afterTextChanged(self, editable):
            try:
                self.callback(str(editable.toString()))
            except Exception:
                pass
except Exception:
    _NativeTextWatcher = None


def _NATIVE_HIDERS():
    """Screens that draw over the main window: the native field must be hidden under them."""
    from kivy.uix.modalview import ModalView
    return (LiveOverlay, GlassSheet, MediaViewer, TransitionCover, AuroraScreen, ModalView, PinPad)


def _argb(rgba):
    r, g, b = [int(max(0, min(1, v)) * 255) for v in rgba[:3]]
    a = int(max(0, min(1, rgba[3] if len(rgba) > 3 else 1.0)) * 255)
    value = (a << 24) | (r << 16) | (g << 8) | b
    return value - (1 << 32) if value >= (1 << 31) else value


class NativeInput(EmojiInput):
    """The real Android EditText placed over this (then invisible) Kivy field: the keyboard's own capital letters,
    word suggestions and full-colour emoji work, and the text cannot be garbled by the keyboard's composing buffer.
    Everything else in the app keeps using this object as before (text, insert_text, do_backspace, focus).
    If the native field cannot be made, the ordinary Kivy field stays visible."""

    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self._edit = None
        self._watcher = None
        self._native_ready = False
        self._from_native = False
        self._seq = 0
        self._geo = None
        self._tick_ev = None
        try:
            from kivy.utils import platform as kv_platform
            old = getattr(app, "_native_input", None)
            if old is not None and old is not self:
                old.destroy()
            app._native_input = self
            if NATIVE_INPUT and kv_platform == "android" and _NativeTextWatcher is not None:
                self._ui_create(float(self.font_size), _argb(self.foreground_color),
                                _argb(self.hint_text_color), [int(v) for v in self.padding], str(self.hint_text), str(self.text))
                self._tick_ev = Clock.schedule_interval(self._tick, 0.12)
                self.bind(text=self._on_kivy_text)
        except Exception:
            save_crash("Native input not started:\n" + traceback.format_exc())

    # ----- UI thread -----
    @run_on_ui_thread
    def _ui_create(self, size_px, color, hint_color, padding, hint, text):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            EditText = autoclass("android.widget.EditText")
            Params = autoclass("android.widget.FrameLayout$LayoutParams")
            edit = EditText(activity)
            edit.setBackgroundColor(0)
            edit.setTextSize(0, float(size_px))
            edit.setTextColor(color)
            edit.setHintTextColor(hint_color)
            edit.setHint(hint)
            edit.setPadding(padding[0], padding[1], padding[2], padding[3])
            edit.setGravity(8388627)                                   # start | centre vertically
            edit.setInputType(1 | 0x4000 | 0x8000 | 0x20000)           # text, capital at sentence start, suggestions, multi-line
            edit.setImeOptions(0x10000000 | 0x2000000)                 # no full-screen keyboard in landscape
            edit.setMaxLines(5)
            edit.setHorizontallyScrolling(False)
            edit.setVisibility(4)
            if text:
                edit.setText(text)
            self._watcher = _NativeTextWatcher(self._native_changed)
            edit.addTextChangedListener(self._watcher)
            activity.addContentView(edit, Params(10, 10))
            self._edit = edit
            Clock.schedule_once(self._became_native, 0)
        except Exception:
            self._edit = None
            save_crash("Native EditText failed:\n" + traceback.format_exc())

    @run_on_ui_thread
    def _ui_geo(self, x, y, w, h, visible):
        edit = self._edit
        if edit is None:
            return
        try:
            params = edit.getLayoutParams()
            params.width = int(w)
            params.height = int(h)
            edit.setLayoutParams(params)
            edit.setX(float(x))
            edit.setY(float(y))
            if visible:
                edit.setVisibility(0)
            else:
                if edit.hasFocus():
                    edit.clearFocus()
                edit.setVisibility(4)
        except Exception:
            save_crash("Native EditText layout failed:\n" + traceback.format_exc())

    @run_on_ui_thread
    def _ui_text(self, text):
        edit = self._edit
        if edit is None:
            return
        try:
            if str(edit.getText().toString()) != text:
                edit.setText(text)
                edit.setSelection(len(text))
        except Exception:
            pass

    @run_on_ui_thread
    def _ui_focus(self, on):
        edit = self._edit
        if edit is None:
            return
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            imm = activity.getSystemService("input_method")
            if on:
                edit.requestFocus()
                imm.showSoftInput(edit, 0)
            else:
                imm.hideSoftInputFromWindow(edit.getWindowToken(), 0)
                edit.clearFocus()
        except Exception:
            pass

    @run_on_ui_thread
    def _ui_insert(self, substring):
        edit = self._edit
        if edit is None:
            return
        try:
            editable = edit.getText()
            start, end = edit.getSelectionStart(), edit.getSelectionEnd()
            if start < 0:
                start = end = editable.length()
            editable.replace(min(start, end), max(start, end), substring)
        except Exception:
            pass

    @run_on_ui_thread
    def _ui_backspace(self):
        edit = self._edit
        if edit is None:
            return
        try:
            from jnius import autoclass
            KeyEvent = autoclass("android.view.KeyEvent")
            edit.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_DEL))
            edit.dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_UP, KeyEvent.KEYCODE_DEL))
        except Exception:
            pass

    @run_on_ui_thread
    def _ui_destroy(self):
        edit, self._edit = self._edit, None
        if edit is None:
            return
        try:
            parent = edit.getParent()
            if parent is not None:
                parent.removeView(edit)
        except Exception:
            pass

    # ----- Kivy thread -----
    def _became_native(self, *_):
        if self._edit is None:
            return
        self._native_ready = True
        self.opacity = 0                     # the Kivy field stays only as the object the app talks to
        self.disabled = True
        try:
            Window.softinput_mode = ""       # the system moves the native field above the keyboard itself
        except Exception:
            pass

    def _native_changed(self, value):
        seq = self._seq
        Clock.schedule_once(lambda dt: self._from_native_set(value, seq), 0)

    def _from_native_set(self, value, seq):
        if seq != self._seq:                 # the app changed the text after this keystroke (for example cleared it after sending)
            return
        self._from_native = True
        try:
            if value != self.text:
                self.text = value
        finally:
            self._from_native = False

    def _on_kivy_text(self, inst, value):
        if self._from_native or self._edit is None:
            return
        self._seq += 1
        self._ui_text(value)

    def get_text(self):
        edit = self._edit
        if edit is not None and self._native_ready:
            try:
                return str(edit.getText().toString())
            except Exception:
                pass
        return self.text

    def clear_native(self):
        if self._edit is not None:
            self._seq += 1
            self._ui_text("")

    def insert_text(self, substring, from_undo=False):
        if self._edit is not None and self._native_ready:
            self._ui_insert(substring)
            return
        return super().insert_text(substring, from_undo=from_undo)

    def do_backspace(self, from_undo=False, mode="bkspc"):
        if self._edit is not None and self._native_ready:
            self._ui_backspace()
            return
        return super().do_backspace(from_undo=from_undo, mode=mode)

    def on_focus(self, instance, value, *largs):
        if self._edit is not None and self._native_ready:
            self._ui_focus(bool(value))
            return
        return super().on_focus(instance, value, *largs)

    def _tick(self, dt):
        if self._edit is None:
            return True
        try:
            app = self.app
            visible = bool(self._native_ready and self.parent is not None and self.get_root_window() is not None
                           and not getattr(app, "app_paused", False)
                           and not any(isinstance(c, _NATIVE_HIDERS()) for c in Window.children))
            wx, wy = self.to_window(self.x, self.y)
            geo = (int(wx), int(Window.height - (wy + self.height)), int(self.width), int(self.height), visible)
            if geo != self._geo:
                self._geo = geo
                self._ui_geo(*geo)
        except Exception:
            pass
        return True

    def destroy(self):
        try:
            if self._tick_ev is not None:
                self._tick_ev.cancel()
            self._ui_destroy()
        except Exception:
            pass


class PinPad(FloatLayout):
    """A full-screen number pad. mode: 'unlock' (open the app), 'check' (confirm the current PIN), 'set' (new PIN + repeat)."""

    def __init__(self, app, mode="unlock", on_done=None, on_cancel=None, **kwargs):
        super().__init__(size_hint=(1, 1), **kwargs)
        self.app = app
        self.mode = mode
        self.on_done = on_done
        self.on_cancel = on_cancel
        self.entry = ""
        self.first = None
        self.busy_until = 0
        theme = THEMES[app.theme_index]
        self.theme = theme
        bg = hex_color(theme["background"])
        with self.canvas.before:
            Color(bg[0] * 0.6, bg[1] * 0.6, bg[2] * 0.6, 1)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda *_: setattr(self._bg, "pos", self.pos), size=lambda *_: setattr(self._bg, "size", self.size))
        col = BoxLayout(orientation="vertical", spacing=dp(10), size_hint=(None, None), width=dp(300), height=dp(560),
                        pos_hint={"center_x": 0.5, "center_y": 0.5})
        self.title = make_label("", 20, theme["text"], True, size_hint_y=None, height=dp(34))
        self.dots = make_label("", 28, theme["text"], False, size_hint_y=None, height=dp(48))
        self.note = make_label("", 13, danger_color(), False, size_hint_y=None, height=dp(40))
        self.note.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
        col.add_widget(self.title)
        col.add_widget(self.dots)
        col.add_widget(self.note)
        grid = GridLayout(cols=3, spacing=dp(10), size_hint_y=None, height=dp(300))
        accent = hex_color(theme["accent"])[:3]
        for key in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "<", "0", "ok"):
            b = FrostButton(tint=accent, alpha=0.14, radius=30, font_size=dp(24), halign="center", color=hex_color(theme["text"]),
                            text={"<": "\u2039", "ok": "OK"}.get(key, key))
            b.bind(on_release=lambda inst, k=key: self._key(k))
            grid.add_widget(b)
        self._grid = grid
        col.add_widget(grid)
        row = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        self.extra = FrostButton(tint=accent, alpha=0.06, radius=16, font_size=dp(13), halign="center", color=hex_color(theme["text"]),
                                 text="")
        self.extra.bind(on_release=lambda *_: self._extra())
        row.add_widget(self.extra)
        col.add_widget(row)
        self.add_widget(col)
        self._set_texts()
        Clock.schedule_interval(self._tick, 0.5)

    def _set_texts(self):
        t = self.app.t
        if self.mode == "set":
            self.title.text = t("pin_new") if self.first is None else t("pin_repeat")
            self.extra.text = mk(t("pin_cancel"))
        elif self.mode == "check":
            self.title.text = t("pin_enter")
            self.extra.text = mk(t("pin_cancel"))
        else:
            self.title.text = t("pin_enter")
            self.extra.text = mk(t("pin_forgot"))
        self._paint()

    def _paint(self):
        want = self.app.pin_length() if self.mode != "set" else 6
        filled = len(self.entry)
        self.dots.text = " ".join("\u25cf" if i < filled else "\u25cb" for i in range(max(want, filled)))

    def _tick(self, dt):
        wait = self.busy_until - time.time()
        if wait > 0:
            self.note.text = self.app.t("pin_wait").format(n=int(wait) + 1)
        elif self.note.text.startswith(self.app.t("pin_wait").split("{")[0]):
            self.note.text = ""
        return True

    def close(self):
        try:
            Clock.unschedule(self._tick)
        except Exception:
            pass
        try:
            Window.remove_widget(self)
        except Exception:
            pass

    def _key(self, k):
        if time.time() < self.busy_until:
            return
        if k == "<":
            self.entry = self.entry[:-1]
            self._paint()
            return
        if k == "ok":
            if self.mode == "set" and len(self.entry) >= 4:
                self._submit()
            return
        if len(self.entry) >= 6:
            return
        self.entry += k
        self._paint()
        if self.mode != "set" and len(self.entry) == self.app.pin_length():
            Clock.schedule_once(lambda dt: self._submit(), 0.08)

    def _extra(self):
        if self.mode == "unlock":
            self.app.pin_forgot()
        elif self.on_cancel:
            self.close()
            self.on_cancel()

    def _wrong(self):
        self.entry = ""
        self._paint()
        wait = self.app.pin_register_fail()
        self.note.text = self.app.t("pin_wrong")
        if wait:
            self.busy_until = time.time() + wait
        try:
            Animation.cancel_all(self.dots)
            x = self.dots.x
            (Animation(x=x - dp(14), d=0.05) + Animation(x=x + dp(14), d=0.08) + Animation(x=x, d=0.05)).start(self.dots)
        except Exception:
            pass

    def _submit(self):
        pin = self.entry
        if self.mode == "set":
            if self.first is None:
                self.first = pin
                self.entry = ""
                self.note.text = ""
                self._set_texts()
                return
            if pin != self.first:
                self.first = None
                self.entry = ""
                self.note.text = self.app.t("pin_mismatch")
                self._set_texts()
                return
            self.close()
            if self.on_done:
                self.on_done(pin)
            return
        if self.app.pin_verify(pin):
            self.close()
            if self.on_done:
                self.on_done()
        else:
            self._wrong()
