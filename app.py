"""App core, settings, account, PIN and onboarding (part of JarvisApp: CoreMixin).

Part of S.A.I (main.py was split into 10 files; see README).
"""

import json
import math
import os
import re
import threading
import time
import traceback
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from kivy.animation import Animation
from kivy.base import ExceptionManager
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivy.storage.jsonstore import JsonStore
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform as kv_platform
import base
from base import APP_VERSION, CRASH_FILE, ChatStore, GLASS_ERRORS, JarvisExceptionHandler, LibraryStore, NATIVE_INPUT, ProfileStore, SERVER_BASE, THEMES, _ACTIVE_THEME, apply_mode, clean_md, crash_dirs, danger_color, dotted_name, get_service, hex_color, muted, ok_color, open_url, pin_hash, profile_person, read_last_crash, save_crash, visible_chars
from chat import BASE_WORDS, OLD_NAME_RE, copy_java_stream
from orb import AnimatedCore
from texts import TEXTS
from ui import AppsPicker, AuroraScreen, AvatarCircle, CodeBlock, EmojiInput, EmojiLabel, FlatIconButton, FrostButton, GlassButton, GlassDialog, GlassSheet, Hair, IconBadge, IconButton, IconRow, ListPicker, MONTHS, MediaViewer, NativeInput, PillSwitch, PinPad, SENSITIVE_APP_RE, SendWaveButton, StatusPill, TableBlock, TransitionCover, frost, glass_input, glass_style, make_label, mk, set_label_text
from voice import MEDIA_RE, RETRY_MARK, SpeechRecognizer, SpeechSynthesizer, VOICES, VOICE_LABELS, VOICE_PROFILE_IDS, parse_blocks, strip_media





class CoreMixin(object):
    """Methods of JarvisApp: App core, settings, account, PIN and onboarding."""

    def build(self):
        self.title = "S.A.I"
        ExceptionManager.add_handler(JarvisExceptionHandler())
        self.startup_error = None
        self._last_err = None
        self._err_count = 0
        self.store = JsonStore(os.path.join(self.user_data_dir, "jarvis_settings.json"))
        self.profile = ProfileStore(os.path.join(self.user_data_dir, "user_profile.json"))
        self.library = LibraryStore(os.path.join(self.user_data_dir, "library.json"))
        self.profile.on_save = self._profile_changed
        self._profile_quiet = False
        self.language = "tg"
        self.theme_index = 0
        self.voice_profile = "JARVIS Classic"
        self.voice_engine = "fish"                 # "fish" (Fish Audio via the server) or "classic" (Edge / own Tajik voice)
        self.fish_voice = ""                       # chosen voice id from the library ("" = the server's default voice)
        self.fish_voice_name = ""
        self.fish_voice_desc = ""                  # тавсифи овоз аз китобхона (барои оҳанги суханронии AI)
        self.my_voice_id = ""                      # the user's own cloned voice (private, made from their recording)
        self.voice_emotion = True                  # the answer may carry [sad] [laughing] ... for the voice
        self.ui_mode = "dark"
        self.speak_enabled = True
        self.server_token = ""
        self.assistant_name = "S.A.I"
        self.username = ""
        self.onboarded = False
        self.profile_done = False
        self._delivery = {}
        self._delivery_labels = {}
        self._delivery_bars = {}
        self._skeleton = None
        self._retry = None
        self._busy = False
        self._busy_ev = None
        self._busy_safety = None
        self.tajik_tts_url = ""
        self.last_response = ""
        self.animation_paused = False
        self.orb_state = "idle"
        self._orb_event = None
        self.load_settings()
        self.title = self.assistant_name
        self.account_service = get_service(self.user_data_dir)
        self.speech = SpeechRecognizer(self)
        self.tts = SpeechSynthesizer()
        Clock.schedule_once(lambda dt: self.tts.warm_up(), 1.5)   # start the phone voice engine early
        try:
            from android import activity
            activity.bind(on_activity_result=self.on_activity_result)
        except Exception:
            pass
        self._attachment_pending = False
        self.tts_fallback_noted = False
        self.tts_error_noted = False
        self.open_popups = set()
        self.app_paused = False
        self.live_mode = False
        self._live_fail = 0
        self._live_ready_at = None
        self._stream_active = False
        self._mic_timeout = None
        self.notice = None
        self.chat_placeholder = False
        try:
            self.chats = ChatStore(os.path.join(self.user_data_dir, "jarvis_chats.json"))
        except Exception:
            save_crash("ChatStore failed:\n" + traceback.format_exc())
            self.chats = ChatStore(None)
        try:
            Window.softinput_mode = "below_target"
        except Exception:
            pass

        Window.clearcolor = hex_color(THEMES[self.theme_index]["background"])
        self.root_layout = FloatLayout()
        with self.root_layout.canvas.before:
            self.bg_color = Color(*hex_color(THEMES[self.theme_index]["background"]))
            self.bg_rect = Rectangle(pos=self.root_layout.pos, size=self.root_layout.size)
            self.grad_color = Color(1, 1, 1, 1)
            self.grad_rect = Rectangle(texture=self.make_gradient(THEMES[self.theme_index]),
                                       pos=self.root_layout.pos, size=(0, 0))
        self.root_layout.bind(pos=self.update_background, size=self.update_background)
        try:
            self.build_interface()
        except Exception:
            err = traceback.format_exc()
            save_crash(err)
            self.startup_error = err
            self.theme_index = 0
            try:
                self.save_settings()
                self.update_colors()
                self.build_interface()
            except Exception:
                self.root_layout.clear_widgets()
                self.root_layout.add_widget(make_label(err[-1500:], 10, "#FF8080"))
        return self.root_layout

    def make_gradient(self, theme=None):
        # Match the glow to each theme's actual orb engine, not one generic blue.
        # The glow rises from the bottom and fades smoothly toward the top.
        theme = theme or THEMES[self.theme_index]
        engine_colors = {
            "AURA ORB": (0.24, 0.18, 0.82),       # blue-violet aura
            "PARTICLE CORE": (0.08, 0.58, 0.68),   # cyan/teal particles
            "GLASS ORB": (0.10, 0.36, 0.82),       # deep blue glass glow
        }
        rgb = engine_colors.get(theme.get("name"), hex_color(theme["accent"])[:3])
        rows = 96
        data = bytearray()
        for i in range(rows):
            t = i / (rows - 1.0)  # bottom -> top
            strength = (1.0 - t) ** 1.65 * (0.40 if base.UI_LIGHT else 1.0)
            r = int(max(0, min(255, rgb[0] * 255 * strength)))
            g = int(max(0, min(255, rgb[1] * 255 * strength)))
            b = int(max(0, min(255, rgb[2] * 255 * strength)))
            a = int(220 * strength)
            data.extend((r, g, b, a))
        tex = Texture.create(size=(1, rows), colorfmt="rgba")
        tex.blit_buffer(bytes(data), colorfmt="rgba", bufferfmt="ubyte")
        tex.mag_filter = "linear"
        tex.min_filter = "linear"
        return tex

    def update_background(self, *_):
        self.bg_rect.pos = self.root_layout.pos
        self.bg_rect.size = self.root_layout.size
        self.grad_rect.pos = self.root_layout.pos
        self.grad_rect.size = (self.root_layout.width, self.root_layout.height * 0.44)

    def person_name(self):
        """How the user is addressed: first and last name from his profile; the account login is only a technical id."""
        first, last = profile_person([f["text"] for f in self.profile.facts])
        return (first + " " + last).strip()

    def brand(self, text):
        """The user chose the assistant's name: it replaces JARVIS (any spelling, also Cyrillic) in every text,
        in old chats and AI replies too. File paths, URLs and media markers are left alone."""
        name = getattr(self, "assistant_name", "") or "S.A.I"
        text = str(text)
        if not OLD_NAME_RE.search(text):
            return text
        return OLD_NAME_RE.sub(lambda m: name, text)

    def t(self, key):
        return self.brand(TEXTS.get(self.language, TEXTS["tg"]).get(key, key))

    def load_settings(self):
        if self.store.exists("settings"):
            data = self.store.get("settings")
            self.language = data.get("language", "tg")
            self.theme_index = int(data.get("theme_v2", 0)) % len(THEMES)
            self.voice_profile = data.get("voice_profile", "JARVIS Classic")
            if self.voice_profile not in VOICES:
                self.voice_profile = "JARVIS Classic"
            self.voice_engine = "classic" if data.get("voice_engine", "fish") == "classic" else "fish"
            self.fish_voice = str(data.get("fish_voice", ""))
            self.fish_voice_name = str(data.get("fish_voice_name", ""))
            self.fish_voice_desc = str(data.get("fish_voice_desc", ""))[:200]
            self.my_voice_id = str(data.get("my_voice_id", ""))
            self.voice_emotion = bool(data.get("voice_emotion", True))
            # Enable speech by default after the voice update, while preserving
            # the user's choice on later launches via the versioned preference.
            self.speak_enabled = bool(data.get("speak_v2", True))
            self.server_token = str(data.get("server_token", ""))
            self.tajik_tts_url = str(data.get("tajik_tts_url", ""))
            self.assistant_name = str(data.get("assistant_name", "S.A.I")) or "S.A.I"
            self.username = str(data.get("username", ""))
            self.ui_mode = str(data.get("ui_mode", "dark"))
            if self.ui_mode not in ("auto", "dark", "light"):
                self.ui_mode = "auto"
            self.onboarded = bool(data.get("onboarded", False))
            self.profile_done = bool(data.get("profile_done", self.onboarded))   # existing users are not asked again
            if not self.onboarded:
                self.server_token = ""      # an old shared token is no longer used
        if self.language not in ("tg", "ru", "en"):
            self.language = "tg"
        self.apply_ui_mode()

    def system_is_dark(self):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            return (activity.getResources().getConfiguration().uiMode & 0x30) == 0x20
        except Exception:
            return True

    def apply_ui_mode(self):
        light = self.ui_mode == "light" or (self.ui_mode == "auto" and not self.system_is_dark())
        apply_mode(light)

    def choose_mode(self, mode, popup):
        self.ui_mode = mode
        self.save_settings()
        popup.dismiss()
        self.apply_ui_mode()
        self.update_colors()
        Clock.schedule_once(lambda dt: self.build_interface(), 0.2)

    def update_colors(self):
        theme = THEMES[self.theme_index]
        Window.clearcolor = hex_color(theme["background"])
        self.bg_color.rgba = hex_color(theme["background"])
        self.grad_color.rgba = (1, 1, 1, 1)
        self.grad_rect.texture = self.make_gradient(theme)

    def make_button(self, text, callback, color=None, height=44):
        theme = THEMES[self.theme_index]
        accent = color or theme["accent"]
        btn = FrostButton(tint=hex_color(accent)[:3], alpha=0.40, edge=0.55, radius=20,
                          text="[b]" + mk(text) + "[/b]", size_hint_y=None, height=dp(height), font_size=dp(14),
                          halign="center", color=(1, 1, 1, 1) if base.UI_LIGHT else hex_color(theme["text"]))
        btn.bind(on_release=callback)
        return btn

    def build_interface(self):
        self.root_layout.clear_widgets()
        _ACTIVE_THEME[0] = self.theme_index
        theme = THEMES[self.theme_index]
        tint = hex_color(theme["accent"])[:3]
        main = BoxLayout(orientation="vertical", padding=[dp(4), dp(8), dp(4), 0], spacing=dp(5))        # small gaps like in messengers
        self.root_layout.add_widget(main)

        header = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(48), spacing=dp(8))
        shown = dotted_name(getattr(self, "assistant_name", "") or "S.A.I")
        title = make_label(shown, 21 if len(shown) <= 14 else 15, theme["accent"], True, halign="left")
        menu_btn = FlatIconButton(icon_kind="dots", icon_rgba=hex_color(theme["text"]), fill=0.10,
                                  size_hint_x=None, width=dp(48))
        menu_btn.bind(on_release=self.show_menu)
        header.add_widget(title)
        header.add_widget(menu_btn)
        main.add_widget(header)

        self.status_label = make_label(self.t("ready"), 12, theme["accent"], True,
                                       size_hint_y=None, height=dp(25))
        main.add_widget(self.status_label)

        # Keep the animated engine visible, but reserve most of the screen for
        # the conversation so long AI replies can be read like a normal chat.
        self.visual_area = BoxLayout(orientation="vertical", spacing=dp(8),
                                     size_hint_y=None,
                                     height=min(dp(330), max(dp(205), Window.height * 0.33)))
        main.add_widget(self.visual_area)
        self.build_theme_layout()

        chat_panel = BoxLayout(orientation="vertical", padding=[dp(10), dp(10), dp(10), 0],
                               spacing=dp(4), size_hint_y=1)
        self.response_title = make_label(self.chat_title(), 10, theme["accent"], True,
                                         size_hint_y=None, height=dp(18))
        self.chat_scroll = ScrollView(do_scroll_x=False)
        self.chat_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.chat_box.bind(minimum_height=self.chat_box.setter("height"))
        self.chat_scroll.add_widget(self.chat_box)
        # A narrow background-colored overlay creates a real visual fade at
        # the viewport edges. Because it is drawn above the ScrollView content,
        # it affects every part of a message frame that crosses the edge, while
        # content away from the edge and the command row remain untouched.
        self._init_chat_fade_overlay(theme)
        self.chat_scroll.bind(scroll_y=self.update_chat_fades,
                              pos=self.update_chat_fades,
                              size=self.update_chat_fades)
        chat_panel.add_widget(self.response_title)
        chat_panel.add_widget(self.chat_scroll)
        main.add_widget(chat_panel)
        self.render_chat()

        row_min = max(dp(54), min(dp(62), Window.height * 0.07))       # taller on bigger phones: room under the hint text
        command_row = BoxLayout(orientation="horizontal", spacing=dp(7),
                                size_hint_y=None, height=row_min)
        with command_row.canvas.before:          # the chat shows through the bar: a soft backing keeps the text readable
            Color(*hex_color(theme["background"])[:3], 0.90)
            _cb = RoundedRectangle(pos=command_row.pos, size=command_row.size, radius=[dp(26)])
        command_row.bind(pos=lambda w, v: setattr(_cb, "pos", v), size=lambda w, v: setattr(_cb, "size", v))
        glass_style(command_row, tint, dp(26), fill=0.025, sheen=0.025, border=0.10)
        self.command_input = (NativeInput if NATIVE_INPUT else EmojiInput)(
            *([self] if NATIVE_INPUT else []), hint_text=self.t("input"), multiline=True, size_hint_x=1,
            font_size=dp(16), foreground_color=hex_color(theme["text"]),
            hint_text_color=(*hex_color(theme["accent"])[:3], 0.52),
            cursor_color=hex_color(theme["accent"]),
            background_normal="", background_active="",
            background_color=(0, 0, 0, 0),
            padding=[dp(8), max(dp(12), (row_min - dp(24)) / 2), dp(4), max(dp(12), (row_min - dp(24)) / 2)],
            input_type="text", keyboard_suggestions=True,
        )
        # Enter starts a new paragraph (multiline); a message is sent only with the send button.
        self.command_input.bind(text=self.on_text_change)

        def fit_input_height(*_):
            # the input row grows with the text (up to ~5 lines) and shrinks back after sending
            try:
                need = self.command_input.minimum_height + dp(6)
                command_row.height = max(row_min, min(dp(140), need))
            except Exception:
                pass

        self.command_input.bind(minimum_height=fit_input_height)
        self.attach_btn = Button(text="+", font_size=dp(28), size_hint_x=None, width=dp(36),
                                 background_normal="", background_color=(0, 0, 0, 0),
                                 color=hex_color(theme["accent"]))
        self.attach_btn.bind(on_release=self.toggle_attach_panel)
        self.stop_speech_btn = IconButton(kind="cross", tint=tint, alpha=0.14, radius=14, icon_rgba=hex_color(theme["text"]),
                                          size_hint_x=None, width=dp(40))
        self.stop_speech_btn.bind(on_release=self.stop_speaking)
        self.stop_speech_btn.opacity = 0
        self.stop_speech_btn.disabled = True
        Clock.schedule_interval(self._sync_stop_btn, 0.4)
        self.action_btn = SendWaveButton(tint_rgb=tint, icon_rgba=hex_color(theme["text"]),
                                       size_hint_x=None, width=dp(52))
        self.action_btn.bind(on_release=self.on_action)
        def pinned(button):
            # the side buttons keep their size and stay at the bottom edge when the field grows to several lines
            button.size_hint_y = None
            button.height = dp(52)
            holder = AnchorLayout(anchor_x="center", anchor_y="bottom", size_hint_x=None, width=button.width)
            holder.add_widget(button)
            return holder

        command_row.add_widget(pinned(self.attach_btn))
        command_row.add_widget(self.command_input)
        command_row.add_widget(pinned(self.stop_speech_btn))
        command_row.add_widget(pinned(self.action_btn))
        self.send_strip = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=0, opacity=0,
                                    padding=(dp(12), dp(2)))
        self._send_state = "idle"          # the strip is placed in the chat, right under the user's message
        self.attach_strip = BoxLayout(orientation="horizontal", spacing=dp(10), size_hint_y=None, height=0,
                                      padding=(dp(10), dp(6), dp(8), dp(6)), opacity=0)
        frost(self.attach_strip, 20, tint, 0.10, 0.30)
        self.sugg_strip = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=0, opacity=0,
                                    padding=(dp(6), 0))
        # The bar with the field floats at the bottom edge over the chat: messages run down to the end of the screen
        # and can be scrolled up above the bar (the chat keeps a free space under the last message).
        bottom = BoxLayout(orientation="vertical", size_hint=(1, None), pos_hint={"x": 0, "y": 0},
                           padding=[dp(4), 0, dp(4), dp(2)], spacing=dp(4))
        bottom.bind(minimum_height=bottom.setter("height"))
        bottom.add_widget(self.attach_strip)
        bottom.add_widget(self.sugg_strip)
        self.attach_panel = BoxLayout(orientation="vertical", size_hint_y=None, height=0, opacity=0,
                                      padding=[dp(10), dp(8), dp(10), dp(8)], spacing=dp(6))
        with self.attach_panel.canvas.before:
            Color(*hex_color(theme["background"])[:3], 0.94)
            _pb = RoundedRectangle(pos=self.attach_panel.pos, size=self.attach_panel.size, radius=[dp(22)])
        self.attach_panel.bind(pos=lambda w, v: setattr(_pb, "pos", v), size=lambda w, v: setattr(_pb, "size", v))
        frost(self.attach_panel, 22, tint, 0.10, 0.34)
        self._attach_open = False
        bottom.add_widget(self.attach_panel)
        bottom.add_widget(command_row)
        footer = make_label(self.t("online") + "  \u2022  " + THEMES[self.theme_index]["name"],
                            9, (*hex_color(theme["text"])[:3], 0.7), False,
                            size_hint_y=None, height=dp(13))
        bottom.add_widget(footer)
        self.footer_label = footer
        self.root_layout.add_widget(bottom)
        self._build_scroll_down_button(theme, tint, bottom)
        self.chat_box.padding = [0, 0, 0, dp(10)]
        bottom.bind(height=lambda w, h: setattr(self.chat_box, "padding", [0, 0, 0, h + dp(10)]))
        self._refresh_attach_strip()
        self._sync_action_mode()

    def _build_scroll_down_button(self, theme, tint, bottom):
        # Тугмаи «ба поён»: вақте чатро ба боло кашидед, бо як зарба ба паёми охирин меравад.
        # Вақте лозим нест, тугма аз экран бардошта мешавад (на disabled: FrostButton онро тира мекунад).
        btn = IconButton(kind="down", tint=tint, alpha=0.50, radius=22, icon_rgba=hex_color(theme["text"]),
                         size_hint=(None, None), size=(dp(46), dp(46)))
        btn.opacity = 0
        state = {"shown": False}

        def place(*_):
            # always at the right edge, just above the command bar; the icon is redrawn at the new place
            btn.x = self.root_layout.width - btn.width - dp(14)
            btn.y = bottom.height + dp(14)
            btn._draw()
        place()
        bottom.bind(height=place)
        self.root_layout.bind(width=place)

        def refresh(*_):
            try:
                scroll = self.chat_scroll
                away = max(0.0, self.chat_box.height - scroll.height) * scroll.scroll_y
                show = away > dp(140)
            except Exception:
                show = False
            if show == state["shown"]:
                return
            state["shown"] = show
            Animation.cancel_all(btn, "opacity")
            if show:
                if btn.parent is None:
                    self.root_layout.add_widget(btn)
                place()
                Animation(opacity=1.0, d=0.18).start(btn)
            else:
                anim = Animation(opacity=0.0, d=0.18)

                def done(*_a):
                    if not state["shown"] and btn.parent is not None:
                        btn.parent.remove_widget(btn)
                anim.bind(on_complete=done)
                anim.start(btn)

        def go_down(*_):
            Animation.cancel_all(self.chat_scroll, "scroll_y")
            anim = Animation(scroll_y=0, d=0.3, t="out_quad")
            anim.bind(on_complete=lambda *a: self.update_chat_fades())
            anim.start(self.chat_scroll)

        btn.bind(on_release=go_down)
        self.chat_scroll.bind(scroll_y=refresh, size=refresh)
        self.chat_box.bind(height=refresh)
        self._scroll_down_btn = btn
        Clock.schedule_once(refresh, 0.3)

    def hide_intro(self):
        """After the first command: the greeting under the orb fades and slides away, and the chat grows up to the orb."""
        if getattr(self, "_intro_hidden", False) or not hasattr(self, "visual_area"):
            return
        self._intro_hidden = True
        labels = [k for k in self.visual_area.children if getattr(k, "size_hint_y", 1) is None and not isinstance(k, AnimatedCore)]
        if not labels:
            return
        h0 = [k.height for k in labels]
        total = float(sum(h0))
        start_h = self.visual_area.height
        spacing = self.visual_area.spacing
        t0 = time.monotonic()
        duration = 1.4

        def step(dt):
            p = min(1.0, (time.monotonic() - t0) / duration)
            e = 0.5 - 0.5 * math.cos(math.pi * p)
            for k, h in zip(labels, h0):
                k.height = max(0.0, h * (1 - e))
                k.opacity = max(0.0, 1 - e * 1.6)
            self.visual_area.height = start_h - total * e
            if p >= 1.0:
                for k in labels:
                    if k.parent is not None:
                        k.parent.remove_widget(k)
                self.visual_area.height = start_h - total - spacing * len(labels)
                self._visual_compact_h = self.visual_area.height
                return False
            return True

        Clock.schedule_interval(step, 1 / 60.0)

    def build_theme_layout(self):
        self.visual_area.clear_widgets()
        theme = THEMES[self.theme_index]
        index = self.theme_index
        if getattr(self, "_intro_hidden", False):
            core_hint = (1.5, 1.6, 1.7)[min(index, 2)]
            self.visual_area.add_widget(AnimatedCore(index, size_hint_y=core_hint))
            self.visual_area.height = getattr(self, "_visual_compact_h", self.visual_area.height)
            return
        if index == 0:
            self.visual_area.add_widget(Widget(size_hint_y=0.05))
            self.visual_area.add_widget(AnimatedCore(index, size_hint_y=1.5))
            self.visual_area.add_widget(make_label(self.t("orb_hello"), 14, muted(),
                                                   False, size_hint_y=None, height=dp(28)))
            self.visual_area.add_widget(make_label(self.t("orb_ask"), 26, theme["text"], True,
                                                   size_hint_y=None, height=dp(90)))
        elif index == 1:
            self.visual_area.add_widget(AnimatedCore(index, size_hint_y=1.6))
            self.visual_area.add_widget(make_label(self.t("orb_hello"), 12, muted(),
                                                   False, size_hint_y=None, height=dp(24)))
            self.visual_area.add_widget(make_label(self.t("p_ask"), 24, theme["text"], True,
                                                   size_hint_y=None, height=dp(48)))
            self.visual_area.add_widget(make_label(self.t("p_ready"), 10, muted(),
                                                   False, size_hint_y=None, height=dp(30)))
        else:
            self.visual_area.add_widget(AnimatedCore(index, size_hint_y=1.7))
            self.visual_area.add_widget(make_label(self.t("orb_hello"), 12, muted(),
                                                   False, size_hint_y=None, height=dp(24)))
            self.visual_area.add_widget(make_label(self.t("p_ask"), 24, theme["text"], True,
                                                   size_hint_y=None, height=dp(48)))

    def _build_rich(self, bubble, text, theme, accent):
        """An answer with code or tables: text, code boxes, tables and pictures one under another, in the order written."""
        for block in parse_blocks(text):
            try:
                self._build_rich_block(bubble, block, theme, accent)
            except Exception:
                save_crash("Rich block failed:\n" + traceback.format_exc())
                raw = block[-1] if isinstance(block[-1], str) else "\n".join(" | ".join(r) for r in block[-1])
                lab = Label(text=str(raw), font_size=dp(13), color=hex_color(theme["text"]), halign="left", valign="top", size_hint_y=None)
                lab.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
                lab.bind(texture_size=lambda inst, ts: setattr(inst, "height", ts[1]))
                bubble.add_widget(lab)

    def _build_rich_block(self, bubble, block, theme, accent):
        if True:
            kind = block[0]
            if kind == "text":
                lab = EmojiLabel(text="", font_size=dp(15), color=hex_color(theme["text"]), halign="left", valign="top", size_hint_y=None)
                lab.set_plain(clean_md(block[1]))
                lab.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
                lab.bind(texture_size=lambda inst, ts: setattr(inst, "height", ts[1]))
                bubble.add_widget(lab)
            elif kind == "code":
                bubble.add_widget(CodeBlock(self, block[2], block[1]))
            elif kind == "table":
                bubble.add_widget(TableBlock(self, block[1]))
            elif kind in ("img", "file") and os.path.isfile(block[1]):
                path_m = block[1]
                if kind == "img":
                    from kivy.uix.image import Image as KivyImage
                    from kivy.uix.behaviors import ButtonBehavior

                    class TapImage(ButtonBehavior, KivyImage):
                        pass

                    thumb = TapImage(source=path_m, size_hint_y=None, height=dp(230), fit_mode="contain", nocache=True)
                    thumb.bind(on_release=lambda inst, pth=path_m: self.open_media(pth))
                    bubble.add_widget(thumb)
                else:
                    open_btn = GlassButton(text=os.path.basename(path_m).split("__", 1)[-1], tint=accent, active=False, radius=10,
                                           size_hint_y=None, height=dp(40), font_size=dp(13), color=hex_color(theme["text"]))
                    open_btn.bind(on_release=lambda btn, pth=path_m: self.open_media(pth))
                    bubble.add_widget(open_btn)
                save_btn = GlassButton(text=self.t("save_btn"), tint=accent, active=False, radius=10, font_size=dp(13),
                                       size_hint_y=None, height=dp(34), color=hex_color(theme["text"]))
                save_btn.bind(on_release=lambda btn, pth=path_m: self.save_media(pth))
                bubble.add_widget(save_btn)

    # ---------------------------------------------------------------- chats saved in the account
    def _json_call(self, method, path, obj=None, timeout=40):
        """Quiet JSON request to the server (background sync must not fill the error log when the phone is offline)."""
        import ssl
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = None
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8") if obj is not None else None
        headers = {"Authorization": "Bearer " + self.server_token}
        if body is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(SERVER_BASE + path, data=body, method=method, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def _chat_for_sync(chat):
        messages = []
        for m in chat.get("messages", [])[-600:]:
            text = MEDIA_RE.sub("[акс/файл]", str(m.get("text", ""))).replace(RETRY_MARK, "").strip()
            if text:
                messages.append({"role": m.get("role", "user"), "text": text[:8000], "time": str(m.get("time", ""))[:32]})
        return {"id": chat["id"], "title": str(chat.get("title", ""))[:120], "created": str(chat.get("created", ""))[:32],
                "updated": str(chat.get("updated", ""))[:32], "messages": messages}

    def _sync_snapshot(self):
        """(payload chats with their signatures, ids to delete) – taken on the Kivy thread."""
        dirty = []
        for chat in self.chats.chats:
            sig = ChatStore.signature(chat)
            if chat.get("messages") and self.chats.synced.get(chat["id"]) != sig:
                dirty.append((self._chat_for_sync(chat), sig))
        return dirty, list(self.chats.deleted)

    def _sync_send(self, dirty, deleted):
        """Runs in a worker thread. Returns the (id, signature) pairs saved and the ids deleted."""
        done, gone = [], []
        for i in range(0, len(dirty), 20):
            part = dirty[i:i + 20]
            self._json_call("POST", "/chats/upsert", {"chats": [c for c, _ in part]}, timeout=60)
            done.extend((c["id"], sig) for c, sig in part)
        if deleted:
            self._json_call("POST", "/chats/delete", {"ids": deleted[:200]}, timeout=30)
            gone = deleted[:200]
        return done, gone

    def _sync_applied(self, done, gone):
        for chat_id, sig in done:
            self.chats.synced[chat_id] = sig
        self.chats.deleted = [x for x in self.chats.deleted if x not in gone]
        self.chats.save()

    def _profile_payload(self):
        p = self.profile
        return json.dumps({"facts": p.facts[-80:], "note": p.note, "note_time": p.note_time, "note_count": p.note_count,
                           "profile_done": bool(self.profile_done)}, ensure_ascii=False)

    def _profile_changed(self):
        """The profile changed on this phone: a few seconds later it is saved in the account (name, birth date, 'about me')."""
        if getattr(self, "_profile_quiet", False) or not getattr(self, "server_token", "").strip():
            return
        ev = getattr(self, "_profile_push_ev", None)
        if ev is not None:
            try:
                ev.cancel()
            except Exception:
                pass
        self._profile_push_ev = Clock.schedule_once(lambda dt: self._profile_push(), 3.0)

    def _profile_push(self):
        payload = self._profile_payload()

        def job():
            try:
                self._json_call("POST", "/profile", {"data": payload}, timeout=40)
            except Exception:
                pass                                   # offline: it is sent at the next change or start
        threading.Thread(target=job, daemon=True).start()

    def _apply_remote_profile(self, raw):
        """Takes the profile stored in the account; returns True when it had a name (so the questions are not asked again)."""
        try:
            data = json.loads(raw) if raw else {}
        except Exception:
            return False
        facts = [f for f in data.get("facts", []) if isinstance(f, dict) and f.get("text")]
        if not facts and not data.get("note"):
            return False
        self._profile_quiet = True
        try:
            self.profile.facts = facts[-80:]
            self.profile.note = str(data.get("note", ""))
            self.profile.note_time = str(data.get("note_time", ""))
            self.profile.note_count = int(data.get("note_count", 0) or 0)
            self.profile.save()
        finally:
            self._profile_quiet = False
        first, _ = profile_person([f["text"] for f in facts])
        if first or data.get("profile_done"):
            self.profile_done = True
            self.save_settings()
        return bool(first)

    def sync_profile(self):
        """At start: a phone without a local profile gets it from the account; a profile only on the phone goes to the account."""
        def job():
            try:
                result = self._json_call("GET", "/profile", None, timeout=40)
                raw = str(result.get("data", ""))
            except Exception:
                return

            def apply(dt):
                if raw and not self.profile.facts:
                    self._apply_remote_profile(raw)
                elif not raw and self.profile.facts:
                    self._profile_push()
            Clock.schedule_once(apply, 0)
        threading.Thread(target=job, daemon=True).start()

    def refresh_session(self):
        """At every start the sign-in token is exchanged for a fresh one, so an active user is not asked to sign in again."""
        def job():
            try:
                result = self._json_call("POST", "/auth/refresh", {}, timeout=30)
                token = str(result.get("access_token", ""))
            except urllib.error.HTTPError as exc:
                if exc.code in (401, 403):
                    Clock.schedule_once(lambda dt: self._session_expired(), 0)
                return
            except Exception:
                return                         # offline or the server is waking up: try again at the next start
            if token:
                def apply(dt):
                    self.server_token = token
                    self.save_settings()
                Clock.schedule_once(apply, 0)
        threading.Thread(target=job, daemon=True).start()

    def chat_sync_tick(self, dt=None):
        if not self.server_token.strip() or getattr(self, "_sync_busy", False) or not getattr(self, "_chats_pulled", False):
            return
        dirty, deleted = self._sync_snapshot()
        if not dirty and not deleted:
            return
        self._sync_busy = True

        def job():
            try:
                done, gone = self._sync_send(dirty, deleted)
                Clock.schedule_once(lambda d: self._sync_applied(done, gone), 0)
            except Exception:
                pass                                   # offline or server asleep: the next tick tries again
            finally:
                self._sync_busy = False

        threading.Thread(target=job, daemon=True).start()

    def _peek_crash(self):
        """The last error text without removing it (the error log stays for the next look)."""
        try:
            for d in crash_dirs():
                for name in (CRASH_FILE, CRASH_FILE + ".old"):
                    path = os.path.join(d, name)
                    if os.path.exists(path):
                        with open(path, "r", encoding="utf-8") as handle:
                            return handle.read()
        except Exception:
            pass
        return ""

    def _copy_text(self, text):
        try:
            from kivy.core.clipboard import Clipboard
            Clipboard.copy(text)
            self.show_response(self.t("diag_copied"))
        except Exception:
            pass

    def _net_ok(self):
        if kv_platform != "android":
            return True
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            manager = activity.getSystemService("connectivity")
            info = manager.getActiveNetworkInfo()
            return info is not None and bool(info.isConnected())
        except Exception:
            return True

    def _net_tick(self, dt):
        """Floating 'No internet' pill; when the network is back a short 'Back online' and the server is woken up."""
        ok = self._net_ok()
        prev = getattr(self, "_net_prev", True)
        if ok == prev:
            return
        self._net_prev = ok
        old = getattr(self, "_net_pillw", None)
        if old is not None and old.parent is not None:
            Window.remove_widget(old)
        pill = StatusPill(self.t("net_on" if ok else "net_off"), (0.12, 0.62, 0.36) if ok else (0.80, 0.22, 0.26))
        pill.pos = ((Window.width - pill.width) / 2, Window.height - dp(112))
        Window.add_widget(pill)
        self._net_pillw = pill
        if ok:
            self._wake_server()
            Clock.schedule_once(lambda d: Window.remove_widget(pill) if pill.parent is not None else None, 2.2)

    # ---- what the assistant has set (alarms, timers), kept in a file so it survives a restart
    def _made_path(self):
        return os.path.join(self.user_data_dir, "made_things.json")

    def _made_load(self):
        try:
            with open(self._made_path(), "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except Exception:
            data = []
        now, keep = time.time(), []
        for d in data if isinstance(data, list) else []:
            try:
                if d.get("k") == "timer" and float(d.get("end", 0)) < now:
                    continue
                if d.get("k") == "alarm" and now - float(d.get("t", 0)) > 26 * 3600:
                    continue
                keep.append(d)
            except Exception:
                continue
        return keep

    def _made_save(self, items):
        try:
            with open(self._made_path(), "w", encoding="utf-8") as handle:
                json.dump(items[-20:], handle)
        except Exception:
            pass

    def _made_add(self, item):
        items = self._made_load()
        items.append(item)
        self._made_save(items)

    def _perm_ok(self, permission):
        """True when the permission is already given; otherwise the system dialog is shown and False is returned."""
        try:
            from android.permissions import check_permission, request_permissions
            if check_permission(permission):
                return True
            request_permissions([permission])
            return False
        except Exception:
            return True

    def apps_master(self):
        return bool(self._apps_cfg()["master"])

    def app_allowed(self, label, pkg):
        """An app the user switched on; an app he never touched is on unless it looks like a bank / payment app."""
        allow = self._apps_cfg()["allow"]
        if pkg in allow:
            return allow[pkg]
        return not (SENSITIVE_APP_RE.search(str(label)) or SENSITIVE_APP_RE.search(str(pkg)))

    def set_app_allowed(self, pkg, value):
        self._apps_cfg()["allow"][str(pkg)] = bool(value)
        self._apps_cfg_save()

    def allowed_app_labels(self):
        if not self.apps_master():
            return []
        return [a[0] for a in self.installed_apps() if self.app_allowed(a[0], a[1])]

    def _offer_enable_app(self, label, pkg):
        """The user asked for an app that is switched off: one tap turns it on."""
        try:
            theme = THEMES[self.theme_index]
            body = BoxLayout(orientation="vertical", spacing=dp(8))
            sheet = GlassSheet(self, self.t("sec_apps"), body, anchor="menu", height=210)
            body.add_widget(make_label(self.t("app_blocked").format(a=label), 14, theme["text"], False, size_hint_y=None, height=dp(70)))

            def enable(*_):
                self.set_app_allowed(pkg, True)
                if not self.apps_master():
                    self.set_apps_master(True)
                sheet.dismiss()
            self.frost_row(body, self.t("app_enable"), True, enable, 52, center=True)
            sheet.open()
        except Exception:
            save_crash("Enable offer failed:\n" + traceback.format_exc())

    def cover_transition(self, action, hold=1.3):
        """Logo cover over the whole screen; the next screen is built underneath and the cover leaves calmly."""
        cover = TransitionCover(self)
        Window.add_widget(cover)

        def leave(dt):
            anim = Animation(opacity=0, d=0.5, t="in_out_sine")
            anim.bind(on_complete=lambda *a: cover.parent.remove_widget(cover) if cover.parent else None)
            anim.start(cover)

        def covered(*_):
            try:
                action()
            except Exception:
                save_crash("Transition action failed:\n" + traceback.format_exc())
            if cover.parent is not None:          # keep the cover above anything the action added to the window
                Window.remove_widget(cover)
                Window.add_widget(cover)
            Clock.schedule_once(leave, hold)

        anim = Animation(opacity=1, d=0.22)
        anim.bind(on_complete=covered)
        anim.start(cover)

    def _pulse_start(self):
        label = getattr(self, "status_label", None)
        if label is None:
            return
        Animation.cancel_all(label, "opacity")
        anim = Animation(opacity=0.35, d=0.75, t="in_out_sine") + Animation(opacity=1, d=0.75, t="in_out_sine")
        anim.repeat = True
        anim.start(label)

    def _pulse_stop(self):
        label = getattr(self, "status_label", None)
        if label is not None:
            Animation.cancel_all(label, "opacity")
            label.opacity = 1

    def _chips_hide(self):
        row = getattr(self, "_chips_row", None)
        if row is not None and row.parent is not None:
            row.parent.remove_widget(row)
        self._chips_row = None

    def _chips_show(self, answer):
        """Small quick actions under a long answer: shorter, simpler, translate, keep."""
        try:
            theme = THEMES[self.theme_index]
            tint = hex_color(theme["accent"])[:3]
            inner = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint=(None, 1), padding=(dp(4), 0))
            inner.bind(minimum_width=inner.setter("width"))
            for key, action in (("chip_short", lambda: self._chip_ask("p_short")), ("chip_simple", lambda: self._chip_ask("p_simple")),
                                ("chip_translate", lambda: self._chip_ask("p_translate")), ("chip_save", lambda: self._chip_save(answer))):
                label = self.t(key)
                chip = FrostButton(tint=tint, alpha=0.10, radius=15, text=mk(label), font_size=dp(12.5), halign="center",
                                   size_hint=(None, 1), width=dp(len(label) * 7.4 + 30), color=hex_color(theme["text"]))
                chip.bind(on_release=lambda inst, f=action: f())
                inner.add_widget(chip)
            row = ScrollView(do_scroll_y=False, size_hint_y=None, height=dp(34), bar_width=0)
            row.add_widget(inner)
            self.chat_box.add_widget(row)
            self._chips_row = row
        except Exception:
            save_crash("Chips failed:\n" + traceback.format_exc())

    def _chip_save(self, answer):
        self._chips_hide()
        self._library_auto(answer)
        self.library_add("text", clean_md(strip_media(answer))[:20000])
        self.show_response(self.t("lib_saved"))

    def _ob_photo_step(self, screen, facts):
        """Last part of the profile: an optional profile photo."""
        theme = THEMES[self.theme_index]
        screen.set_step(3)
        panel = screen.new_panel(420)
        panel.add_widget(make_label(self.t("av_title"), 18, theme["text"], True, size_hint_y=None, height=dp(30)))
        panel.add_widget(make_label(self.t("av_ask"), 12, muted(), False, size_hint_y=None, height=dp(24)))
        holder = BoxLayout(size_hint_y=None, height=dp(150))
        first = profile_person(facts)[0] or self.person_name()[:1]
        circle = AvatarCircle(self, first, size=(dp(130), dp(130)), pos_hint={"center_x": 0.5})
        holder.add_widget(Widget())
        holder.add_widget(circle)
        holder.add_widget(Widget())
        panel.add_widget(holder)
        pick = FrostButton(tint=screen.acc2, alpha=0.18, radius=18, text=mk(self.t("av_pick")), font_size=dp(15), halign="center",
                           size_hint_y=None, height=dp(48), color=hex_color(theme["text"]))
        pick.bind(on_release=lambda *_: self.pick_avatar(lambda: circle.refresh()))
        panel.add_widget(pick)
        panel.add_widget(Widget())
        panel.add_widget(FrostButton(tint=screen.acc2, alpha=0.60, edge=0.65, radius=22, text="[b]" + mk(self.t("ob_continue")) + "[/b]",
                                     font_size=dp(16), halign="center", size_hint_y=None, height=dp(52),
                                     color=(1, 1, 1, 1), on_release=lambda *_: self._ob_apps_step(screen, facts)))
        skip = FrostButton(tint=(1, 1, 1), alpha=0.06, radius=18, text=mk(self.t("pf_skip")), font_size=dp(13), halign="center",
                           size_hint_y=None, height=dp(38), color=hex_color(theme["text"]))
        skip.bind(on_release=lambda *_: self._ob_apps_step(screen, facts))
        panel.add_widget(skip)

    def _ob_apps_step(self, screen, facts):
        """Last question: may the assistant open the user's apps, and which ones."""
        theme = THEMES[self.theme_index]
        screen.set_step(3)
        panel = screen.new_panel(600)
        title = make_label(self.t("apps_header").format(a=self.assistant_name or "S.A.I"), 19, theme["text"], True,
                           halign="left", size_hint_y=None, height=dp(78))
        title.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
        panel.add_widget(title)
        holder = BoxLayout(orientation="vertical")
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(48))
        row.add_widget(Widget())
        row.add_widget(PillSwitch(active=self.apps_master(), tint=screen.acc2, size=(dp(76), dp(40)),
                                  on_change=lambda v: (self.set_apps_master(v), setattr(picker, "opacity", 1 if v else 0.25),
                                                       setattr(picker, "disabled", not v))))
        panel.add_widget(row)
        panel.add_widget(make_label(self.t("apps_which"), 12, muted(), False, halign="left", size_hint_y=None, height=dp(22)))
        picker = AppsPicker(self)
        panel.add_widget(picker)

        def done(*_):
            self._apps_cfg()["asked"] = True
            self._apps_cfg_save()
            self._ob_profile_done(screen, facts)

        panel.add_widget(FrostButton(tint=screen.acc2, alpha=0.60, edge=0.65, radius=22, text="[b]" + mk(self.t("ob_continue")) + "[/b]",
                                     font_size=dp(16), halign="center", size_hint_y=None, height=dp(52),
                                     color=(1, 1, 1, 1), on_release=done))

    def on_activity_result(self, request_code, result_code, data):
        """Runs on the Android thread: only the file is read here, everything on screen happens in the Kivy thread."""
        if request_code == 7415 and getattr(self, "_cam_pending", False):
            self._cam_pending = False
            self._camera_result(result_code)
            return
        if request_code == 7416 and getattr(self, "_mv_file_pending", False):  # натиҷаи интихоби файли овозӣ барои «Овози ман»
            self._mv_file_pending = False  # ишораро хомӯш мекунем
            self._mv_file_picked(result_code, data)  # файлро коркард мекунем
            return  # дигар коре нест
        if request_code == 7413 and getattr(self, "_avatar_pending", False):
            self._avatar_pending = False
            self._avatar_picked(result_code, data)
            return
        if request_code == 7414 and getattr(self, "_save_as_path", None):
            path, self._save_as_path = self._save_as_path, None
            try:
                from jnius import autoclass
                Activity = autoclass("android.app.Activity")
                if result_code != Activity.RESULT_OK or data is None or data.getData() is None:
                    return
                resolver = autoclass("org.kivy.android.PythonActivity").mActivity.getContentResolver()
                out = resolver.openOutputStream(data.getData())
                inp = autoclass("java.io.FileInputStream")(path)
                copy_java_stream(inp, out)
                inp.close()
                out.close()
                Clock.schedule_once(lambda dt: self._media_notice(self.t("block_saved")), 0)
            except Exception:
                save_crash("Save as failed:\n" + traceback.format_exc())
                Clock.schedule_once(lambda dt: self._media_notice(self.t("block_save_failed")), 0)
            return
        if request_code != 7412 or not getattr(self, "_attachment_pending", False):
            return
        self._attachment_pending = False
        stage = "start"
        try:
            from jnius import autoclass
            Activity = autoclass("android.app.Activity")
            if result_code != Activity.RESULT_OK or data is None:
                return
            uris = []
            clip = data.getClipData()
            if clip is not None:
                for i in range(min(int(clip.getItemCount()), 8)):
                    u = clip.getItemAt(i).getUri()
                    if u is not None:
                        uris.append(u)
            if not uris and data.getData() is not None:
                uris.append(data.getData())
            if not uris:
                Clock.schedule_once(lambda dt: self.show_response(self.t("file_not_selected")), 0)
                return
            resolver = autoclass("org.kivy.android.PythonActivity").mActivity.getContentResolver()
            for uri in uris:
                stage = "read"
                try:
                    item = self._read_picked(resolver, uri)
                    Clock.schedule_once(lambda dt, it=item: self._attachment_ui(*it), 0)
                except Exception as exc:
                    save_crash("Attachment read failed:\n" + traceback.format_exc())
                    message = self.friendly_error(exc)
                    Clock.schedule_once(lambda dt, m=message: self.show_response(self.t("file_read_failed").format(m)), 0)
        except Exception as exc:
            save_crash("Attachment read failed at stage " + stage + ":\n" + traceback.format_exc())
            message = self.friendly_error(exc) + " <" + stage + ">"
            Clock.schedule_once(lambda dt: self.show_response(self.t("file_read_failed").format(message)), 0)

    def _picked_name_size(self, resolver, uri):
        name, size = str(uri.getLastPathSegment() or "attachment"), 0
        try:
            cursor = resolver.query(uri, None, None, None, None)
            if cursor is not None:
                if cursor.moveToFirst():
                    idx = cursor.getColumnIndex("_display_name")
                    if idx >= 0 and cursor.getString(idx):
                        name = str(cursor.getString(idx))
                    idx = cursor.getColumnIndex("_size")
                    if idx >= 0:
                        size = int(cursor.getLong(idx))
                cursor.close()
        except Exception:
            pass
        return name, size

    # ---------------------------------------------------------------- media tiles, audio player, audio to text
    def _kind_of_path(self, path, mime=""):
        low = str(path).lower()
        mime = str(mime or "")
        if mime.startswith("image/") or low.endswith((".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic")):
            return "image"
        if mime.startswith("video/") or low.endswith((".mp4", ".3gp", ".mkv", ".webm", ".mov", ".avi")):
            return "video"
        if mime.startswith("audio/") or low.endswith((".mp3", ".m4a", ".wav", ".ogg", ".oga", ".aac", ".flac", ".opus", ".amr")):
            return "audio"
        return "file"

    def _fmt_ms(self, ms):
        ms = max(0, int(ms))
        return "%d:%02d" % (ms // 60000, (ms // 1000) % 60)

    def _sync_action_mode(self):
        if hasattr(self, "action_btn") and hasattr(self, "command_input"):
            has = bool(self.command_input.text.strip()) or bool(getattr(self, "_pending_attachment", None))
            self.action_btn.set_mode("plane" if has else "wave")

    def _multipart(self, fields, file_part=None):
        boundary = "----SAI" + uuid.uuid4().hex
        body = b""
        for key, value in fields.items():
            body += ("--" + boundary + "\r\nContent-Disposition: form-data; name=\"" + key + "\"\r\n\r\n" + str(value) + "\r\n").encode("utf-8")
        if file_part:
            fname, mime, raw = file_part
            fname = os.path.basename(fname).replace('"', "_")
            body += ("--" + boundary + "\r\nContent-Disposition: form-data; name=\"file\"; filename=\"" + fname + "\"\r\nContent-Type: " + mime + "\r\n\r\n").encode("utf-8") + raw + b"\r\n"
        body += ("--" + boundary + "--\r\n").encode("utf-8")
        return body, "multipart/form-data; boundary=" + boundary

    def _save_private(self, data, name):
        path = os.path.join(self.media_dir(), uuid.uuid4().hex[:8] + "__" + name)
        with open(path, "wb") as out:
            out.write(data)
        return path

    def _lang_code(self):
        return self.language if self.language in ("tg", "ru", "en") else "tg"

    def retry_last(self):
        fn, self._retry = getattr(self, "_retry", None), None
        if fn is not None:
            fn()

    def _fetch_piece(self, fetch_path, piece):
        """A piece that failed is tried once more after a short pause (the server may just be waking up)."""
        path = fetch_path(piece, quiet=True)
        if not path:
            time.sleep(1.5)
            path = fetch_path(piece, quiet=True)
        return path

    # ------------------------------------------------------------------ first start: language, name, account
    def start_onboarding(self):
        if getattr(self, "_ob_active", False):
            return
        self._ob_active = True
        if self.onboarded:
            self._ob_account_step("login")
        else:
            self._ob_welcome_step()

    def _ob_screen_get(self):
        screen = getattr(self, "_ob_screen", None)
        if screen is None or screen.parent is None:
            screen = AuroraScreen(self)
            Window.add_widget(screen)
            self._ob_screen = screen
            self.sheet_opened(screen)
        return screen

    def _ob_welcome_step(self):
        """The very first screen: a thank-you and a warm welcome in all three languages."""
        theme = THEMES[self.theme_index]
        screen = self._ob_screen_get()
        screen.set_step(-1)
        panel = screen.new_panel(400)
        brand = "S.A.I"
        panel.add_widget(make_label("Хуш омадед!", 26, theme["text"], True, size_hint_y=None, height=dp(40)))
        panel.add_widget(make_label("Ташаккур, ки " + brand + "-ро интихоб кардед.\nМан дар ҳар қадам ҳамроҳ ва ёвари шумо мешавам.", 14,
                                    theme["text"], False, size_hint_y=None, height=dp(66)))
        panel.add_widget(make_label("Добро пожаловать!  Спасибо, что выбрали " + brand + ".\nЯ буду рядом на каждом шаге.", 12, muted(), False,
                                    size_hint_y=None, height=dp(52)))
        panel.add_widget(make_label("Welcome!  Thank you for choosing " + brand + ".\nI will be with you every step of the way.", 12, muted(), False,
                                    size_hint_y=None, height=dp(52)))
        panel.add_widget(Widget())
        panel.add_widget(FrostButton(tint=screen.acc2, alpha=0.60, edge=0.65, radius=22,
                                     text="[b]Оғоз  ·  Начать  ·  Start[/b]", font_size=dp(16), halign="center",
                                     size_hint_y=None, height=dp(54), color=(1, 1, 1, 1),
                                     on_release=lambda *_: self.cover_transition(self._ob_language_step, 1.0)))

    def _ob_language_step(self):
        theme = THEMES[self.theme_index]
        screen = self._ob_screen_get()
        screen.set_step(0)
        panel = screen.new_panel(330)
        panel.add_widget(make_label("Choose your language", 20, theme["text"], True, size_hint_y=None, height=dp(34)))
        panel.add_widget(make_label("Тоҷикӣ  ·  Русский  ·  English", 12, muted(), False, size_hint_y=None, height=dp(22)))
        panel.add_widget(Widget(size_hint_y=None, height=dp(4)))

        def pick(code):
            self.language = code
            self.save_settings()
            screen.stepbar_labels(code)
            self.cover_transition(self._ob_intro_step, 1.0)

        for label, code, hello in (("Тоҷикӣ", "tg", "Салом"), ("Русский", "ru", "Привет"), ("English", "en", "Hello")):
            btn = FrostButton(tint=screen.acc, alpha=0.12, radius=20, markup=True,
                              text="[b]" + label + "[/b]\n[size=12sp][color=" + muted() + "]" + hello + "[/color][/size]",
                              font_size=dp(18), halign="center", size_hint_y=None, height=dp(66),
                              color=hex_color(theme["text"]))
            btn.bind(on_release=lambda inst, c=code: pick(c))
            panel.add_widget(btn)

    def _ob_intro_step(self, index=0):
        """Three short welcome pages (what the assistant can do); each one has a big drawn icon, a title, a text and page dots."""
        theme = THEMES[self.theme_index]
        screen = self._ob_screen_get()
        screen.set_step(0)
        slides = (("mic", "ob_i1_t", "ob_i1_d"), ("book", "ob_i2_t", "ob_i2_d"), ("lock", "ob_i3_t", "ob_i3_d"))
        kind, title, desc = slides[index]
        panel = screen.new_panel(430)
        row = BoxLayout(size_hint_y=None, height=dp(128))
        row.add_widget(Widget())
        row.add_widget(IconBadge(kind, screen.acc2))
        row.add_widget(Widget())
        panel.add_widget(row)
        panel.add_widget(make_label(self.t(title), 21, theme["text"], True, size_hint_y=None, height=dp(44)))
        panel.add_widget(make_label(self.t(desc), 14, theme["text"], False, size_hint_y=None, height=dp(96)))
        dots = Widget(size_hint_y=None, height=dp(14))

        def paint(*_):
            dots.canvas.clear()
            with dots.canvas:
                for i in range(3):
                    on = i == index
                    w = dp(22) if on else dp(8)
                    Color(screen.acc2[0], screen.acc2[1], screen.acc2[2], 0.95 if on else 0.35)
                    x = dots.center_x + (i - 1) * dp(18) - w / 2
                    RoundedRectangle(pos=(x, dots.center_y - dp(4)), size=(w, dp(8)), radius=[dp(4)])
        dots.bind(pos=paint, size=paint)
        paint()
        panel.add_widget(dots)
        panel.add_widget(Widget())
        last = index == len(slides) - 1

        def nxt(*_):
            if last:
                self.cover_transition(self._ob_name_step, 1.0)
            else:
                self._ob_intro_step(index + 1)
        panel.add_widget(FrostButton(tint=screen.acc2, alpha=0.60, edge=0.65, radius=22,
                                     text="[b]" + mk(self.t("ob_start_use") if last else self.t("ob_next")) + "[/b]", font_size=dp(16),
                                     halign="center", size_hint_y=None, height=dp(54), color=(1, 1, 1, 1), on_release=nxt))
        if not last:
            panel.add_widget(FrostButton(tint=screen.acc, alpha=0.06, edge=0.2, radius=18, text=mk(self.t("ob_skip")), font_size=dp(13),
                                         halign="center", size_hint_y=None, height=dp(40), color=hex_color(theme["text"]),
                                         on_release=lambda *_: self.cover_transition(self._ob_name_step, 1.0)))

    def _ob_name_step(self):
        theme = THEMES[self.theme_index]
        screen = self._ob_screen_get()
        screen.set_step(1)
        panel = screen.new_panel(300)
        panel.add_widget(make_label(self.t("ob_name_title"), 17, theme["text"], True, size_hint_y=None, height=dp(44)))
        wrap, name_input = glass_input(self, self.t("ob_name_hint"), self.assistant_name or "S.A.I", center=True, size=18)
        panel.add_widget(wrap)
        screen.set_wordmark(name_input.text)
        name_input.bind(text=lambda inst, value: (screen.set_wordmark(value), screen.kick()))
        panel.add_widget(make_label(self.t("ob_name_note"), 11, muted(), False, size_hint_y=None, height=dp(52)))
        panel.add_widget(Widget())

        def go(*_):
            name = " ".join(name_input.text.split())[:24] or "S.A.I"
            self.assistant_name = name
            self.title = name
            self.save_settings()
            screen.set_wordmark(name)
            self.cover_transition(lambda: self._ob_account_step("signup"), 1.2)

        name_input.bind(on_text_validate=go)
        panel.add_widget(FrostButton(tint=screen.acc2, alpha=0.60, edge=0.65, radius=22, text="[b]" + mk(self.t("ob_continue")) + "[/b]",
                                     font_size=dp(16), halign="center", size_hint_y=None, height=dp(54),
                                     color=(1, 1, 1, 1), on_release=go))

    def _ob_account_step(self, mode="login", prefill="", note=""):
        theme = THEMES[self.theme_index]
        signup = mode == "signup"
        screen = self._ob_screen_get()
        screen.set_step(2)
        screen.set_wordmark(self.assistant_name or "S.A.I")
        panel = screen.new_panel(500 if signup else 440)
        panel.add_widget(make_label(self.t("ob_account_title"), 17, theme["text"], True, size_hint_y=None, height=dp(30)))
        tabs = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(46), spacing=dp(6))
        user_in_holder = {}

        def switch(new_mode):
            if new_mode != mode:
                text = user_in_holder["u"].text if "u" in user_in_holder else ""
                self._ob_account_step(new_mode, text)

        for key, target in (("ob_login_tab", "login"), ("ob_signup_tab", "signup")):
            on = target == mode
            tab = FrostButton(tint=screen.acc2 if on else screen.acc, alpha=0.50 if on else 0.08, radius=16,
                              text=("[b]" + mk(self.t(key)) + "[/b]") if on else mk(self.t(key)), font_size=dp(13),
                              halign="center", color=hex_color(theme["text"]))
            tab.bind(on_release=lambda inst, m=target: switch(m))
            tabs.add_widget(tab)
        panel.add_widget(tabs)
        user_wrap, user_in = glass_input(self, self.t("ob_username"), prefill)
        pass_wrap, pass_in = glass_input(self, self.t("ob_password"), password=True)
        user_in_holder["u"] = user_in
        user_in.bind(text=lambda *_: screen.kick())
        pass_in.bind(text=lambda *_: screen.kick())
        panel.add_widget(user_wrap)
        panel.add_widget(pass_wrap)
        pass2_in = None
        if signup:
            pass2_wrap, pass2_in = glass_input(self, self.t("ob_password2"), password=True)
            panel.add_widget(pass2_wrap)
        status = make_label(note, 12, "#FFB4B4", False, size_hint_y=None, height=dp(44))
        panel.add_widget(status)
        state = {"busy": False}

        def submit(*_):
            if state["busy"]:
                return
            username, password = user_in.text.strip(), pass_in.text
            if not username or not password:
                status.text = self.t("ob_err_empty")
                return
            if signup:
                if not re.fullmatch(r"[\w.\-]{3,32}", username):
                    status.text = self.t("ob_err_username")
                    return
                if len(password) < 8:
                    status.text = self.t("ob_err_short")
                    return
                if password != pass2_in.text:
                    status.text = self.t("ob_err_mismatch")
                    return
            state["busy"] = True
            status.text = self.t("ob_wait")
            screen.spin(True)
            threading.Thread(target=self._auth_job, args=(mode, username, password, screen, status, state), daemon=True).start()

        pass_in.bind(on_text_validate=submit)
        panel.add_widget(FrostButton(tint=screen.acc2, alpha=0.60, edge=0.65, radius=22,
                                     text="[b]" + mk(self.t("ob_signup_btn" if signup else "ob_login_btn")) + "[/b]",
                                     font_size=dp(16), halign="center", size_hint_y=None, height=dp(54),
                                     color=(1, 1, 1, 1), on_release=submit))
        divider = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(18), spacing=dp(10))
        divider.add_widget(Hair(pos_hint={"center_y": 0.5}))
        divider.add_widget(make_label(self.t("ob_or"), 11, muted(), False, size_hint_x=None, width=dp(30)))
        divider.add_widget(Hair(pos_hint={"center_y": 0.5}))
        panel.add_widget(divider)
        panel.add_widget(FrostButton(tint=(1, 1, 1), alpha=0.09, radius=20, text=mk(self.t("ob_google_btn")),
                                     font_size=dp(14), halign="center", size_hint_y=None, height=dp(48),
                                     color=hex_color(theme["text"]),
                                     on_release=lambda inst: setattr(status, "text", self.t("ob_google_soon"))))

    def _auth_job(self, mode, username, password, popup, status, state):
        import ssl
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = None
        body = json.dumps({"username": username, "password": password}, ensure_ascii=False).encode("utf-8")
        result, message = None, ""
        for attempt in (1, 2):      # the second try covers a sleeping Render server
            try:
                req = urllib.request.Request(SERVER_BASE + ("/auth/signup" if mode == "signup" else "/auth/signin"),
                                             data=body, method="POST", headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=90, context=ctx) as response:
                    result = json.loads(response.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 401:
                    message = self.t("ob_err_wrong")
                elif exc.code == 409:
                    message = self.t("ob_err_exists")
                elif exc.code in (400, 422):
                    message = self.t("ob_err_username")
                elif exc.code in (502, 503, 504) and attempt == 1:
                    time.sleep(5)
                    continue
                else:
                    message = self.friendly_error(exc)
                break
            except Exception as exc:
                save_crash("Sign-in request failed:\n" + traceback.format_exc())
                message = self.friendly_error(exc)
                if attempt == 1:
                    continue

        remote_profile = ""
        if result and result.get("access_token"):
            try:                                   # a returning user: name, birth date and the 'about me' note come from the account
                req = urllib.request.Request(SERVER_BASE + "/profile", method="GET",
                                             headers={"Authorization": "Bearer " + str(result["access_token"])})
                with urllib.request.urlopen(req, timeout=40, context=ctx) as response:
                    remote_profile = str(json.loads(response.read().decode("utf-8")).get("data", ""))
            except Exception:
                remote_profile = ""

        def done(dt):
            state["busy"] = False
            if result and result.get("access_token"):
                self.server_token = str(result["access_token"])
                if remote_profile:
                    self._apply_remote_profile(remote_profile)
                self.username = str(result.get("username", username))
                self.onboarded = True
                self._ob_active = False
                self.save_settings()
                popup.spin(False)
                self._switch_chat_owner()
                self.pull_chats()
                if not self.profile_done:
                    self.cover_transition(lambda: self._ob_profile_step(popup), 1.3)
                    return
                self._ob_finish(popup)
            else:
                popup.spin(False)
                status.text = message or self.t("err_generic")

        Clock.schedule_once(done, 0)

    def _ob_finish(self, popup):
        def go():
            popup.dismiss()
            self.build_interface()
            who = self.person_name().split(" ")[0]
            welcome = self.t("ob_welcome").format(who, self.assistant_name)
            if not who:
                welcome = welcome.replace(", ,", ",").replace(", !", "!")
            self.show_response(welcome)
            self.speak_answer(welcome)
        self.cover_transition(go, 1.5)

    def _ob_profile_step(self, screen):
        """After sign-in, part 1: first name and last name (can be skipped)."""
        theme = THEMES[self.theme_index]
        screen.set_step(3)
        screen.stepbar_labels(self.language)
        panel = screen.new_panel(330)
        panel.add_widget(make_label(self.t("pf_title"), 18, theme["text"], True, size_hint_y=None, height=dp(30)))
        first_w, first_in = glass_input(self, self.t("pf_first"))
        last_w, last_in = glass_input(self, self.t("pf_last"))
        panel.add_widget(first_w)
        panel.add_widget(last_w)
        status = make_label("", 12, "#FFB4B4", False, size_hint_y=None, height=dp(22))
        panel.add_widget(status)
        panel.add_widget(Widget())

        def go(skip=False):
            first = " ".join(first_in.text.split())[:24]
            last = " ".join(last_in.text.split())[:30]
            if skip:
                self.cover_transition(lambda: self._ob_photo_step(screen, []), 0.9)
                return
            if not first or not last:
                status.text = self.t("pf_err")
                return
            self.cover_transition(lambda: self._ob_birth_step(screen, first, last), 0.9)

        panel.add_widget(FrostButton(tint=screen.acc2, alpha=0.60, edge=0.65, radius=22, text="[b]" + mk(self.t("ob_continue")) + "[/b]",
                                     font_size=dp(16), halign="center", size_hint_y=None, height=dp(52),
                                     color=(1, 1, 1, 1), on_release=lambda *_: go(False)))
        skip = FrostButton(tint=(1, 1, 1), alpha=0.06, radius=18, text=mk(self.t("pf_skip")), font_size=dp(13), halign="center",
                           size_hint_y=None, height=dp(38), color=hex_color(theme["text"]))
        skip.bind(on_release=lambda *_: go(True))
        panel.add_widget(skip)

    def _ob_birth_step(self, screen, first, last):
        """Part 2: day, month (12) and year are chosen from lists; the app works out the age itself."""
        theme = THEMES[self.theme_index]
        screen.set_step(3)
        panel = screen.new_panel(480)
        panel.add_widget(make_label(self.t("pf_birth_title"), 17, theme["text"], True, size_hint_y=None, height=dp(30)))
        this_year = datetime.now().year
        years = list(range(this_year - 5, this_year - 101, -1))
        months = MONTHS.get(self.language, MONTHS["tg"])
        acc = screen.acc
        day_p = ListPicker(self.t("pf_day"), list(range(1, 32)), acc, theme["text"], size_hint_x=0.26)
        month_p = ListPicker(self.t("pf_month"), months, acc, theme["text"], size_hint_x=0.44)
        year_p = ListPicker(self.t("pf_year"), years, acc, theme["text"], size_hint_x=0.30)
        row = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(170))
        for picker in (day_p, month_p, year_p):
            row.add_widget(picker)
        panel.add_widget(row)
        year_p.show(years.index(2000) if 2000 in years else 0)
        chosen = {"g": ""}
        grow = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(46), spacing=dp(8))
        buttons = {}

        def pick(code):
            chosen["g"] = code
            for key, b in buttons.items():
                b._fr_a0 = 0.50 if key == code else 0.10
                b._fr_body_c.a = b._fr_a0

        for key, label in (("m", "pf_male"), ("f", "pf_female")):
            b = FrostButton(tint=screen.acc2, alpha=0.10, radius=16, text=mk(self.t(label)), font_size=dp(14), halign="center",
                            color=hex_color(theme["text"]))
            b.bind(on_release=lambda inst, k=key: pick(k))
            buttons[key] = b
            grow.add_widget(b)
        panel.add_widget(grow)
        status = make_label("", 12, "#FFB4B4", False, size_hint_y=None, height=dp(20))
        panel.add_widget(status)
        panel.add_widget(make_label(self.t("pf_note"), 11, muted(), False, size_hint_y=None, height=dp(28)))

        def finish(skip=False):
            facts = ["Номи ман " + first, "Насаби ман " + last]
            if not skip:
                if day_p.value is not None and month_p.value is not None and year_p.value is not None:
                    import calendar
                    day, month, year = day_p.value + 1, month_p.value + 1, years[year_p.value]
                    if day > calendar.monthrange(year, month)[1]:
                        status.text = self.t("pf_bad_date")
                        return
                    today = datetime.now()
                    age = today.year - year - ((today.month, today.day) < (month, day))
                    facts.append("Санаи таваллуди ман %02d.%02d.%d (синну сол: %d)" % (day, month, year, age))
                if chosen["g"]:
                    facts.append("Ҷинси ман: " + ("мард" if chosen["g"] == "m" else "зан"))
            self.cover_transition(lambda: self._ob_photo_step(screen, facts), 0.9)

        panel.add_widget(FrostButton(tint=screen.acc2, alpha=0.60, edge=0.65, radius=22, text="[b]" + mk(self.t("ob_continue")) + "[/b]",
                                     font_size=dp(16), halign="center", size_hint_y=None, height=dp(52),
                                     color=(1, 1, 1, 1), on_release=lambda *_: finish(False)))
        skip = FrostButton(tint=(1, 1, 1), alpha=0.06, radius=18, text=mk(self.t("pf_skip")), font_size=dp(13), halign="center",
                           size_hint_y=None, height=dp(38), color=hex_color(theme["text"]))
        skip.bind(on_release=lambda *_: finish(True))
        panel.add_widget(skip)

    def _ob_profile_done(self, screen, facts):
        for fact in facts:
            self.profile.add(fact)
        self.profile_done = True
        self.save_settings()
        screen.spin(True)
        self._ob_finish(screen)

    def _session_expired(self):
        if getattr(self, "_ob_active", False):
            return
        self._ob_active = True
        self.server_token = ""
        self.save_settings()
        self._ob_account_step("login", self.username, self.t("session_expired"))

    def rename_assistant(self, *_):
        theme = THEMES[self.theme_index]
        box = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))
        box.add_widget(make_label(self.t("ob_name_title"), 16, theme["accent"], True, size_hint_y=None, height=dp(38)))
        name_wrap, name_input = glass_input(self, "", self.assistant_name, center=True, size=16)
        box.add_widget(name_wrap)
        popup = self.make_popup(box, size_hint=(0.92, None), height=dp(220), pos_hint={"center_x": 0.5, "top": 0.97})

        def save(*_):
            self.assistant_name = " ".join(name_input.text.split())[:24] or "S.A.I"
            self.title = self.assistant_name
            self.save_settings()
            popup.dismiss()
            if getattr(self, "settings_popup", None) is not None:
                self.settings_popup.dismiss()
            self.build_interface()

        name_input.bind(on_text_validate=save)
        box.add_widget(self.make_button(self.t("ob_continue"), save, theme["accent"], 46))
        popup.open()

    # ---------------------------------------------------------------- PIN lock (optional, set in the settings)
    def _pin_cfg(self):
        cfg = getattr(self, "_pin_cache", None)
        if cfg is None:
            cfg = {"hash": "", "salt": "", "len": 4, "after": 30, "fails": 0, "until": 0, "secure": False}
            try:
                path = os.path.join(self.user_data_dir, "pin.json")
                if os.path.exists(path):
                    with open(path, "r", encoding="utf-8") as handle:
                        cfg.update(json.load(handle))
            except Exception:
                pass
            self._pin_cache = cfg
        return cfg

    def _pin_save(self):
        try:
            path = os.path.join(self.user_data_dir, "pin.json")
            with open(path + ".tmp", "w", encoding="utf-8") as handle:
                json.dump(self._pin_cfg(), handle)
            os.replace(path + ".tmp", path)
        except Exception:
            save_crash("PIN settings not saved:\n" + traceback.format_exc())

    def pin_enabled(self):
        return bool(self._pin_cfg().get("hash"))

    def pin_length(self):
        return int(self._pin_cfg().get("len", 4) or 4)

    def pin_set(self, pin):
        import binascii
        cfg = self._pin_cfg()
        cfg["salt"] = binascii.hexlify(os.urandom(16)).decode()
        cfg["hash"] = pin_hash(pin, cfg["salt"])
        cfg["len"] = len(pin)
        cfg["fails"] = 0
        cfg["until"] = 0
        self._pin_save()

    def pin_clear(self):
        cfg = self._pin_cfg()
        cfg["hash"], cfg["salt"], cfg["fails"], cfg["until"] = "", "", 0, 0
        self._pin_save()

    def pin_verify(self, pin):
        cfg = self._pin_cfg()
        if time.time() < float(cfg.get("until", 0)):
            return False
        try:
            import hmac
            ok = hmac.compare_digest(pin_hash(pin, cfg["salt"]), cfg["hash"])
        except Exception:
            ok = False
        if ok:
            cfg["fails"], cfg["until"] = 0, 0
            self._pin_save()
        return ok

    def pin_register_fail(self):
        """After 5 wrong tries the pad waits 30 s, then longer; returns the seconds to wait now."""
        cfg = self._pin_cfg()
        cfg["fails"] = int(cfg.get("fails", 0)) + 1
        wait = 0
        if cfg["fails"] >= 5:
            wait = min(900, 30 * (2 ** (cfg["fails"] - 5)))
            cfg["until"] = time.time() + wait
        self._pin_save()
        return wait

    def lock_now(self, force=False):
        """Puts the number pad over everything when a PIN is set."""
        try:
            if not self.pin_enabled() or getattr(self, "_locked_pad", None) is not None or getattr(self, "_ob_active", False):
                return
            wait = float(self._pin_cfg().get("until", 0)) - time.time()

            def opened():
                self._locked_pad = None
                self._last_unlocked = time.time()
                try:
                    Clock.schedule_once(lambda dt: self.greet_user(), 0.6)
                except Exception:
                    pass
            pad = PinPad(self, "unlock", on_done=opened)
            if wait > 0:
                pad.busy_until = time.time() + wait
            self._locked_pad = pad
            Window.add_widget(pad)
        except Exception:
            save_crash("Lock failed:\n" + traceback.format_exc())

    def pin_forgot(self):
        """No way back by guessing: signing out removes the PIN; after signing in the chats come back from the account."""
        theme = THEMES[self.theme_index]
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        sheet = GlassSheet(self, self.t("pin_forgot"), body, anchor="menu", height=250)
        body.add_widget(make_label(self.t("pin_forgot_ask"), 14, theme["text"], False, size_hint_y=None, height=dp(96)))

        def go(*_):
            sheet.dismiss()
            pad = getattr(self, "_locked_pad", None)
            if pad is not None:
                pad.close()
                self._locked_pad = None
            self.pin_clear()
            self.logout_account()
        self.frost_row(body, self.t("pin_forgot_yes"), False, go, 52, tint=(1.0, 0.36, 0.42), center=True)
        sheet.open()

    def pin_apply_secure(self):
        """Hides the app in the recent-apps list and blocks screenshots while on."""
        try:
            from android.runnable import run_on_ui_thread
            from jnius import autoclass
            on = bool(self._pin_cfg().get("secure"))

            @run_on_ui_thread
            def apply():
                window = autoclass("org.kivy.android.PythonActivity").mActivity.getWindow()
                if on:
                    window.addFlags(8192)
                else:
                    window.clearFlags(8192)
            apply()
        except Exception:
            pass

    def _external(self):
        """A system picker is about to open: coming back from it must not lock the app."""
        self._external_until = time.time() + 300

    def logout_account(self, *_):
        if getattr(self, "settings_popup", None) is not None:
            self.settings_popup.dismiss()
        self.server_token = ""
        self.save_settings()
        self._ob_active = True
        self._ob_account_step("login", self.username)

    def delete_account_ask(self, *_):
        theme = THEMES[self.theme_index]
        box = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))
        box.add_widget(make_label(self.t("acct_delete_ask"), 14, theme["text"], False))
        popup = self.make_popup(box, size_hint=(0.9, None), height=dp(230))
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))

        def confirm(*_):
            popup.dismiss()
            threading.Thread(target=self._delete_account_job, daemon=True).start()

        row.add_widget(self.make_button(self.t("acct_delete_yes"), confirm, "#FF5C6C", 46))
        row.add_widget(self.make_button(self.t("close"), lambda *_: popup.dismiss(), theme["accent2"], 46))
        box.add_widget(row)
        popup.open()

    def _delete_account_job(self):
        try:
            self._server_call("/auth/delete", b"{}", "application/json", timeout=60)
        except Exception as exc:
            text = self.friendly_error(exc)
            Clock.schedule_once(lambda dt: self.show_response(text), 0)
            return

        def after(dt):
            if getattr(self, "settings_popup", None) is not None:
                self.settings_popup.dismiss()
            self.server_token = ""
            self.username = ""
            self.save_settings()
            self.show_response(self.t("acct_deleted"))
            self._ob_active = True
            self._ob_account_step("signup")

        Clock.schedule_once(after, 0)

    def _maybe_retitle(self, chat_id):
        """Name the chat after its topic (not after the first command): after the first answer, and again later."""
        try:
            chat = self.chats.get(chat_id)
            if not chat or not self.server_token.strip():
                return
            count, done = len(chat.get("messages", [])), int(chat.get("titled_at", 0))
            step = 2 if (count >= 2 and done < 2) else 10 if (count >= 10 and done < 10) else 30 if (count >= 30 and done < 30) else 0
            if not step:
                return
            chat["titled_at"] = step
            self.chats.save()
            lines = []
            for m in chat["messages"][:14]:
                lines.append(("user: " if m.get("role") == "user" else "assistant: ") + " ".join(strip_media(m.get("text", "")).split())[:180])
            threading.Thread(target=self._title_job, args=(chat_id, "\n".join(lines)), daemon=True).start()
        except Exception:
            save_crash("Retitle failed:\n" + traceback.format_exc())

    def _run_info(self, chat_id, fn):
        try:
            answer = fn(self)
        except Exception:
            save_crash("Info command failed:\n" + traceback.format_exc())
            answer = self.t("info_error")
        self._bg_notify()
        Clock.schedule_once(lambda dt: self._finish_server_answer(chat_id, answer), 0)

    def configure_server_token(self, *_):
        theme = THEMES[self.theme_index]
        content = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        content.add_widget(make_label(self.t("server_token_title"), 16, theme["accent"], True,
                                      size_hint_y=None, height=dp(30)))
        token_input = TextInput(text=self.server_token, hint_text=self.t("server_token_placeholder"),
                                password=True, multiline=False, size_hint_y=None, height=dp(48),
                                font_size=dp(13))
        content.add_widget(token_input)
        content.add_widget(make_label(self.t("server_token_hint"), 10, theme["accent2"], False))
        popup = self.make_popup(content, size_hint=(0.92, None), height=dp(280))
        buttons = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        def save_token(*_):
            self.server_token = token_input.text.strip()
            self.save_settings()
            popup.dismiss()
            self.show_response(self.t("server_saved") if self.server_token else self.t("server_missing"))
        buttons.add_widget(self.make_button(self.t("server_save"), save_token, theme["accent"], 44))
        buttons.add_widget(self.make_button(self.t("close"), lambda *_: popup.dismiss(), theme["accent2"], 44))
        content.add_widget(buttons)
        popup.open()

    def _request_synced_speech(self, chat_id, answer, text):
        import ssl
        import base64
        import tempfile
        if self._wants_tajik_voice(text):
            Clock.schedule_once(lambda dt: self.add_chat_message(chat_id, "jarvis", answer), 0)   # text at once
            self._tajik_stream(text)
            return
        if len(text) > 320:                       # long text: sentence by sentence, so one slow piece cannot break it all
            Clock.schedule_once(lambda dt: self.add_chat_message(chat_id, "jarvis", answer), 0)
            self._edge_stream(text)
            return
        url = SERVER_BASE + "/speak"
        payload = json.dumps(dict({"text": self._speech_prep(text), "timings": True,
                                   "voice_profile": VOICE_PROFILE_IDS.get(self.voice_profile, "aura")}, **self._tts_extra()),
                             ensure_ascii=False).encode("utf-8")
        try:
            try:
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except Exception:
                ctx = None
            req = urllib.request.Request(
                url, data=payload, method="POST",
                headers={"Content-Type": "application/json",
                         "Authorization": "Bearer " + self.server_token,
                         "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=75, context=ctx) as response:
                data = json.loads(response.read(30 * 1024 * 1024).decode("utf-8"))
            audio = base64.b64decode(data.get("audio_base64", ""))
            words = [[int(w[0]), int(w[1])] for w in data.get("words", [])]
            if not audio:
                raise RuntimeError("Audio is empty")
            fd, path = tempfile.mkstemp(prefix="jarvis_speech_", suffix=".mp3")
            with os.fdopen(fd, "wb") as out:
                out.write(audio)
            Clock.schedule_once(lambda dt: self._start_synced_answer(chat_id, answer, text, path, words), 0)
        except Exception as exc:
            detail = self.friendly_error(exc)
            save_crash("Synced speech failed: " + detail + "\n" + traceback.format_exc())
            def fallback(dt):
                self.add_chat_message(chat_id, "jarvis", answer)
                self._note_server_speech_error(detail)
                self._speak_local_fallback(text)
            Clock.schedule_once(fallback, 0)

    def _start_synced_answer(self, chat_id, answer, text, path, words):
        self._last_spoken = answer
        """Start the audio, then reveal the answer word by word at the spoken positions."""
        self.chats.add_message(chat_id, "jarvis", answer)
        if self.app_paused:                        # the app was left while the voice was being made: only the notification
            self.notify_answer()
            self._hold_awake(False)
            self.busy_stop()
            try:
                os.remove(path)
            except Exception:
                pass
            return
        self.busy_start("answer")
        label = None
        if self.chats.current_id == chat_id:
            if self.chat_placeholder:
                self.chat_box.clear_widgets()
                self.chat_placeholder = False
            row = self.make_bubble("jarvis", "", full_text=answer)
            self.chat_box.add_widget(row)
            label = getattr(row, "jarvis_label", None)
            self.response_title.text = self.chat_title()
            self.scroll_chat_down()
        started = self._play_server_audio(path)
        player = getattr(self, "_server_speech_player", None) if started else None
        if label is None or not words:
            if label is not None:
                set_label_text(label, answer)
            self.busy_stop()
            return
        begin = time.monotonic()
        state = {"shown": 0}

        def finish():
            set_label_text(label, answer)
            self.scroll_chat_down()
            self.busy_stop()

        def tick(dt):
            if player is None or getattr(self, "_server_speech_player", None) is not player:
                finish()  # no audio, or speech was stopped/replaced: show everything
                return False
            try:
                position = int(player.getCurrentPosition())
                playing = bool(player.isPlaying())
            except Exception:
                position, playing = int((time.monotonic() - begin) * 1000), True
            chars = visible_chars(words, position)
            if chars != state["shown"]:
                state["shown"] = chars
                set_label_text(label, text[:chars])
                self.scroll_chat_down()
            if not playing and position > 0:
                finish()
                return False
            return True

        if player is None:
            finish()
        else:
            Clock.schedule_interval(tick, 0.04)

    def _sync_stop_btn(self, *_):
        btn = getattr(self, "stop_speech_btn", None)
        if btn is None:
            return
        on = getattr(self, "orb_state", "") == "speaking"
        btn.disabled = not on
        btn.opacity = 1 if on else 0
        try:
            if btn.parent is not None:
                btn.parent.width = dp(40) if on else 0       # no empty gap in the bar while nothing is spoken
        except Exception:
            pass

    def _vocab(self):
        """Word -> weight: words from the user's chats (weighted) plus a small built-in list. Cached for a while."""
        now = time.monotonic()
        cache = getattr(self, "_vocab_cache", None)
        if cache is not None and now - cache[0] < 20:
            return cache[1]
        vocab = {}
        for w in BASE_WORDS.get(self.language, []) + BASE_WORDS["tg"]:
            vocab[w] = vocab.get(w, 0) + 1
        try:
            for chat in self.chats.chats[-30:]:
                for m in chat.get("messages", [])[-60:]:
                    for w in re.findall(r"[A-Za-zА-Яа-яЁёҒғӢӣҚқӮӯҲҳҶҷ]{4,24}", strip_media(m.get("text", ""))[:1500]):
                        key = w[0].upper() + w[1:].lower() if w[0].isupper() else w.lower()
                        vocab[key] = vocab.get(key, 0) + 3
        except Exception:
            pass
        self._vocab_cache = (now, vocab)
        return vocab

    def _is_echo(self, words):
        """True when the recognised words are (a part of) the assistant's last spoken answer, i.e. its own voice."""
        last = " ".join(re.findall(r"\w+", str(getattr(self, "_last_spoken", "")).lower()))
        if not last or len(words.split()) < 2:
            return False
        if words in last or last in words:
            return True
        import difflib
        return difflib.SequenceMatcher(None, words, last[:max(len(words) * 2, 80)]).ratio() > 0.62

    def set_orb_state(self, state, seconds=None):
        self.orb_state = state
        if self._orb_event is not None:
            self._orb_event.cancel()
            self._orb_event = None
        label = getattr(self, "status_label", None)
        if label is not None and not (self._busy and state != "listening"):
            label.text = {"listening": self.t("listening"),
                          "speaking": self.t("speaking")}.get(state, self.t("ready"))
        if state != "idle" and seconds:
            self._orb_event = Clock.schedule_once(lambda dt: self.set_orb_state("idle"), seconds)

    def track_popup(self, popup):
        self.open_popups.add(popup)
        popup.bind(on_dismiss=self.popup_closed)
        self.update_pause()

    def popup_closed(self, popup, *_):
        self.open_popups.discard(popup)
        self.update_pause()

    def update_pause(self):
        self.animation_paused = bool(self.open_popups) or self.app_paused

    def make_popup(self, content, size_hint=(0.92, 0.88), **extra):
        return GlassDialog(self, content, size_hint=size_hint, height=extra.get("height"),
                           pos_hint=extra.get("pos_hint"), auto_dismiss=extra.get("auto_dismiss", True))

    def glass_option(self, content, text, active, callback, height=54, tint=None):
        theme = THEMES[self.theme_index]
        btn = GlassButton(text=text, tint=tint or hex_color(theme["accent"])[:3], active=active,
                          size_hint_y=None, height=dp(height), font_size=dp(13), bold=active,
                          color=hex_color(theme["text"]), radius=18)
        btn.bind(on_release=callback)
        content.add_widget(btn)
        return btn

    # ------------------------------------------------------------------ frosted sheets (menu and its sections)
    def sheet_opened(self, sheet):
        self.open_popups.add(sheet)
        self.update_pause()

    def sheet_closed(self, sheet):
        self.open_popups.discard(sheet)
        self.update_pause()

    def confirm_link(self, url):
        """Пахши ссилка: ду тугма, «Кушодан» ва «Нусха»."""
        theme = THEMES[self.theme_index]
        tint = hex_color(theme["accent"])[:3]
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        sheet = GlassSheet(self, self.t("link_ask"), body, anchor="menu", height=250)
        body.add_widget(make_label(url[:90], 12, muted(), False, size_hint_y=None, height=dp(40)))

        def act(fn):
            def run(*_):
                sheet.dismiss()
                Clock.schedule_once(lambda dt: fn(), 0.15)
            return run

        def do_copy():
            from kivy.core.clipboard import Clipboard
            Clipboard.copy(url)
            self.toast_msg(self.t("code_copied"))
        for kind, key, fn in (("share", "link_open", lambda: open_url(url)), ("copy", "view_copy", do_copy)):
            row = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(52))
            row.add_widget(IconButton(kind=kind, tint=tint, alpha=0.16, radius=16, icon_rgba=hex_color(theme["text"]),
                                      size_hint=(None, 1), width=dp(52)))
            self.frost_row(row, self.t(key), False, act(fn), height=52)
            body.add_widget(row)
        sheet.open()

    def toast_msg(self, text):
        try:
            self.deliver_answer(self.chats.current_id, str(text))
        except Exception:
            pass

    def _on_back_key(self, window, key, *args):
        if key != 27:
            return False
        if getattr(self, "_art_root", None) is not None:
            self.close_artifact()
            return True
        if getattr(self, "_attach_open", False):
            self.close_attach_panel()
            return True
        for widget in Window.children:          # the first child is the top one
            if isinstance(widget, (GlassSheet, MediaViewer)) and not widget.closing:
                widget.dismiss()
                return True
            if isinstance(widget, AuroraScreen):
                return True                     # no leaving the first-run screens with the back key
        return False

    def frost_row(self, content, text, active, callback, height=54, tint=None, center=False):
        theme = THEMES[self.theme_index]
        btn = FrostButton(tint=tint or hex_color(theme["accent"])[:3], alpha=0.26 if active else 0.10,
                          marker=bool(active), text=("[b]" + mk(text) + "[/b]") if active else mk(text),
                          size_hint_y=None, height=dp(height), font_size=dp(15),
                          color=hex_color(theme["text"]), halign="center" if center else "left")
        btn.bind(on_release=callback)
        content.add_widget(btn)
        return btn

    def icon_row(self, content, icon, text, callback, height=56, active=False, tint=None):
        theme = THEMES[self.theme_index]
        accent = hex_color(theme["accent"])
        btn = IconRow(icon=icon, icon_rgba=(accent[0] * 0.55 + 0.45, accent[1] * 0.55 + 0.45, accent[2] * 0.55 + 0.45, 1.0),
                      tint=tint or accent[:3], alpha=0.24 if active else 0.10, size_hint_y=None, height=dp(height),
                      font_size=dp(16), color=hex_color(theme["text"]), text=("[b]" + mk(text) + "[/b]") if active else mk(text))
        btn.bind(on_release=callback)
        content.add_widget(btn)
        return btn

    def show_menu(self, *_):
        theme = THEMES[self.theme_index]
        accent = theme["accent"].lstrip("#")
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        sheet = GlassSheet(self, dotted_name(self.assistant_name or "S.A.I"), body,
                           anchor="menu", height=520)
        items = (("menu_chats", self.show_chats), ("menu_new", self.new_chat),
                 ("menu_library", self.show_library), ("menu_settings", self.show_settings), ("menu_about", self.show_about))
        icons = {"menu_chats": "chat", "menu_new": "plus", "menu_camera": "camera", "menu_library": "book", "menu_settings": "gear", "menu_about": "info"}
        for key, action in items:
            def go(inst, f=action):
                sheet.dismiss()
                Clock.schedule_once(lambda dt: f(), 0.14)
            self.icon_row(body, icons.get(key, "gear"), self.t(key), go, 60)
        body.add_widget(Widget())
        me_row = BoxLayout(orientation="horizontal", spacing=dp(12), size_hint_y=None, height=dp(64), padding=(dp(6), 0))
        me_btn = FrostButton(tint=hex_color(theme["accent"])[:3], alpha=0.08, radius=22, size_hint_y=None, height=dp(64),
                             font_size=dp(15), color=hex_color(theme["text"]), halign="left",
                             text="                " + mk(self.person_name() or self.t("title_me")))
        me_avatar = AvatarCircle(self, (self.person_name() or self.username or "?")[:1], size=(dp(42), dp(42)))
        me_btn.bind(pos=lambda *_: setattr(me_avatar, "pos", (me_btn.x + dp(12), me_btn.y + dp(11))))
        me_avatar.pos = (me_btn.x + dp(12), me_btn.y + dp(11))

        def open_me(inst):
            sheet.dismiss()
            Clock.schedule_once(lambda dt: self.open_section("me"), 0.14)
        me_btn.bind(on_release=open_me)
        me_wrap = FloatLayout(size_hint_y=None, height=dp(64))
        me_btn.size_hint = (1, 1)
        me_btn.pos_hint = {"x": 0, "y": 0}
        me_wrap.add_widget(me_btn)
        me_wrap.add_widget(me_avatar)
        body.add_widget(me_wrap)
        sheet.open()

    def _headphones_on(self):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            am = activity.getSystemService("audio")
            wanted = (3, 4, 7, 8, 11, 22, 26, 27)
            for dev in am.getDevices(2):
                if int(dev.getType()) in wanted:
                    return True
        except Exception:
            pass
        return False

    def sync_library(self):
        def job():
            try:
                result = self._json_call("GET", "/library", None, timeout=40)
                raw = str(result.get("data", ""))
                remote = json.loads(raw) if raw else []
            except Exception:
                return

            def apply(dt):
                changed = self.library.merge(remote if isinstance(remote, list) else [])
                if len(self.library.items) > len(remote) or changed:
                    self._library_push()
            Clock.schedule_once(apply, 0)
        threading.Thread(target=job, daemon=True).start()

    def _lib_set_filter(self, code, sheet_ref):
        self._lib_filter = code
        sheet_ref["s"].dismiss()
        Clock.schedule_once(lambda dt: self.show_library(), 0.15)

    def _last_ai_text(self):
        try:
            for m in reversed(self.chats.current().get("messages", [])):
                if m.get("role") != "user" and str(m.get("text", "")).strip():
                    return str(m["text"])
        except Exception:
            pass
        return ""

    def confirm_delete(self, chat_id):
        chat = self.chats.get(chat_id)
        if chat is None:
            return
        theme = THEMES[self.theme_index]
        content = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        content.add_widget(make_label(self.t("delete_ask").format(self.chat_title(chat)), 14,
                                      theme["text"], False))
        buttons = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        popup = self.make_popup(content, size_hint=(0.86, None), height=dp(190))

        def do_delete(*_):
            self.chats.delete_chat(chat_id)
            popup.dismiss()
            self.render_chat()
            if getattr(self, "chats_popup", None) is not None:
                self.chats_popup.dismiss()
            Clock.schedule_once(lambda dt: self.show_chats(), 0.2)

        buttons.add_widget(self.make_button(self.t("yes_delete"), do_delete, theme["accent2"], 48))
        buttons.add_widget(self.make_button(self.t("no"), lambda *_: popup.dismiss(),
                                            theme["accent"], 48))
        content.add_widget(buttons)
        popup.open()

    def show_about(self, *_):
        theme = THEMES[self.theme_index]
        body = BoxLayout(orientation="vertical", spacing=dp(10))
        body.add_widget(make_label(self.t("about_body"), 13, theme["text"], False))
        body.add_widget(make_label(self.t("about_chats").format(len(self.chats.chats)), 12, theme["accent"], False,
                                   size_hint_y=None, height=dp(28)))
        body.add_widget(make_label(self.t("about_version").format(APP_VERSION), 12, muted(), False, size_hint_y=None, height=dp(24)))
        news = make_label(self.t("about_new"), 12, theme["text"], False, halign="left", size_hint_y=None, height=dp(150))
        news.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
        body.add_widget(news)
        GlassSheet(self, self.t("about_title"), body, anchor="menu", height=560).open()

    def _note_autoregen(self):
        """The 'About me' note is written again once after an update and after a language change (marker file)."""
        try:
            key = APP_VERSION + "|" + self._lang_code()
            path = os.path.join(self.user_data_dir, "note_ver.txt")
            try:
                old = open(path, encoding="utf-8").read().strip()
            except Exception:
                old = ""
            if old == key or getattr(self, "_bio_busy", False) or not self.server_token.strip():
                return
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(key)
            if self.profile.note:
                self.refresh_profile_note()
        except Exception:
            save_crash("Note regeneration failed:\n" + traceback.format_exc())

    def set_language(self, code):
        if code in TEXTS:
            self.language = code
            self.save_settings()
            self.build_interface()
            Clock.schedule_once(lambda dt: self._note_autoregen(), 1.5)

    def set_theme(self, index):
        self.theme_index = index % len(THEMES)
        self.save_settings()
        self.update_colors()
        self.build_interface()

    def next_theme(self, *_):
        self.set_theme(self.theme_index + 1)

    def show_settings(self, *_):
        self.open_section("main")

    def refresh_profile_note(self):
        """Ask the server to write / update the short biography from the facts and the user's recent messages."""
        if getattr(self, "_bio_busy", False) or not self.server_token.strip():
            return
        if not self.profile.facts and not any(c.get("messages") for c in self.chats.chats):
            return
        facts = [f["text"] for f in self.profile.facts][-60:]
        messages = []
        for chat in self.chats.sorted_chats()[:12]:
            for m in chat.get("messages", [])[-12:]:
                if m.get("role") == "user":
                    text = " ".join(MEDIA_RE.sub("", str(m.get("text", ""))).replace(RETRY_MARK, "").split())
                    if len(text) >= 12 and not text.endswith("?"):
                        messages.append(text[:240])
        messages = messages[-30:]
        previous = self.profile.note
        self._bio_busy = True
        status = getattr(self, "_bio_status", None)
        if status is not None:
            status.text = self.t("profile_busy")

        def job():
            try:
                result = self._json_call("POST", "/profile/summarize", {
                    "facts": facts, "messages": messages, "previous": previous, "language": self._lang_code(), "name": self.person_name()}, timeout=90)
                note = str(result.get("note", "")).strip()
                error = ""
            except Exception as exc:
                note, error = "", self.friendly_error(exc)

            def done(dt):
                self._bio_busy = False
                if note:
                    self.profile.set_note(note)
                label = getattr(self, "_bio_label", None)
                status_label = getattr(self, "_bio_status", None)
                if label is not None and label.parent is not None:
                    if note:
                        label.text = note
                        label.color = hex_color(THEMES[self.theme_index]["text"])
                    if status_label is not None:
                        status_label.text = (self.t("profile_updated") + self.profile.note_time) if note else (self.t("profile_fail") + error)[:90]
            Clock.schedule_once(done, 0)

        threading.Thread(target=job, daemon=True).start()

    def open_section(self, section):
        old = getattr(self, "settings_popup", None)
        if old is not None:
            old.dismiss()
        theme = THEMES[self.theme_index]
        content = BoxLayout(orientation="vertical", spacing=dp(8))
        titles = {"main": "settings", "theme": "title_theme", "language": "title_lang",
                  "voice": "title_voice", "account": "title_account", "mode": "title_mode",
                  "profile": "title_profile", "me": "title_me", "apps": "title_apps", "security": "title_security", "messages": "title_messages", "diag": "title_diag", "wake": "title_wake"}

        def option(text, active, callback, height=54):
            self.frost_row(content, text, active, callback, height)

        if section == "main":
            main_scroll = ScrollView(do_scroll_x=False, bar_width=0)
            inner = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
            inner.bind(minimum_height=inner.setter("height"))
            main_scroll.add_widget(inner)
            real_content, content = content, inner
            for key, target in (("sec_profile", "profile"), ("sec_theme", "theme"), ("sec_mode", "mode"),
                                ("sec_lang", "language"), ("sec_voice", "voice"), ("sec_apps", "apps"), ("sec_security", "security"),
                                ("sec_messages", "messages"), ("sec_wake", "wake"), ("sec_account", "account"), ("sec_diag", "diag")):
                ic = {"profile": "user", "theme": "palette", "mode": "gear", "language": "globe", "voice": "mic", "apps": "grid",
                      "security": "lock", "messages": "bell", "wake": "mic", "account": "key", "diag": "doc"}[target]
                self.icon_row(content, ic, self.t(key), lambda inst, s=target: self.open_section(s), 54)
            self.icon_row(content, "bolt", self.t("live_title"),
                          lambda inst: (self.settings_popup.dismiss(), self.show_response(self.toggle_live())), 54, active=self.live_mode)
            real_content.add_widget(main_scroll)
            content = real_content
        elif section == "me":
            first, last = profile_person([f["text"] for f in self.profile.facts])
            row = BoxLayout(size_hint_y=None, height=dp(130))
            avatar = AvatarCircle(self, first or self.username or "?", size=(dp(110), dp(110)))
            row.add_widget(Widget())
            row.add_widget(avatar)
            row.add_widget(Widget())
            content.add_widget(row)
            self.frost_row(content, self.t("av_change") if os.path.exists(self.avatar_path()) else self.t("av_pick"), False,
                           lambda *_: self.pick_avatar(lambda: self.open_section("me")), 46, center=True)
            if os.path.exists(self.avatar_path()):
                self.frost_row(content, self.t("av_remove"), False,
                               lambda *_: (self.remove_avatar(), self.open_section("me")), 42, center=True)
            first_w, first_in = glass_input(self, self.t("pf_first"), first)
            last_w, last_in = glass_input(self, self.t("pf_last"), last)
            content.add_widget(first_w)
            content.add_widget(last_w)
            note = make_label("", 11, muted(), False, size_hint_y=None, height=dp(18))
            content.add_widget(note)

            def save_names(*_):
                f = " ".join(first_in.text.split())[:24]
                l = " ".join(last_in.text.split())[:30]
                if f:
                    self.profile.add("Номи ман " + f)
                if l:
                    self.profile.add("Насаби ман " + l)
                note.text = self.t("me_saved")
            self.frost_row(content, self.t("me_save"), True, save_names, 46, center=True)
            self.frost_row(content, self.t("me_about"), False, lambda *_: self.open_section("profile"), 46, center=True)
            content.add_widget(Widget())
        elif section == "profile":
            content.add_widget(make_label(self.t("profile_note"), 11, muted(), False, size_hint_y=None, height=dp(60)))
            scroll = ScrollView(do_scroll_x=False)
            note_label = make_label(self.profile.note or self.t("profile_empty"), 14,
                                    theme["text"] if self.profile.note else muted(), False,
                                    halign="left", valign="top", size_hint_y=None, padding=(dp(6), dp(6)))
            note_label.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
            note_label.bind(texture_size=lambda inst, ts: setattr(inst, "height", ts[1] + dp(16)))
            self._bio_label = note_label
            scroll.add_widget(note_label)
            content.add_widget(scroll)
            self._bio_status = make_label("", 11, muted(), False, size_hint_y=None, height=dp(20))
            if self.profile.note_time:
                self._bio_status.text = self.t("profile_updated") + self.profile.note_time
            content.add_widget(self._bio_status)
            wrap, fact_in = glass_input(self, self.t("profile_hint"), "", size=14)
            content.add_widget(wrap)

            def add_fact(*_):
                if fact_in.text.strip():
                    self.profile.add(fact_in.text)
                    fact_in.text = ""
                self.refresh_profile_note()
            fact_in.bind(on_text_validate=add_fact)
            self.frost_row(content, self.t("profile_add"), True, add_fact, 48, center=True)
            self.frost_row(content, self.t("profile_refresh"), False, lambda *_: self.refresh_profile_note(), 44, center=True)
            if self.profile.note:
                self.frost_row(content, self.t("profile_clear"), False,
                               lambda *_: (self.profile.clear_note(), self.open_section("profile")), 44, center=True)
            if self.server_token.strip() and (not self.profile.note or len(self.profile.facts) != self.profile.note_count):
                Clock.schedule_once(lambda dt: self.refresh_profile_note(), 0.4)
        elif section == "apps":
            content.add_widget(make_label(self.t("apps_header").format(a=self.assistant_name or "S.A.I"), 18, theme["text"], True,
                                          halign="left", size_hint_y=None, height=dp(64)))
            content.children[0].bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
            row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(48), spacing=dp(10))
            row.add_widget(Widget())
            master = PillSwitch(active=self.apps_master(), tint=hex_color(theme["accent"])[:3], size=(dp(76), dp(40)),
                                on_change=lambda v: (self.set_apps_master(v), Clock.schedule_once(lambda dt: self.open_section("apps"), 0.2)))
            row.add_widget(master)
            content.add_widget(row)
            if self.apps_master():
                content.add_widget(make_label(self.t("apps_which"), 12, muted(), False, halign="left", size_hint_y=None, height=dp(24)))
                content.add_widget(AppsPicker(self))
            else:
                content.add_widget(Widget())
        elif section == "messages":
            accent = hex_color(theme["accent"])[:3]
            built = self.msg_reader_built()
            granted = built and self.msg_access_granted()
            note = self.t("msg_note") + ("" if built else "\n\n" + self.t("msg_not_built"))
            lab = make_label(note, 12, muted(), False, halign="left", size_hint_y=None, height=dp(130))
            lab.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
            content.add_widget(lab)
            if built:
                st = make_label(self.t("msg_granted") if granted else self.t("msg_not_granted"), 13,
                                ok_color() if granted else danger_color(), True, halign="left", size_hint_y=None, height=dp(28))
                st.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
                content.add_widget(st)
                self.frost_row(content, self.t("msg_open_access"), False, lambda *_: self.msg_open_access_settings(), 50, center=True)
                self.frost_row(content, self.t("msg_open_app"), False, lambda *_: self.open_app_details(), 50, center=True)
                row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(56), spacing=dp(10))
                lbl = make_label(self.t("msg_switch"), 16, theme["text"], True, halign="left")
                lbl.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
                row.add_widget(lbl)
                row.add_widget(PillSwitch(active=self.msg_reader_on(), tint=accent, size=(dp(70), dp(36)),
                                          on_change=lambda v: self.msg_set_on(bool(v))))
                content.add_widget(row)
                content.add_widget(make_label(self.t("msg_mode_title"), 14, theme["text"], True, halign="left", size_hint_y=None, height=dp(24)))
                mrow = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(46), spacing=dp(8))
                cur = self.msg_mode()
                for mode_key, label_key in (("off", "msg_mode_off"), ("always", "msg_mode_always"), ("headphones", "msg_mode_hp")):
                    mb = FrostButton(tint=accent, alpha=0.30 if cur == mode_key else 0.10, marker=(cur == mode_key), text=self.t(label_key),
                                     font_size=dp(14), color=hex_color(theme["text"]), halign="center")
                    mb.bind(on_release=lambda inst, k=mode_key: (self.msg_set_mode(k), self.open_section("messages")))
                    mrow.add_widget(mb)
                content.add_widget(mrow)
                mnote = make_label(self.t("msg_mode_note"), 11, muted(), False, halign="left", size_hint_y=None, height=dp(48))
                mnote.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
                content.add_widget(mnote)
                self.frost_row(content, self.t("msg_notif_sys"), False, lambda *_: self.msg_open_notif_settings(), 46, center=True)
                self.frost_row(content, self.t("msg_clear"), False, lambda *_: (self.msg_clear(), self.open_section("messages")), 48,
                               tint=(1.0, 0.36, 0.42), center=True)
            content.add_widget(Widget())
        elif section == "diag":
            crash = self._peek_crash()
            info = "S.A.I " + APP_VERSION + "\n" + (self.t("diag_none") if not crash else self.t("diag_last"))
            head = make_label(info, 13, muted(), False, halign="left", size_hint_y=None, height=dp(46))
            head.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
            content.add_widget(head)
            box = ScrollView(do_scroll_x=False)
            body_label = Label(text=mk(crash[-1800:]) if crash else "", font_size=dp(11), color=hex_color(theme["text"]), halign="left",
                               valign="top", size_hint_y=None, markup=False)
            body_label.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
            body_label.bind(texture_size=lambda inst, ts: setattr(inst, "height", ts[1] + dp(10)))
            box.add_widget(body_label)
            content.add_widget(box)
            if crash:
                self.frost_row(content, self.t("diag_copy"), False, lambda *_: self._copy_text(crash[-4000:]), 48, center=True)
                self.frost_row(content, self.t("diag_share"), False, lambda *_: self.share_text(crash[-4000:]), 48, center=True)
        elif section == "security":
            accent = hex_color(theme["accent"])[:3]
            cfg = self._pin_cfg()
            row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(56), spacing=dp(10))
            row.add_widget(make_label(self.t("pin_title"), 17, theme["text"], True, halign="left"))
            row.children[0].bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))

            def toggled(value):
                if value:
                    def done(pin):
                        self.pin_set(pin)
                        Clock.schedule_once(lambda dt: self.open_section("security"), 0.1)
                    self.settings_popup.dismiss()
                    pad = PinPad(self, "set", on_done=done, on_cancel=lambda: self.open_section("security"))
                    Window.add_widget(pad)
                else:
                    self.settings_popup.dismiss()
                    def off():
                        self.pin_clear()
                        self.open_section("security")
                    pad = PinPad(self, "check", on_done=off, on_cancel=lambda: self.open_section("security"))
                    Window.add_widget(pad)
            row.add_widget(PillSwitch(active=self.pin_enabled(), tint=accent, size=(dp(70), dp(36)), on_change=toggled))
            content.add_widget(row)
            content.add_widget(make_label(self.t("pin_note"), 12, muted(), False, halign="left", size_hint_y=None, height=dp(56)))
            content.children[0].bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
            if self.pin_enabled():
                content.add_widget(make_label(self.t("pin_after"), 13, muted(), False, halign="left", size_hint_y=None, height=dp(26)))
                for sec, key in ((0, "pin_after_0"), (30, "pin_after_30"), (120, "pin_after_120"), (600, "pin_after_600")):
                    option(self.t(key), int(cfg.get("after", 30)) == sec,
                           lambda inst, v=sec: (cfg.__setitem__("after", v), self._pin_save(), self.open_section("security")), height=48)
                srow = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(52), spacing=dp(10))
                lab = make_label(self.t("pin_secure"), 14, theme["text"], False, halign="left")
                lab.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
                srow.add_widget(lab)
                srow.add_widget(PillSwitch(active=bool(cfg.get("secure")), tint=accent, size=(dp(70), dp(36)),
                                           on_change=lambda v: (cfg.__setitem__("secure", bool(v)), self._pin_save(), self.pin_apply_secure())))
                content.add_widget(srow)
                self.frost_row(content, self.t("pin_change"), False, lambda *_: toggled(True), 50, center=True)
            content.add_widget(Widget())
        elif section == "wake":
            self.build_wake_section(content)
        elif section == "mode":
            for key, code in (("mode_auto", "auto"), ("mode_dark", "dark"), ("mode_light", "light")):
                option(self.t(key), self.ui_mode == code,
                       lambda inst, c=code: self.choose_mode(c, self.settings_popup))
            content.add_widget(Widget())
        elif section == "theme":
            for i, item in enumerate(THEMES):
                option(item["name"], i == self.theme_index,
                       lambda inst, ix=i: self.choose_theme(ix, self.settings_popup))
            content.add_widget(Widget())
        elif section == "language":
            for label, code in (("Тоҷикӣ", "tg"), ("Русский", "ru"), ("English", "en")):
                option(label, self.language == code,
                       lambda inst, c=code: self.choose_language(c, self.settings_popup))
            content.add_widget(Widget())
        elif section == "voice":
            option(self.t("speak_on") if self.speak_enabled else self.t("speak_off"),
                   self.speak_enabled, self.toggle_speak)
            option(self.t("voice_engine_fish"), self.voice_engine == "fish", lambda inst: self.set_voice_engine("fish"))
            option(self.t("voice_engine_classic"), self.voice_engine == "classic", lambda inst: self.set_voice_engine("classic"))
            if self.voice_engine == "fish":
                option(self.t("voice_pick") + ": " + (self.fish_voice_name or self.t("voice_default")), False,
                       lambda inst: (self.settings_popup.dismiss(), Clock.schedule_once(lambda dt: self.show_voice_library(), 0.15)))
                option(self.t("myvoice_title") + (" \u2713" if self.my_voice_id else ""), False,
                       lambda inst: (self.settings_popup.dismiss(), Clock.schedule_once(lambda dt: self.show_my_voice(), 0.15)))
                option(self.t("voice_emotion_on") if self.voice_emotion else self.t("voice_emotion_off"),
                       self.voice_emotion, self.toggle_voice_emotion)
            else:
                for name in VOICES:
                    option(VOICE_LABELS.get(name, name), self.voice_profile == name,
                           lambda inst, n=name: self.choose_voice(n, self.settings_popup))
            content.add_widget(make_label(self.t("voice_note_fish" if self.voice_engine == "fish" else "voice_note"), 10, theme["accent2"]))
            content.add_widget(make_label(self.t("voice_hint"), 10, theme["accent2"]))
            content.add_widget(Widget())
        else:
            content.add_widget(make_label(self.t("acct_line").format(self.username or "-"), 15, theme["text"], True,
                                          size_hint_y=None, height=dp(36)))
            self.frost_row(content, self.t("acct_rename"), False, self.rename_assistant, 52)
            self.frost_row(content, self.t("acct_logout"), False, self.logout_account, 52)
            self.frost_row(content, self.t("acct_delete"), False, self.delete_account_ask, 52, tint=(1.0, 0.36, 0.42))
            content.add_widget(Widget())

        sheet_h = int(min(Window.height / dp(1) * 0.9, 760)) if section in ("apps", "security", "messages", "diag", "wake") else None
        self.settings_popup = GlassSheet(self, self.t(titles[section]), content, height=sheet_h,
                                         back=(lambda: self.open_section("main")) if section != "main" else None)
        self.settings_popup.open()

    def choose_theme(self, index, popup):
        self.theme_index = index
        self.save_settings()
        popup.dismiss()
        self.update_colors()
        Clock.schedule_once(lambda dt: self.build_interface(), 0.1)

    def choose_language(self, code, popup):
        popup.dismiss()
        Clock.schedule_once(lambda dt: self.set_language(code), 0.1)

    def _emotion_active(self):
        return getattr(self, "voice_engine", "fish") == "fish" and bool(getattr(self, "voice_emotion", True)) and self.speak_enabled

    @staticmethod
    def _row_glow(play_btn, on):
        """The row of the playing sample gets a brighter glass body and edge."""
        pick = getattr(play_btn, "_row_pick", None)
        if pick is None:
            return
        try:
            if not hasattr(pick, "_glow_base"):
                pick._glow_base = (pick._fr_a0, pick._fr_edge_c.a)
            base_a, base_edge = pick._glow_base
            pick._fr_a0 = min(0.92, base_a + 0.26) if on else base_a
            pick._fr_body_c.a = pick._fr_a0
            pick._fr_edge_c.a = 1.0 if on else base_edge
            pick._fr_edge_a = pick._fr_edge_c.a
        except Exception:
            pass

    def on_start(self):
        try:
            Window.bind(on_keyboard=self._on_back_key)
        except Exception:
            pass
        Clock.schedule_once(lambda dt: self.show_pending_errors(), 1.0)
        Clock.schedule_interval(self.chat_sync_tick, 10)
        Clock.schedule_interval(self._live_tick, 0.8)
        Clock.schedule_interval(self._msg_poll, 4.0)
        Clock.schedule_interval(self._net_tick, 5.0)
        Clock.schedule_once(lambda dt: self._wake_server(), 1.0)
        Clock.schedule_once(lambda dt: self._note_autoregen(), 8.0)
        if self.server_token.strip():
            Clock.schedule_once(lambda dt: self.pull_chats(), 3.0)
            Clock.schedule_once(lambda dt: self.refresh_session(), 5.0)
            Clock.schedule_once(lambda dt: self.sync_profile(), 6.0)
            Clock.schedule_once(lambda dt: self.sync_library(), 8.0)
        self.pin_apply_secure()
        if not self.onboarded or not self.server_token.strip():
            Clock.schedule_once(lambda dt: self.start_onboarding(), 0.5)
        elif self.pin_enabled():
            Clock.schedule_once(lambda dt: self.lock_now(), 0.2)           # the greeting comes after the PIN
        else:
            Clock.schedule_once(lambda dt: self.greet_user(), 1.8)

    def greet_user(self):
        """The AI writes a short, respectful welcome for the time of day when the app opens; it is shown and read aloud.
        No fixed offline phrases: if the server does not answer in time, nothing is said."""
        try:
            if getattr(self, "_ob_active", False) or not self.server_token.strip() or getattr(self, "_locked_pad", None) is not None:
                return
            now = datetime.now()
            if time.time() - getattr(self, "_last_greet", 0) < 3 * 3600:          # not at every return to the app
                return
            self._last_greet = time.time()
            recent = list(getattr(self, "_recent_greetings", []))[-3:]
            payload = {"name": (profile_person([f["text"] for f in self.profile.facts])[0] or ""), "language": self._lang_code(),
                       "now": now.strftime("%H:%M"), "weekday": now.strftime("%A"), "recent": recent}

            def job():
                try:
                    result = self._json_call("POST", "/greeting", payload, timeout=9)
                    text = str(result.get("greeting", "")).strip()
                except Exception:
                    save_crash("Greeting request failed:\n" + traceback.format_exc())
                    return
                if not text:
                    return

                def show(dt):
                    if getattr(self, "_ob_active", False):
                        return
                    self._recent_greetings = (recent + [text])[-3:]
                    if self.chat_placeholder:
                        self.notice = text
                        self.render_chat()
                    else:
                        self.append_bubble("jarvis", text)
                    if not self.app_paused:
                        self.speak_answer(text)
                Clock.schedule_once(show, 0)

            threading.Thread(target=job, daemon=True).start()
        except Exception:
            save_crash("Greeting failed:\n" + traceback.format_exc())

    def show_pending_errors(self):
        text = self.startup_error or read_last_crash()
        if not text and GLASS_ERRORS:
            text = "Glass style fallback:\n" + GLASS_ERRORS[0]
        if text:
            self.show_error_popup(text)

    def report_error(self, text):
        if text == self._last_err or self._err_count >= 3:
            return
        self._last_err = text
        self._err_count += 1
        Clock.schedule_once(lambda dt: self.show_error_popup(text), 0.2)

    def show_error_popup(self, text):
        try:
            box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(8))
            box.add_widget(TextInput(text=self.t("error_hint") + "\n\n" + text[-3500:], readonly=True, font_size=dp(10),
                                     background_color=(0.05, 0.05, 0.08, 1),
                                     foreground_color=(1, 0.85, 0.85, 1)))
            ok = Button(text="OK", size_hint_y=None, height=dp(44))
            box.add_widget(ok)
            pop = Popup(title=self.brand("JARVIS") + " error log", content=box, size_hint=(0.96, 0.9))
            ok.bind(on_release=pop.dismiss)
            pop.open()
        except Exception:
            pass

    def on_pause(self):
        self._paused_at = time.time()
        self.app_paused = True
        try:
            self.close_artifact()
            fg = os.path.join(self._files_dir(), "app_fg")
            if os.path.exists(fg):
                os.remove(fg)
        except Exception:
            pass
        if self.live_mode:
            self.toggle_live(False)
        if self._busy:
            self._hold_awake(True)
        self.update_pause()
        self.save_settings()
        return True

    def on_resume(self):
        self.app_paused = False
        self._wake_server()
        try:
            if self.pin_enabled() and getattr(self, "_locked_pad", None) is None:
                away = time.time() - getattr(self, "_paused_at", time.time())
                limit = float(self._pin_cfg().get("after", 30))
                if time.time() > getattr(self, "_external_until", 0) and away >= limit:
                    self.lock_now()
        except Exception:
            pass
        try:
            if time.time() - getattr(self, "_last_greet", 0) >= 3 * 3600 and not getattr(self, "_ob_active", False):
                Clock.schedule_once(lambda dt: self.greet_user(), 0.8)
        except Exception:
            pass
        self.clear_notification()
        self._hold_awake(False)
        self.update_pause()
        if getattr(self, "ui_mode", "auto") == "auto" and hasattr(self, "root_layout"):
            before = base.UI_LIGHT
            self.apply_ui_mode()
            if base.UI_LIGHT != before:                  # the phone switched between light and dark
                self.update_colors()
                self.build_interface()

    def on_stop(self):
        self.save_settings()
        self.tts.shutdown()
