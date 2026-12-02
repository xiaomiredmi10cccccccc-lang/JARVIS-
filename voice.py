"""Speech recognition, text to speech, the voice library and the wake word (part of JarvisApp: VoiceMixin).

Part of S.A.I (main.py was split into 10 files; see README).
"""

import json
import os
import re
import threading
import time
import traceback
import urllib.error
import urllib.request
import uuid
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from base import LocalizedError, SERVER_BASE, THEMES, android_available, clean_md, hex_color, microphone_permission_state, muted, request_microphone, save_crash
from ui import FrostButton, GlassSheet, IconButton, LiveOverlay, make_label, mk


# ==========================================================================
# VOICE LAYER
# ==========================================================================
class VoiceUnavailable(Exception):
    pass


try:
    import wake_audio  # калимаи бедоркунии шахсӣ: сабт ва санҷиш (бе wake_audio.py хомӯш мешавад)
except Exception:
    wake_audio = None


class SpeechRecognizer(object):
    """Records speech inside the app and sends it to the protected STT endpoint."""
    MAX_AUDIO_BYTES = 20 * 1024 * 1024

    def __init__(self, app):
        self.app = app
        self._recorder = None
        self._audio_path = None
        self._on_text = None
        self._on_error = None
        self._language = "tg"
        self._lock = threading.RLock()

    def is_supported(self):
        return android_available()

    def start(self, lang, prompt, on_text, on_error):
        if not android_available():
            raise VoiceUnavailable("Microphone recording works only on Android.")
        if not getattr(self.app, "server_token", "").strip():
            raise VoiceUnavailable("server_token_missing")

        with self._lock:
            if self._recorder is not None:
                raise VoiceUnavailable("Recording is already active.")

            recorder = None
            path = os.path.join(
                self.app.user_data_dir,
                "jarvis_voice_" + uuid.uuid4().hex + ".m4a",
            )
            try:
                from jnius import autoclass
                MediaRecorder = autoclass("android.media.MediaRecorder")
                recorder = MediaRecorder()
                # Android MediaRecorder constants: MIC=1, MPEG_4=2, AAC=3.
                recorder.setAudioSource(1)
                recorder.setOutputFormat(2)
                recorder.setAudioEncoder(3)
                recorder.setAudioSamplingRate(16000)
                recorder.setAudioEncodingBitRate(64000)
                recorder.setMaxDuration(30000)
                recorder.setOutputFile(path)
                recorder.prepare()
                recorder.start()
            except Exception as exc:
                if recorder is not None:
                    try:
                        recorder.release()
                    except Exception:
                        pass
                try:
                    if os.path.exists(path):
                        os.remove(path)
                except Exception:
                    pass
                raise VoiceUnavailable(str(exc))

            self._recorder = recorder
            self._audio_path = path
            self._on_text = on_text
            self._on_error = on_error
            self._language = lang if lang in ("tg", "ru", "en") else "tg"

    def cancel(self):
        """Stops recording and throws the clip away (nothing is sent to the server)."""
        with self._lock:
            recorder, path = self._recorder, self._audio_path
            self._recorder = self._audio_path = self._on_text = self._on_error = None
        if recorder is not None:
            for fn in (recorder.stop, recorder.release):
                try:
                    fn()
                except Exception:
                    pass
        try:
            if path and os.path.exists(path):
                os.remove(path)
        except Exception:
            pass

    def amplitude(self):
        recorder = self._recorder
        if recorder is None:
            return None
        try:
            return int(recorder.getMaxAmplitude())
        except Exception:
            return 0

    def stop(self):
        """Stop recording, then transcribe asynchronously without leaving the app."""
        with self._lock:
            recorder = self._recorder
            path = self._audio_path
            on_text = self._on_text
            on_error = self._on_error
            language = self._language
            self._recorder = None
            self._audio_path = None
            self._on_text = None
            self._on_error = None

        if recorder is None or not path:
            return False

        stopped = False
        try:
            recorder.stop()
            stopped = True
        except Exception:
            # Android can reject stop() if the clip is too short to encode.
            if on_error:
                on_error("no_speech")
        finally:
            try:
                recorder.release()
            except Exception:
                pass

        if not stopped:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except Exception:
                pass
            return False

        threading.Thread(
            target=self._transcribe,
            args=(path, language, on_text, on_error),
            daemon=True,
        ).start()
        return True

    def _transcribe(self, path, language, on_text, on_error):
        import ssl
        try:
            if not os.path.isfile(path):
                raise RuntimeError("audio_file_missing")
            size = os.path.getsize(path)
            if size <= 1024:
                raise RuntimeError("no_speech")
            if size > self.MAX_AUDIO_BYTES:
                raise RuntimeError("audio_too_large")

            with open(path, "rb") as audio_file:
                audio = audio_file.read()

            boundary = "----SAIBoundary" + uuid.uuid4().hex
            parts = []
            parts.append(
                ("--" + boundary + "\r\n"
                 'Content-Disposition: form-data; name="file"; filename="voice.m4a"\r\n'
                 "Content-Type: audio/mp4\r\n\r\n").encode("ascii")
                + audio + b"\r\n"
            )
            parts.append(
                ("--" + boundary + "\r\n"
                 'Content-Disposition: form-data; name="language"\r\n\r\n'
                 + language + "\r\n").encode("ascii")
            )
            parts.append(("--" + boundary + "--\r\n").encode("ascii"))
            body = b"".join(parts)
            url = SERVER_BASE + "/transcribe"
            headers = {
                "Content-Type": "multipart/form-data; boundary=" + boundary,
                "Authorization": "Bearer " + self.app.server_token,
                "Accept": "application/json",
            }
            request = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                import certifi
                context = ssl.create_default_context(cafile=certifi.where())
            except Exception:
                context = ssl.create_default_context()

            with urllib.request.urlopen(request, timeout=90, context=context) as response:
                result = json.loads(response.read().decode("utf-8"))
            text = result.get("text", "") if isinstance(result, dict) else ""
            text = text.strip() if isinstance(text, str) else ""
            if not text:
                raise RuntimeError("empty_transcription")
            if on_text:
                on_text(text)
        except urllib.error.HTTPError as exc:
            code = getattr(exc, "code", 0)
            if on_error:
                on_error("unauthorized" if code in (401, 403) else "transcription_http_%s" % code)
        except Exception as exc:
            detail = str(exc)
            if detail in ("no_speech", "audio_too_large", "audio_file_missing", "empty_transcription"):
                error = detail
            else:
                error = "network_error"
            if on_error:
                on_error(error)
        finally:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except Exception:
                pass


class SpeechSynthesizer(object):
    def __init__(self):
        self._tts = None
        self._init_status = None      # None = engine still starting, 0 = ready, other = failed
        self._listener = None

    def is_supported(self):
        return android_available()

    def _engine(self):
        if self._tts is None:
            from jnius import autoclass, PythonJavaClass, java_method
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            owner = self

            class InitListener(PythonJavaClass):
                __javainterfaces__ = ["android/speech/tts/TextToSpeech$OnInitListener"]
                __javacontext__ = "app"

                @java_method("(I)V")
                def onInit(self, status):
                    owner._init_status = int(status)

            self._init_status = None
            self._listener = InitListener()      # keep a reference, or it is garbage collected
            self._tts = TextToSpeech(PythonActivity.mActivity, self._listener)
        return self._tts

    def warm_up(self):
        if android_available():
            try:
                self._engine()
            except Exception:
                pass

    def speak(self, text, lang="ru", pitch=1.0):
        if not android_available():
            raise VoiceUnavailable("Speech synthesis works only on Android.")
        try:
            from jnius import autoclass
            Locale = autoclass("java.util.Locale")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            tts = self._engine()
            if self._init_status is None:
                return "starting"             # the engine is still starting: the caller tries again shortly
            if self._init_status != 0:
                self.shutdown()               # next attempt creates a fresh engine
                raise VoiceUnavailable("engine init failed (status %s); is a Text-to-Speech engine installed?"
                                       % self._init_status)
            result = "ok"
            try:
                tts.setPitch(float(pitch))
            except Exception:
                pass
            codes = []
            code = tts.setLanguage(Locale(lang))
            codes.append("%s=%s" % (lang, code))
            if code < 0:
                # the wanted language has no voice data: try Russian (for Tajik), the phone's own language, English
                for name in (() if lang == "tg" else ("default", "en")):     # Tajik is never read with another language's voice
                    loc = Locale.getDefault() if name == "default" else Locale(name)
                    code = tts.setLanguage(loc)
                    codes.append("%s=%s" % (name, code))
                    if code >= 0:
                        result = "fallback"
                        break
            if code < 0:
                raise VoiceUnavailable("no voice data installed (%s)" % ", ".join(codes))
            try:
                speak_code = tts.speak(text, TextToSpeech.QUEUE_FLUSH, autoclass("android.os.Bundle")(), "jarvis")
            except Exception:
                params = autoclass("java.util.HashMap")()
                params.put("utteranceId", "jarvis")
                speak_code = tts.speak(text, TextToSpeech.QUEUE_FLUSH, params)
            if speak_code != 0:
                return "starting"
            return result
        except VoiceUnavailable:
            raise
        except Exception as exc:
            raise VoiceUnavailable(str(exc))

    def stop(self):
        try:
            if self._tts is not None:
                self._tts.stop()
        except Exception:
            pass

    def shutdown(self):
        try:
            if self._tts is not None:
                self._tts.stop()
                self._tts.shutdown()
        except Exception:
            pass
        self._tts = None
        self._init_status = None


# Two Edge TTS voices: male and female. The stored value stays "JARVIS Classic"/"Aura"
# so saved settings keep working; the labels below are what the user sees.
VOICES = ("JARVIS Classic", "Aura")


VOICE_LABELS = {"JARVIS Classic": "Мардона / Мужской / Male", "Aura": "Занона / Женский / Female"}


# Server voice profile and Android TTS pitch (only used if the server voice fails).
VOICE_PROFILE_IDS = {"JARVIS Classic": "classic", "Aura": "aura"}


VOICE_LOCAL_PITCH = {"JARVIS Classic": 0.8, "Aura": 1.1}


MEDIA_RE = re.compile(r"\[\[(img|file):([^\]]+)\]\]")


RETRY_MARK = "[[retry]]"


def strip_media(text):
    return MEDIA_RE.sub("", str(text)).replace(RETRY_MARK, "").strip()


_FENCE_RE = re.compile(r"```([^\n`]*)\n(.*?)(?:```|\Z)", re.S)


_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")


EMOTION_RE = re.compile(r"\[(?:[A-Za-z][A-Za-z\- ]{1,30})\]")


MY_VOICE_SCRIPTS = {  # матнҳои захиравӣ барои сабти овоз (агар интернет набошад)
    "tg": ["Субҳ барвақт аз хоб мехезам ва ба кӯча баромада, ҳавои тозаро нафас мекашам. Дар назди хона дарахтони сабз ва гулҳои сурх мешукуфанд. Шумо имрӯз чӣ нақша доред? Ман мехоҳам рӯзи хубе гузаронам!",
           "Модарам барои хӯроки шом палав мепазад ва бӯи хуши он тамоми хонаро пур мекунад. Мо ҳама дар як дастурхон менишинем. Падарам чой мерезад ва ҳикояи хандаовар мекунад. Чӣ қадар хуш аст хонавода!",
           "Дар кӯҳҳо ҳаво хунук ва софу беғубор аст. Рӯдхона аз байни сангҳо шӯхона ҷорӣ мешавад. Мо дар лаби дарё нишастем ва нони гарм хӯрдем. Магар ин ҷой аз ҳама зеботар нест?",
           "Имрӯз ман китоби нав хондам, ки дар бораи сафар ба кишварҳои дур аст. Қаҳрамони асосӣ хеле ҷасур ва меҳрубон буд. Баъд аз хондан ба тиреза нигоҳ кардам ва шаби ситорабораро дидам. Чӣ осмони равшан!",
           "Бозор пур аз меваҳои ширин аст: себ, ангур, анор ва зардолу. Фурӯшанда бо табассум салом дод ва нархҳоро гуфт. Ман ним кило ангур харидам. Оё шумо ҳам анор дӯст медоред?",
           "Дирӯз дар мактаб дарси ҷолиб доштем ва муаллим дар бораи ситорагон нақл кард. Ҳамаи мо бодиққат гӯш мекардем. Баъд аз дарс бо дӯстон ба боғ рафтем. Ҳаво гарм буд ва ҳама хурсанд буданд.",
           "Шаби зимистон барф оҳиста меборад ва кӯча хомӯш аст. Ман дар хона дар назди тиреза чой менӯшам. Аз берун сафедии барф дурахшон менамояд. Чӣ оромии хуб, ҳамин тавр не?",
           "Дӯстам ба ман занг зад ва ба ҷашни рӯзи таваллуд даъват кард. Мо бо ҳам кулчаи калон пухтем ва шамъҳо афрӯхтем. Ҳама суруд хонданд ва ханданд. Ин рӯз хотираи фаромӯшнашаванда шуд!",
           "Қатор аз Душанбе ба самти кӯҳсор мерафт ва аз тиреза манзараи зебо намоён буд. Мусофирон оромона сӯҳбат мекарданд. Ман ба китобам нигоҳ кардам ва ба фикр рафтам. Сафари хуб аст!",
           "Ҳар саҳар ман як пиёла чойи гарм менӯшам ва ба хабарҳо гӯш медиҳам. Баъд ба кор меравам ва ба ҳамкорон салом мегӯям. Кори хуб ва муҳити меҳрубон рӯҳро болида мекунанд. Шумо чӣ гуна рӯзатонро оғоз мекунед?",
           "Дар баҳор ҳама чиз ранги нав мегирад: боғҳо сабз мешаванд ва паррандагон бармегарданд. Ман ба боғи шаҳр рафтам ва дар зери гули бодом нишастам. Ин лаҳза хеле ором ва хушнудӣ буд. Бигзор ҳамеша баҳор бошад!",
           "Телефони ман хеле муфид аст: он вақтро нишон медиҳад, ёдовар мешавад ва ба саволҳо ҷавоб медиҳад. Ман бо ёвари хуш сӯҳбат мекунам. Ташаккур, ки ба ман кӯмак мекунӣ. Рӯзат хайр бошад!"],
    "ru": ["Утром я просыпаюсь рано и выхожу на улицу подышать свежим воздухом. Возле дома цветут яркие цветы. Какие у вас планы на сегодня? Я хочу провести этот день хорошо!",
           "Мама готовит ужин, и запах разносится по всему дому. Мы садимся за стол всей семьёй. Папа наливает чай и рассказывает смешную историю. Как же приятно быть вместе!",
           "В горах воздух чистый и прохладный. Ручей весело бежит между камнями. Мы сели у воды и ели тёплый хлеб. Разве не прекрасное место?",
           "Сегодня я прочитал новую книгу о далёких путешествиях. Главный герой был смелым и добрым. Потом я посмотрел в окно и увидел звёздное небо. Какая ясная ночь!",
           "На рынке много сладких фруктов: яблоки, виноград, гранаты и абрикосы. Продавец улыбнулся и назвал цены. Я купил полкило винограда. А вы любите гранаты?",
           "Зимней ночью снег падает тихо, и на улице спокойно. Я пью чай у окна. Снаружи всё блестит белизной. Какая приятная тишина, правда?"],
    "en": ["I wake up early in the morning and step outside to breathe the fresh air. Bright flowers bloom near my house. What are your plans for today? I hope to spend a really good day!",
           "My mother cooks dinner and the lovely smell fills the whole house. We all sit at one table together. Dad pours the tea and tells a funny story. How good it is to be a family!",
           "The air in the mountains is cool and clear. The stream runs happily between the stones. We sat by the water and ate warm bread. Isn't this the most beautiful place?",
           "Today I read a new book about faraway journeys. The main hero was brave and kind. Then I looked out of the window and saw a sky full of stars. What a bright night!",
           "The market is full of sweet fruit: apples, grapes, pomegranates and apricots. The seller smiled and told me the prices. I bought half a kilo of grapes. Do you like pomegranates too?",
           "On a winter night the snow falls quietly and the street is calm. I drink tea by the window. Everything outside shines white. What a pleasant silence, don't you think?"],
}


def strip_emotion(text):
    """[sad] / [laughing] ... are instructions for the Fish voice only: never shown and never read by another voice."""
    text = re.sub(r"\s*【[^】]*】", "", str(text))  # нишонаҳои сарчашмаи 【5†URL】-ро тоза мекунем
    return re.sub(r"[ \t]{2,}", " ", EMOTION_RE.sub("", text)).strip() if "[" in text else text


def parse_blocks(text):
    """[("text", s) | ("code", lang, code) | ("table", rows) | ("img"|"file", path)] in the order they appear."""
    blocks = []

    def add_text(chunk):
        lines = chunk.split("\n")
        buf, i = [], 0
        while i < len(lines):
            line = lines[i]
            if ("|" in line and i + 1 < len(lines) and "|" in lines[i + 1]
                    and _TABLE_SEP_RE.match(lines[i + 1])):
                if buf:
                    add_plain("\n".join(buf))
                    buf = []
                rows = []
                while i < len(lines) and "|" in lines[i] and lines[i].strip():
                    if not _TABLE_SEP_RE.match(lines[i]):
                        cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                        rows.append(cells)
                    i += 1
                blocks.append(("table", rows))
                continue
            buf.append(line)
            i += 1
        if buf:
            add_plain("\n".join(buf))

    def add_plain(chunk):
        pos = 0
        for m in MEDIA_RE.finditer(chunk):
            if chunk[pos:m.start()].strip():
                blocks.append(("text", chunk[pos:m.start()].strip()))
            blocks.append((m.group(1), m.group(2).strip()))
            pos = m.end()
        if chunk[pos:].strip():
            blocks.append(("text", chunk[pos:].strip()))

    pos = 0
    text = str(text)
    for m in _FENCE_RE.finditer(text):
        add_text(text[pos:m.start()])
        blocks.append(("code", m.group(1).strip(), m.group(2).rstrip("\n")))
        pos = m.end()
    add_text(text[pos:])
    return blocks


def has_rich_blocks(text):
    return any(b[0] in ("code", "table") for b in parse_blocks(text))


def speech_text(text):
    """What is read aloud: no code and no tables, no Markdown signs."""
    parts = []
    for b in parse_blocks(text):
        if b[0] == "text":
            parts.append(clean_md(b[1]))
    return " ".join(" ".join(parts).split())


TAJIK_LETTERS = "ғӣқӯҳҷҒӢҚӮҲҶ"


def speech_lang_for(text, app_lang):
    """Language of a text for the phone voice: tg / ru / en (Tajik is never mixed up with Russian)."""
    if any(ch in TAJIK_LETTERS for ch in text):
        return "tg"
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return app_lang if app_lang in ("ru", "en") else "tg"
    cyr = sum(1 for ch in letters if "Ѐ" <= ch <= "ӿ")
    if cyr / float(len(letters)) > 0.5:
        if any(ch in "ыэщЫЭЩ" for ch in text) or app_lang == "ru":
            return "ru"
        return "tg" if app_lang == "tg" else "ru"
    return "en"


def split_speech_smart(text, short_max=500, short_sent=5, first_sent=2, group_chars=380, group_sent=4):
    """A short text (up to ~5 sentences) is read as ONE piece, so there is no pause between sentences. A longer one: the first piece is
    2 sentences (it starts quickly), then pieces of 4-5 sentences."""
    text = " ".join(str(text).replace("\r", "").split())
    sentences = [x.strip() for x in re.split(r"(?<=[.!?\u2026])\s+", text) if x.strip()]
    if not sentences:
        return []
    if len(text) <= short_max and len(sentences) <= short_sent:
        return [text]
    flat = []
    for sent in sentences:
        if len(sent) > 420:
            flat.extend(split_for_speech(sent, first=300, rest=300))
        else:
            flat.append(sent)
    chunks, cur, n = [], "", 0
    first_done = False
    for sent in flat:
        limit_sent = first_sent if not first_done else group_sent
        limit_chars = 220 if not first_done else group_chars
        if cur and (n >= limit_sent or len(cur) + 1 + len(sent) > limit_chars):
            chunks.append(cur)
            cur, n, first_done = "", 0, True
            limit_sent, limit_chars = group_sent, group_chars
        cur = (cur + " " + sent).strip()
        n += 1
    if cur:
        chunks.append(cur)
    return chunks


def split_for_speech(text, first=110, rest=190):
    """Cut a text into short pieces at sentence ends so that the first piece is ready quickly."""
    text = " ".join(str(text).replace("\r", "").split("\n"))
    parts = [p.strip() for p in re.split(r"(?<=[.!?…])\s+", text) if p.strip()]
    chunks, cur = [], ""
    for part in parts:
        limit = first if not chunks else rest
        while len(part) > limit * 1.4:
            cut = max(part.rfind(", ", 0, int(limit * 1.3)), part.rfind(" ", 0, int(limit * 1.3)))
            if cut < 30:
                cut = int(limit * 1.3)
            head, part = part[:cut + 1].strip(), part[cut + 1:].strip()
            if cur:
                chunks.append(cur)
                cur = ""
            chunks.append(head)
            limit = rest
        if cur and len(cur) + 1 + len(part) > limit:
            chunks.append(cur)
            cur = part
        else:
            cur = (cur + " " + part).strip()
    if cur:
        chunks.append(cur)
    return chunks


def wake_regex(name):
    """"Hey <name>" in the ways a speech recogniser may write it (Latin or Cyrillic, with or without dots and spaces)."""
    base = re.sub(r"[^0-9a-zа-яёғӣқӯҳҷ]", "", str(name).lower())
    parts = []
    if base:
        parts.append(r"[\s.\-]*".join(re.escape(ch) for ch in base))
    aliases = {"sai": ("сай", "сэй", "сае", "сай"), "jarvis": ("джарвис", "жарвис", "ярвис", "чарвис")}
    for key, values in aliases.items():
        if base == key or base in values:
            parts += [re.escape(v) for v in values]
    if not parts:
        return None
    return re.compile(r"^\W*(?:hey|hay|ok|okay|эй|ей|хей|ҳей|хэй|ҳой|окей)[\s,!.\-]+(?:" + "|".join(parts) + r")\b[\s,!.\-]*", re.IGNORECASE)


LIVE_STOP_WORDS = frozenset(("бас", "бас кун", "бас аст", "стоп", "хомӯш", "хомӯш шав", "қатъ кун", "тамом", "хватит", "стоп разговор",
                             "остановись", "достаточно", "выключи", "хватит разговаривать", "stop", "stop it", "enough", "that is all", "end"))



class VoiceMixin(object):
    """Methods of JarvisApp: Speech recognition, text to speech, the voice library and the wake word."""

    def _wake_server(self):
        """The free server sleeps when unused: a quiet ping wakes it while the user is still reading or typing."""
        def job():
            try:
                self._json_call("GET", "/health", None, timeout=60)
            except Exception:
                pass
        threading.Thread(target=job, daemon=True).start()

    def _say_then(self, text, go, max_wait=5.0):
        """Say a short sentence first, then run go() (used before another app takes the screen)."""
        state = {"done": False, "ev": None}

        def fire(*_):
            if state["done"]:
                return
            state["done"] = True
            try:
                go()
            except Exception:
                save_crash("Launch after speech failed:\n" + traceback.format_exc())
        state["ev"] = Clock.schedule_once(fire, max_wait)
        if not self.speak_enabled:
            if state["ev"] is not None:
                state["ev"].cancel()
            fire()
            return

        def play(path):
            if state["done"]:
                return
            if state["ev"] is not None:
                state["ev"].cancel()
            seconds = 1.8
            try:
                from jnius import autoclass
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                MediaPlayer = autoclass("android.media.MediaPlayer")
                File = autoclass("java.io.File")
                Uri = autoclass("android.net.Uri")
                player = MediaPlayer.create(PythonActivity.mActivity, Uri.fromFile(File(path)))
                seconds = max(0.6, player.getDuration() / 1000.0)
                self._server_speech_player = player
                player.start()
            except Exception:
                save_crash("Spoken confirmation failed:\n" + traceback.format_exc())
                seconds = 0.2
            state["ev"] = Clock.schedule_once(fire, min(seconds + 0.2, 4.5))

        def local():
            if state["ev"] is not None:
                state["ev"].cancel()
            self._speak_local_fallback(text)
            state["ev"] = Clock.schedule_once(fire, min(1.0 + len(text) * 0.07, 4.0))

        def job():
            path = None
            try:
                import hashlib
                import shutil
                folder = os.path.join(self.user_data_dir, "say_cache")
                os.makedirs(folder, exist_ok=True)
                tajik = self._wants_tajik_voice(text)
                key = hashlib.md5((("t" if tajik else self.voice_profile) + "|" + self._tts_sig() + "|" + text).encode("utf-8")).hexdigest()
                cached = os.path.join(folder, key + (".snd" if tajik else ".mp3"))
                if os.path.exists(cached) and os.path.getsize(cached) > 200:
                    path = cached
                elif self.server_token.strip():
                    fetched = self._tajik_speech_path(text, quiet=True) if tajik else self._edge_speech_path(text, quiet=True)
                    if fetched:
                        shutil.copy(fetched, cached)
                        path = cached
                        try:
                            os.remove(fetched)
                        except Exception:
                            pass
            except Exception:
                save_crash("Speech cache failed:\n" + traceback.format_exc())
            if path:
                Clock.schedule_once(lambda dt: play(path), 0)
            else:
                Clock.schedule_once(lambda dt: local(), 0)

        threading.Thread(target=job, daemon=True).start()

    def _hold_awake(self, on):
        """While an answer is still being prepared and the app is in the background, the phone is kept awake for at most 2 minutes."""
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Context = autoclass("android.content.Context")
            lock = getattr(self, "_wakelock", None)
            if on and lock is None:
                power = activity.getSystemService(Context.POWER_SERVICE)
                lock = power.newWakeLock(1, "sai:answer")                        # PARTIAL_WAKE_LOCK
                lock.acquire(120000)
                self._wakelock = lock
            elif not on and lock is not None:
                try:
                    if lock.isHeld():
                        lock.release()
                except Exception:
                    pass
                self._wakelock = None
        except Exception:
            self._wakelock = None

    def audio_toggle(self, card):
        """Play / pause a sent audio file with the phone's own player."""
        try:
            from jnius import autoclass
            cur = getattr(self, "_aplayer", None)
            if cur is not None and getattr(self, "_acard", None) is card:
                if cur.isPlaying():
                    cur.pause()
                    card.set_state(False)
                else:
                    cur.start()
                    card.set_state(True)
                    self._audio_tick_start()
                return
            self.audio_stop()
            self.stop_speaking()
            mp = autoclass("android.media.MediaPlayer")()
            mp.setDataSource(card.path)
            mp.prepare()
            mp.start()
            self._aplayer, self._acard = mp, card
            card.set_state(True, 0.0, "0:00 / " + self._fmt_ms(mp.getDuration()))
            self._audio_tick_start()
        except Exception:
            save_crash("Audio play failed:\n" + traceback.format_exc())
            self._media_notice(self.t("aud_fail"))

    def _audio_tick_start(self):
        ev = getattr(self, "_audio_ev", None)
        if ev is not None:
            ev.cancel()
        self._audio_ev = Clock.schedule_interval(self._audio_tick, 0.25)

    def _audio_tick(self, dt):
        mp, card = getattr(self, "_aplayer", None), getattr(self, "_acard", None)
        if mp is None or card is None:
            return False
        try:
            dur, pos = int(mp.getDuration()), int(mp.getCurrentPosition())
            playing = bool(mp.isPlaying())
            card.set_state(playing, (pos / float(dur)) if dur else 0.0, self._fmt_ms(pos) + " / " + self._fmt_ms(dur))
            if not playing and dur and pos >= dur - 300:
                self.audio_stop()
                return False
        except Exception:
            self.audio_stop()
            return False
        return True

    def audio_stop(self):
        ev = getattr(self, "_audio_ev", None)
        if ev is not None:
            ev.cancel()
            self._audio_ev = None
        mp, card = getattr(self, "_aplayer", None), getattr(self, "_acard", None)
        self._aplayer = self._acard = None
        if mp is not None:
            try:
                mp.stop()
                mp.release()
            except Exception:
                pass
        if card is not None:
            try:
                card.set_state(False, 0.0, "0:00")
            except Exception:
                pass

    def _transcribe_file(self, path):
        """Audio file -> text through the server (Whisper, Tajik included). Raises on failure."""
        import ssl
        size = os.path.getsize(path)
        if size > 19 * 1024 * 1024:
            raise LocalizedError(self.t("aud_big"))
        with open(path, "rb") as handle:
            audio = handle.read()
        name = os.path.basename(path).split("__", 1)[-1].replace('"', "_")
        low = name.lower()
        ctype = ("audio/mpeg" if low.endswith(".mp3") else "audio/wav" if low.endswith(".wav") else "audio/ogg" if low.endswith((".ogg", ".oga", ".opus"))
                 else "audio/flac" if low.endswith(".flac") else "audio/mp4")
        boundary = "----SAIAudio" + uuid.uuid4().hex
        body = (("--" + boundary + '\r\nContent-Disposition: form-data; name="file"; filename="' + name + '"\r\nContent-Type: ' + ctype + "\r\n\r\n").encode("utf-8")
                + audio + ("\r\n--" + boundary + '\r\nContent-Disposition: form-data; name="language"\r\n\r\n'
                          + (self.language if self.language in ("tg", "ru", "en") else "tg") + "\r\n--" + boundary + "--\r\n").encode("utf-8"))
        request = urllib.request.Request(SERVER_BASE + "/transcribe", data=body, method="POST", headers={
            "Content-Type": "multipart/form-data; boundary=" + boundary, "Authorization": "Bearer " + self.server_token, "Accept": "application/json"})
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = ssl.create_default_context()
        with urllib.request.urlopen(request, timeout=120, context=ctx) as response:
            result = json.loads(response.read().decode("utf-8"))
        text = str(result.get("text", "")).strip() if isinstance(result, dict) else ""
        if not text:
            raise LocalizedError(self.t("aud_empty"))
        return text

    def audio_transcribe(self, card):
        """The 'to text' button of an audio card: the text of the recording appears in the chat."""
        chat_id = self.chats.current_id
        card.to_text.disabled = True
        card.to_text.text = "..."

        def job():
            try:
                text = self._transcribe_file(card.path)
                Clock.schedule_once(lambda dt: self.add_chat_message(chat_id, "jarvis", self.t("aud_head") + "\n" + text), 0)
            except urllib.error.HTTPError as exc:
                msg = self.t("aud_login") if exc.code in (401, 403) else self.t("aud_fail")
                Clock.schedule_once(lambda dt: self.add_chat_message(chat_id, "jarvis", msg), 0)
            except Exception as exc:
                msg = self.friendly_error(exc)
                Clock.schedule_once(lambda dt: self.add_chat_message(chat_id, "jarvis", msg), 0)
            finally:
                def back(dt):
                    card.to_text.disabled = False
                    card.to_text.text = self.t("aud_text")
                Clock.schedule_once(back, 0)
        threading.Thread(target=job, daemon=True).start()

    def _audio_to_ai(self, chat_id, att, prompt):
        """An audio file is sent with the send button: it is turned into text; with an instruction the AI works with the text."""
        def job():
            try:
                text = self._transcribe_file(att["path"])
            except Exception as exc:
                msg = self.friendly_error(exc)
                Clock.schedule_once(lambda dt: (self._set_delivery(att.get("path"), "failed"), self._attachment_answer(chat_id, msg)), 0)
                return

            def next_step(dt):
                self._set_delivery(att.get("path"), "sent")
                self._send_ok()
                self._attachment_answer(chat_id, self.t("aud_head") + "\n" + text)
                if prompt:
                    self.command_input.text = prompt + ":\n" + text
                    Clock.schedule_once(lambda d2: self.send_command(), 0.4)
            Clock.schedule_once(next_step, 0)
        threading.Thread(target=job, daemon=True).start()

    # ---- delivery state of a sent picture/file and the retry button
    def _paint_delivery(self, label, state):
        label.text = self.t({"sending": "d_sending", "sent": "d_ok", "failed": "d_fail"}[state])
        label.color = {"sending": hex_color(muted()), "sent": hex_color("#7CE0A0"), "failed": hex_color("#FFB4B4")}[state]

    def _set_delivery(self, path, state):
        if not path:
            return
        if state != "sending":
            bar = self._delivery_bars.pop(path, None)
            if bar is not None:
                bar.stop()
                if bar.parent is not None:
                    bar.parent.remove_widget(bar)
        if not hasattr(self, "_delivery"):
            self._delivery = {}
        self._delivery[path] = state
        label = getattr(self, "_delivery_labels", {}).get(path)
        if label is not None:
            self._paint_delivery(label, state)

    # ------------------------------------------------------------------ Tajik voice: short pieces, text first
    def _tajik_stream(self, text):
        self._last_spoken = text
        self._tajik_gen = getattr(self, "_tajik_gen", 0) + 1
        gen = self._tajik_gen
        chunks = split_speech_smart(strip_media(text)[:3500])
        threading.Thread(target=self._stream_chunks, args=(chunks, self._tajik_speech_path, gen, None), daemon=True).start()

    def _edge_stream(self, text, force=False):
        self._last_spoken = text
        """Long ru/en text: read piece by piece (sentences), the next piece is made while the current one is spoken."""
        self._tajik_gen = getattr(self, "_tajik_gen", 0) + 1
        gen = self._tajik_gen
        chunks = split_speech_smart(strip_media(text)[:4000])

        def rest_by_phone(remaining):
            Clock.schedule_once(lambda dt: self._speak_local_fallback(" ".join(remaining), force), 0)
        threading.Thread(target=self._stream_chunks, args=(chunks, self._edge_speech_path, gen, rest_by_phone), daemon=True).start()

    def _edge_speech_path(self, text, quiet=False):
        """Blocking: one piece of text -> mp3 path from the server (None on failure)."""
        import ssl
        import tempfile
        try:
            try:
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except Exception:
                ctx = None
            payload = json.dumps(dict({"text": self._speech_prep(text)[:1200], "voice_profile": VOICE_PROFILE_IDS.get(self.voice_profile, "aura")}, **self._tts_extra()),
                                 ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(SERVER_BASE + "/speak", data=payload, method="POST",
                                         headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.server_token,
                                                  "Accept": "audio/mpeg"})
            with urllib.request.urlopen(req, timeout=60, context=ctx) as response:
                audio = response.read(15 * 1024 * 1024 + 1)
            if not audio or len(audio) > 15 * 1024 * 1024:
                raise RuntimeError("Audio is empty or too large")
            fd, path = tempfile.mkstemp(prefix="jarvis_speech_", suffix=".mp3")
            with os.fdopen(fd, "wb") as out:
                out.write(audio)
            return path
        except Exception as exc:
            save_crash("Speech piece failed:\n" + traceback.format_exc())
            if not quiet:
                detail = self.friendly_error(exc)
                Clock.schedule_once(lambda dt: self._note_server_speech_error(detail), 0)
            return None

    def _voice_ready(self):
        if self._busy:
            return
        if hasattr(self, "status_label"):
            self.status_label.text = self.t("ready")

    def speak_answer(self, answer):
        """Prefer server-generated speech; fall back to Android TTS if the server is unavailable."""
        if not self.speak_enabled or not answer:
            return
        text = self.brand(answer).strip()[:4000]
        if not text:
            return
        # Server speech/network work must run off the Kivy UI thread.
        if self.server_token.strip():
            threading.Thread(target=self._request_server_speech,
                             args=(text,), daemon=True).start()
        else:
            self._speak_local_fallback(text)

    def _speak_local_fallback(self, answer, force=False):
        """Use the Android TTS engine selected in system settings if server speech fails."""
        Clock.schedule_once(lambda dt: self._voice_ready(), 0)
        answer = strip_emotion(answer)
        if (not self.speak_enabled and not force) or not answer:
            return
        self._last_spoken = answer
        self._live_hold_until = time.monotonic() + 1.0 + len(answer) * 0.075      # the phone voice has no "finished" signal
        try:
            self.tts.stop()
            def attempt(_dt=None, tries=0):
                if not self.speak_enabled and not force:
                    return
                try:
                    result = self.tts.speak(answer[:4000], lang=speech_lang_for(answer, self.language),
                                           pitch=VOICE_LOCAL_PITCH.get(self.voice_profile, 1.0))
                    if result == "starting" and tries < 8:
                        Clock.schedule_once(lambda dt: attempt(dt, tries + 1), 0.5)
                except Exception as exc:
                    save_crash("Local speech fallback failed: " + str(exc))
                    if not self.tts_error_noted:
                        self.tts_error_noted = True
                        tajik = speech_lang_for(answer, self.language) == "tg"
                        self.show_response(self.t("tts_no_tajik" if tajik else "tts_failed_all"))
            Clock.schedule_once(attempt, 0.15)
        except Exception:
            save_crash("Could not schedule local speech fallback:\n" + traceback.format_exc())

    def deliver_answer(self, chat_id, answer):
        """Show a JARVIS answer. With server speech the words appear while they are spoken."""
        Clock.schedule_once(lambda dt: self._maybe_retitle(chat_id), 10)
        answer = self.brand(answer)
        raw_answer = answer
        answer = strip_emotion(answer)
        if RETRY_MARK not in str(answer):
            self._send_ok()
        if RETRY_MARK in str(answer):
            self.add_chat_message(chat_id, "jarvis", answer)       # an error with a Retry button: shown, not read aloud
            return
        if self.app_paused:                       # the user left the app: a notification instead of a voice
            self.add_chat_message(chat_id, "jarvis", clean_md(answer) if not has_rich_blocks(answer) else answer)
            return
        if has_rich_blocks(answer):
            # code / tables: shown at once; only the words around them are read, never the code itself
            self.add_chat_message(chat_id, "jarvis", answer)
            spoken = speech_text(raw_answer)[:4000]
            if spoken:
                self.speak_answer(spoken)
            return
        answer = clean_md(answer)
        text = strip_media(clean_md(raw_answer))[:4000]
        if self.speak_enabled and text and self.server_token.strip():
            threading.Thread(target=self._request_synced_speech,
                             args=(chat_id, answer, text), daemon=True).start()
        else:
            self.add_chat_message(chat_id, "jarvis", answer)
            self.speak_answer(answer)

    def stop_speaking(self, *_):
        self._tajik_gen = getattr(self, "_tajik_gen", 0) + 1      # also stops a running Tajik read-out
        try:
            self.tts.stop()
        except Exception:
            pass
        player = getattr(self, "_server_speech_player", None)
        if player is not None:
            try:
                player.stop()
                player.release()
            except Exception:
                pass
            self._server_speech_player = None
        self.set_orb_state("idle")

    def _request_server_speech(self, text, force=False):
        import ssl
        import tempfile
        if self._wants_tajik_voice(text):
            self._tajik_stream(text)
            return
        if len(text) > 320:
            self._edge_stream(text, force)
            return
        url = SERVER_BASE + "/speak"
        payload = json.dumps(dict({"text": self._speech_prep(text), "voice_profile": VOICE_PROFILE_IDS.get(self.voice_profile, "aura")}, **self._tts_extra()), ensure_ascii=False).encode("utf-8")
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
                         "Accept": "audio/mpeg"})
            with urllib.request.urlopen(req, timeout=75, context=ctx) as response:
                audio = response.read(15 * 1024 * 1024 + 1)
            if not audio or len(audio) > 15 * 1024 * 1024:
                raise RuntimeError("Audio is empty or too large")
            fd, path = tempfile.mkstemp(prefix="jarvis_speech_", suffix=".mp3")
            with os.fdopen(fd, "wb") as out:
                out.write(audio)
            Clock.schedule_once(lambda dt: self._play_server_audio(path), 0)
        except urllib.error.HTTPError as exc:
            detail = self.friendly_error(exc)
            save_crash("Server speech error: " + detail)
            Clock.schedule_once(lambda dt: self._note_server_speech_error(detail), 0)
            Clock.schedule_once(lambda dt: self._speak_local_fallback(text, force), 0)
        except Exception as exc:
            save_crash("Server speech failed:\n" + traceback.format_exc())
            detail = self.friendly_error(exc)
            Clock.schedule_once(lambda dt: self._note_server_speech_error(detail), 0)
            Clock.schedule_once(lambda dt: self._speak_local_fallback(text, force), 0)

    def _wants_tajik_voice(self, text):
        """Tajik text is read by the Tajik voice service (Edge has no Tajik voice) when its address is set."""
        if not self.server_token.strip():
            return False
        if any(ch in "ғӣқӯҳҷҒӢҚӮҲҶ" for ch in text):
            return True
        letters = [ch for ch in text if ch.isalpha()]
        cyr = sum(1 for ch in letters if "\u0400" <= ch <= "\u04ff")
        russian_only = any(ch in "ыэЫЭ" for ch in text)
        return self.language == "tg" and bool(letters) and cyr / float(len(letters)) > 0.6 and not russian_only

    def _tajik_speech_path(self, text, quiet=False):
        """Blocking: ask the Tajik voice service for a WAV file. Returns its path, or None on any failure."""
        import hashlib
        import ssl
        import tempfile
        cache_file = None
        if len(text) <= 90:                                  # short phrases (greetings, confirmations) are kept on the phone
            try:
                folder = os.path.join(self.user_data_dir, "tts_cache")
                os.makedirs(folder, exist_ok=True)
                cache_file = os.path.join(folder, hashlib.md5((self._tts_sig() + "|" + text.strip().lower()).encode("utf-8")).hexdigest() + ".snd")
                if os.path.exists(cache_file) and os.path.getsize(cache_file) > 1000:
                    return cache_file
            except Exception:
                cache_file = None
        try:
            try:
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except Exception:
                ctx = None
            payload = json.dumps(dict({"text": self._speech_prep(text)[:1500], "language": "tg"}, **self._tts_extra()), ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(SERVER_BASE + "/speak", data=payload, method="POST",
                                         headers={"Content-Type": "application/json",
                                                  "Authorization": "Bearer " + self.server_token})
            with urllib.request.urlopen(req, timeout=90, context=ctx) as response:
                audio = response.read(30 * 1024 * 1024)
            is_wav = audio[:4] == b"RIFF"
            if not audio or not (is_wav or audio[:3] == b"ID3" or (len(audio) > 2 and audio[0] == 0xFF and (audio[1] & 0xE0) == 0xE0)):
                raise RuntimeError("not an audio file")
            if cache_file:
                try:
                    with open(cache_file, "wb") as out:
                        out.write(audio)
                    return cache_file
                except Exception:
                    pass
            fd, path = tempfile.mkstemp(prefix="jarvis_tg_", suffix=".wav" if is_wav else ".mp3")
            with os.fdopen(fd, "wb") as out:
                out.write(audio)
            return path
        except Exception as exc:
            save_crash("Tajik voice failed:\n" + traceback.format_exc())
            if not quiet:
                detail = self.friendly_error(exc)
                Clock.schedule_once(lambda dt: self._note_tajik_voice_error(detail), 0)
            return None

    def _note_tajik_voice_error(self, detail):
        if getattr(self, "tajik_voice_error_noted", False):
            return
        self.tajik_voice_error_noted = True
        try:
            self.show_response(self.t("tajik_voice_failed") + "\n" + detail)
        except Exception:
            pass

    def _note_server_speech_error(self, detail):
        """Tell the user (once per launch) why the Edge voice was replaced by the phone voice."""
        if getattr(self, "server_speech_error_noted", False):
            return
        self.server_speech_error_noted = True
        try:
            self.show_response(self.t("edge_unavailable").format(detail))
        except Exception:
            pass

    def _play_server_audio(self, path):
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            MediaPlayer = autoclass("android.media.MediaPlayer")
            File = autoclass("java.io.File")
            Uri = autoclass("android.net.Uri")
            player = MediaPlayer.create(PythonActivity.mActivity, Uri.fromFile(File(path)))
            if player is None:
                raise VoiceUnavailable("Could not open generated speech audio")
            old_player = getattr(self, "_server_speech_player", None)
            if old_player is not None:
                try:
                    old_player.stop()
                    old_player.release()
                except Exception:
                    pass
            self._server_speech_player = player
            player.start()
            self._voice_ready()
            return True
        except Exception:
            save_crash("Server audio playback failed:\n" + traceback.format_exc())
            try:
                os.remove(path)
            except Exception:
                pass
            return False

    def toggle_speak(self, *_):
        self.speak_enabled = not self.speak_enabled
        self.tts_error_noted = False
        self.save_settings()
        self.open_section("voice")

    def toggle_listening(self):
        if self.orb_state == "listening":
            self.stop_listening()
            return
        state = microphone_permission_state()
        if state in ("granted", "not_android"):
            self.start_listening()
        else:
            request_microphone(
                lambda granted: Clock.schedule_once(lambda dt: self.on_mic_permission(granted), 0))

    def on_mic_permission(self, granted):
        if granted:
            self.start_listening()
        else:
            self.show_response(self.t("mic_denied"))

    def start_listening(self):
        if not self.server_token.strip():
            self.show_response(self.t("server_missing"))
            return
        if not self.speech.is_supported():
            self.show_response(self.t("stt_unavailable"))
            return
        try:
            self.set_orb_state("listening", 30.0)
            self.speech.start(
                self.language, self.t("listen_prompt"),
                lambda text: Clock.schedule_once(lambda dt: self.on_speech_text(text), 0),
                lambda err: Clock.schedule_once(lambda dt: self.on_speech_error(err), 0))
            # Keep recording bounded; the mic button can stop it earlier.
            self._mic_timeout = Clock.schedule_once(lambda dt: self.stop_listening(), 30.0)
            self._vad_begin()
        except VoiceUnavailable as exc:
            self.set_orb_state("idle")
            if str(exc) == "server_token_missing":
                self.show_response(self.t("server_missing"))
            else:
                save_crash("start_listening failed: " + str(exc))
                self.show_response(self.t("stt_unavailable"))
        except Exception:
            self.set_orb_state("idle")
            save_crash("start_listening failed:\n" + traceback.format_exc())
            self.show_response(self.t("stt_failed"))

    def _vad_begin(self):
        """Listens to the microphone level: the recording ends by itself when the user stops speaking."""
        self._vad_end()
        self._vad = {"t0": time.monotonic(), "base": [], "thr": 2500, "speech": False, "hi": 0, "quiet": None}
        self._vad_ev = Clock.schedule_interval(self._vad_tick, 0.1)

    def _vad_end(self):
        ev = getattr(self, "_vad_ev", None)
        if ev is not None:
            try:
                ev.cancel()
            except Exception:
                pass
        self._vad_ev = None

    def _vad_tick(self, dt):
        if self.orb_state != "listening":
            self._vad_end()
            return False
        amp = self.speech.amplitude()
        if amp is None:
            self._vad_end()
            return False
        v = self._vad
        now = time.monotonic()
        elapsed = now - v["t0"]
        if elapsed < 0.6:                                   # the first moments set what "quiet" sounds like here
            v["base"].append(amp)
            if elapsed >= 0.5 and v["base"]:
                v["thr"] = max(2200, 2.6 * (sum(v["base"]) / len(v["base"])))
            return True
        if amp > v["thr"]:
            v["hi"] += 1
            v["quiet"] = None
            if v["hi"] >= 2:
                v["speech"] = True
        else:
            v["hi"] = 0
            if v["speech"]:
                if v["quiet"] is None:
                    v["quiet"] = now
                elif now - v["quiet"] >= 1.3:               # silence after speech: the sentence is finished
                    self._vad_end()
                    self.stop_listening()
                    return False
        if not v["speech"] and elapsed > 9.0:               # nobody spoke: nothing is sent
            self._vad_end()
            timeout = getattr(self, "_mic_timeout", None)
            if timeout is not None:
                try:
                    timeout.cancel()
                except Exception:
                    pass
                self._mic_timeout = None
            self.speech.cancel()
            self.set_orb_state("idle")
            if self.live_mode:
                self._live_fail += 1
                if self._live_fail >= 3:
                    self.show_response(self.toggle_live(False))
            return False
        return True

    def stop_listening(self):
        self._vad_end()
        timeout = getattr(self, "_mic_timeout", None)
        if timeout is not None:
            try:
                timeout.cancel()
            except Exception:
                pass
            self._mic_timeout = None
        try:
            self.speech.stop()
            self.set_orb_state("thinking")
            self.busy_start("think")
        except Exception:
            self.set_orb_state("idle")
            save_crash("stop_listening failed:\n" + traceback.format_exc())
            self.show_response(self.t("stt_failed"))

    def toggle_live(self, on=None):
        """Live conversation: after every answer the microphone opens again by itself, until the user says stop."""
        self.live_mode = (not self.live_mode) if on is None else bool(on)
        self._live_fail = 0
        self._live_ready_at = None
        try:
            overlay = getattr(self, "_live_overlay", None)
            if self.live_mode and overlay is None:
                self._live_overlay = LiveOverlay(self)
                Window.add_widget(self._live_overlay)
            elif not self.live_mode and overlay is not None:
                overlay.close()
                self._live_overlay = None
        except Exception:
            save_crash("Live screen failed:\n" + traceback.format_exc())
        footer = getattr(self, "footer_label", None)
        if footer is not None:
            footer.text = self.t("online") + "  \u2022  " + THEMES[self.theme_index]["name"] + ("  \u2022  LIVE" if self.live_mode else "")
        return self.t("live_on" if self.live_mode else "live_off")

    def stop_live(self):
        self.stop_speaking()
        self.show_response(self.toggle_live(False))

    def _live_tick(self, dt):
        if not getattr(self, "live_mode", False):
            return
        if not self.server_token.strip() or self.app_paused:
            if self.app_paused:
                self.toggle_live(False)
            return
        player = getattr(self, "_server_speech_player", None)
        try:
            playing = bool(player is not None and player.isPlaying())
        except Exception:
            playing = False
        busy = (self._busy or self.orb_state != "idle" or self._stream_active or playing or self.open_popups
                or time.monotonic() < getattr(self, "_live_hold_until", 0)
                or self.command_input.text.strip() or getattr(self, "_pending_attachment", None))
        if busy:
            self._live_ready_at = None
            return
        if self._live_ready_at is None:
            self._live_ready_at = time.monotonic() + 1.2            # a short pause, so the microphone does not hear the end of the answer
            return
        if time.monotonic() < self._live_ready_at:
            return
        self._live_ready_at = None
        self.toggle_listening()

    def on_speech_text(self, text):
        self.set_orb_state("idle")
        try:
            wake = wake_regex(self.assistant_name)
            m = wake.match(str(text).strip()) if wake else None
        except Exception:
            m = None
        if m:                                                    # "Hey <name> ...": live conversation starts
            rest = str(text).strip()[m.end():].strip()
            if not self.live_mode:
                self.toggle_live(True)
            if not rest:
                self.busy_stop()
                self.deliver_answer(self.chats.current_id, self.t("wake_reply"))
                return
            text = rest
        if self.live_mode:
            words = " ".join(re.findall(r"\w+", str(text).lower()))
            if words in LIVE_STOP_WORDS:
                self.busy_stop()
                self.show_response(self.toggle_live(False))
                return
            if words and self._is_echo(words):
                self.busy_stop()                              # the microphone heard the assistant's own voice
                return
            if not words:
                self.busy_stop()
                self._live_fail += 1
                if self._live_fail >= 3:
                    self.show_response(self.toggle_live(False))
                return
            self._live_fail = 0
        if not text.strip():
            self.show_response(self.t("stt_failed"))
            return
        self.command_input.text = text
        self.send_command()

    def on_speech_error(self, err):
        self.set_orb_state("idle")
        if self.live_mode:
            self.busy_stop()
            self._live_fail += 1
            if self._live_fail >= 3:
                self.show_response(self.toggle_live(False))
            return
        if err == "unauthorized":
            self.show_response(self.t("server_missing"))
        elif err in ("network_error", "transcription_http_502", "transcription_http_503"):
            self.show_response(self.t("server_error"))
        elif err != "cancelled":
            self.show_response(self.t("stt_failed") + " (" + str(err)[:50] + ")")

    def msg_speak_on(self):
        return os.path.exists(os.path.join(self.user_data_dir, "msg_speak"))

    def msg_set_speak(self, on):
        flag = os.path.join(self.user_data_dir, "msg_speak")
        try:
            if on:
                open(flag, "w").close()
            elif os.path.exists(flag):
                os.remove(flag)
        except Exception:
            pass

    # ----- калимаи бедоркунии шахсӣ: сабти ном ва санҷиш (ҳоло бе service-и паси парда) -----
    def _wake_model(self):
        # Модели шахсиро як маротиба месозем ва аз файл мехонем. None = ин нусха бе қисми Java сохта шудааст.
        if wake_audio is None or not wake_audio.available():
            return None
        model = getattr(self, "_wake_m", None)
        if model is None:
            model = wake_audio.WakeModel(self.user_data_dir)
            model.load()
            self._wake_m = model
        return model

    def _wake_ready(self):
        model = self._wake_model()
        try:
            return bool(model is not None and model.core is not None and model.core.isReady())
        except Exception:
            return False

    def _wake_say(self, text):
        self._wk_msg = text
        label = getattr(self, "_wk_status", None)
        if label is not None and label.parent is not None:
            label.text = mk(text)

    def build_wake_section(self, content):
        theme = THEMES[self.theme_index]
        scroll = ScrollView(do_scroll_x=False, bar_width=0)
        box = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        scroll.add_widget(box)
        content.add_widget(scroll)

        def note(text, size, color, height):
            lab = make_label(text, size, color, False, halign="left", size_hint_y=None, height=dp(height))
            lab.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
            box.add_widget(lab)
            return lab

        note(self.t("wake_intro"), 12, muted(), 96)
        model = self._wake_model()
        if model is None:
            note(self.t("wake_na"), 13, theme["accent"], 70)
            return
        ready = self._wake_ready()
        note((self.assistant_name or "S.A.I") + ": " + (self.t("wake_ready") if ready else self.t("wake_none")), 15, theme["text"], 30)
        status = make_label(getattr(self, "_wk_msg", ""), 13, theme["accent"], False, halign="center", size_hint_y=None, height=dp(96))
        status.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
        self._wk_status = status
        box.add_widget(status)
        self.frost_row(box, self.t("wake_rerec") if ready else self.t("wake_rec"), not ready,
                       lambda *_: self._wake_start("enroll"), 54, center=True)
        if ready:
            self.frost_row(box, self.t("wake_test"), True, lambda *_: self._wake_start("test"), 54, center=True)
            note(self.t("wake_sens"), 13, muted(), 24)
            try:
                current = float(model.core.getSensitivity())
            except Exception:
                current = 0.5
            for key, value in (("wake_s_low", 0.2), ("wake_s_mid", 0.5), ("wake_s_high", 0.8)):
                self.frost_row(box, self.t(key), abs(current - value) < 0.15,
                               lambda inst, v=value: (model.set_sensitivity(v), self.open_section("wake")), 44, center=True)
            self.frost_row(box, self.t("wake_delete"), False,
                           lambda *_: (model.delete(), setattr(self, "_wake_m", None), setattr(self, "_wk_msg", ""), self.open_section("wake")),
                           46, center=True, tint=(1.0, 0.36, 0.42))

    def _wake_start(self, mode):
        if getattr(self, "_wk_busy", False):
            return
        if getattr(getattr(self, "speech", None), "_recorder", None) is not None:
            self._wake_say(self.t("wake_busy_mic"))
            return

        def go(granted):
            if not granted:
                Clock.schedule_once(lambda dt: self._wake_say(self.t("wake_nomic")), 0)
                return
            self._wk_busy = True
            threading.Thread(target=self._wake_job, args=(mode,), daemon=True).start()
        if microphone_permission_state() in ("granted", "not_android"):
            go(True)
        else:
            request_microphone(go)

    def _wake_job(self, mode):
        def say(text):
            Clock.schedule_once(lambda dt, t=text: self._wake_say(t), 0)
        model = self._wake_model()
        refresh = False
        try:
            if model is None:
                return
            if mode == "test":
                say(self.t("wake_test_say"))
                time.sleep(0.5)
                score, hit = model.test(3)
                thr = float(model.core.getEffectiveThreshold())
                say((self.t("wake_hit") if hit else self.t("wake_miss")).format(s="%.1f" % score, t="%.1f" % thr))
                return
            model.start_enrollment()
            total, have, tries = 5, 0, 0
            while have < total and tries < 12:
                say(self.t("wake_say").format(i=have + 1, n=total))
                time.sleep(0.6)
                code = model.add_name(2.5)
                tries += 1
                if code == "ok":
                    have += 1
                else:
                    say(self.t({"too_short": "wake_short", "too_long": "wake_long"}.get(code, "wake_nospeech")))
                    time.sleep(1.2)
            if have < 3:
                say(self.t("wake_done_weak"))
                return
            say(self.t("wake_other"))
            time.sleep(1.0)
            model.add_other_speech(15)
            report = model.finish()
            for _ in range(2):  # a recording that does not fit the others is dropped
                fit = report.get("fit") or []
                if len(fit) <= 3:
                    break
                median = sorted(fit)[len(fit) // 2]
                worst = max(range(len(fit)), key=lambda k: fit[k])
                if fit[worst] <= 1.6 * median:
                    break
                model.drop_name(worst)
                report = model.finish()
            if not report.get("ok"):
                say(self.t("wake_done_weak"))
                return
            model.save()
            refresh = True
            if report["others"] < 5:
                msg = self.t("wake_done_mid")
            elif report["separable"]:
                msg = self.t("wake_done_good")
            else:
                msg = self.t("wake_done_weak")
            say(msg)
        except Exception as exc:
            save_crash("Wake word failed:\n" + traceback.format_exc())
            say(self.t("wake_err").format(e=str(exc)[:80]))
        finally:
            self._wk_busy = False
            if refresh:
                def again(dt):
                    label = getattr(self, "_wk_status", None)
                    if label is not None and label.parent is not None:
                        self.open_section("wake")
                Clock.schedule_once(again, 0.3)

    # ------------------------------------------------------------ "My voice": the user's own voice reads the answers
    def show_my_voice(self):
        theme = THEMES[self.theme_index]
        tint = hex_color(theme["accent"])[:3]
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        scroll = ScrollView(do_scroll_x=False)
        inner = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        inner.bind(minimum_height=inner.setter("height"))
        scroll.add_widget(inner)
        body.add_widget(scroll)
        ref = {"consent": False, "path": "", "t0": 0.0, "rec": None}
        self._mv = ref
        info = make_label(self.t("myvoice_info"), 12, muted(), False, size_hint_y=None, height=dp(96), halign="left")
        info.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
        inner.add_widget(info)
        pool = MY_VOICE_SCRIPTS.get(self.language, MY_VOICE_SCRIPTS["tg"])  # матнҳои захиравӣ барои забони ҷорӣ
        sample = Label(text=self._mv_pick_script(pool), font_size=dp(14), color=hex_color(theme["text"]), halign="left", valign="top",
                       size_hint_y=None, height=dp(150))  # Label-и оддӣ (на make_label): он text_size-ро аз баландии худ намегирад ва ҳалқаи беохир намешавад
        sample.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))  # паҳнои матн = паҳнои хат, баландӣ озод
        sample.bind(texture_size=lambda inst, ts: setattr(inst, "height", max(dp(60), ts[1] + dp(12))))  # баландии хат аз баландии воқеии матн (як маротиба, бе афзоиш)
        inner.add_widget(sample)  # матнро ба саҳифа мегузорем
        ref["sample"] = sample  # онро ба ёд мегирем, то тугмаи «Матни нав» иваз карда тавонад
        new_text_btn = FrostButton(tint=tint, alpha=0.12, text=mk(self.t("myvoice_newtext")), font_size=dp(13), size_hint_y=None,
                                   height=dp(44), color=hex_color(theme["text"]))  # тугмаи «Матни нав»
        new_text_btn.bind(on_release=lambda inst: self._mv_new_text())  # пахш: матни нав аз AI меояд
        inner.add_widget(new_text_btn)  # тугмаро ба саҳифа мегузорем
        ref["status"] = make_label("", 12, theme["accent"], False, size_hint_y=None, height=dp(44), halign="center")
        ref["status"].bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
        inner.add_widget(ref["status"])

        def consent_text():
            return ("\u2611 " if ref["consent"] else "\u2610 ") + self.t("myvoice_consent")

        consent = FrostButton(tint=tint, alpha=0.12, text=mk(consent_text()), font_size=dp(13), size_hint_y=None, height=dp(64),
                              color=hex_color(theme["text"]))

        def toggle_consent(*_):
            ref["consent"] = not ref["consent"]
            consent.text = mk(consent_text())
        consent.bind(on_release=toggle_consent)
        inner.add_widget(consent)
        rec_btn = FrostButton(tint=(1.0, 0.42, 0.48), alpha=0.22, text=mk(self.t("myvoice_rec")), font_size=dp(15), size_hint_y=None,
                              height=dp(54), color=hex_color(theme["text"]))
        rec_btn.bind(on_release=lambda inst: self._mv_toggle(rec_btn, send_btn))
        inner.add_widget(rec_btn)
        file_btn = FrostButton(tint=tint, alpha=0.12, text=mk(self.t("myvoice_file")), font_size=dp(14), size_hint_y=None,
                               height=dp(50), color=hex_color(theme["text"]))  # тугмаи «Файли овозӣ бор кардан»
        file_btn.bind(on_release=lambda inst: self._mv_pick_file())  # пахш: интихоби файли овозӣ аз телефон
        inner.add_widget(file_btn)  # тугмаро ба саҳифа мегузорем
        send_btn = FrostButton(tint=tint, alpha=0.26, text=mk(self.t("myvoice_send")), font_size=dp(15), size_hint_y=None,
                               height=dp(54), color=hex_color(theme["text"]))
        send_btn.bind(on_release=lambda inst: self._mv_send(ref))
        inner.add_widget(send_btn)
        if self.my_voice_id:
            use_btn = FrostButton(tint=tint, alpha=0.12, text=mk(self.t("myvoice_use")), font_size=dp(14), size_hint_y=None,
                                  height=dp(50), color=hex_color(theme["text"]))
            use_btn.bind(on_release=lambda inst: self._mv_use())
            inner.add_widget(use_btn)
            del_btn = FrostButton(tint=(1.0, 0.36, 0.42), alpha=0.14, text=mk(self.t("myvoice_delete")), font_size=dp(14),
                                  size_hint_y=None, height=dp(50), color=hex_color(theme["text"]))
            del_btn.bind(on_release=lambda inst: self._mv_delete())
            inner.add_widget(del_btn)
        ref["sheet"] = GlassSheet(self, self.t("myvoice_title"), body, height=int(min(Window.height / dp(1) * 0.92, 780)),
                                  back=lambda: (self._mv_cancel(), self.open_section("voice")))
        ref["sheet"].open()

    def _mv_say(self, text):
        try:
            self._mv["status"].text = str(text)  # матнро бе мк() менависем: ин хат аломатҳои махсусро ба «&bl;» табдил намекунад
        except Exception:  # агар саҳифа баста шуда бошад
            pass  # хомӯш мегузарем

    def _tts_extra(self):
        """Fields added to every /speak request: which engine, which Fish voice, whether emotion tags are kept."""
        extra = {"engine": "classic" if getattr(self, "voice_engine", "fish") == "classic" else "fish",
                 "emotion": bool(getattr(self, "voice_emotion", True))}
        if getattr(self, "fish_voice", ""):
            extra["fish_voice"] = self.fish_voice
        return extra

    def _tts_sig(self):
        return "|".join((getattr(self, "voice_engine", "fish"), getattr(self, "fish_voice", ""), str(getattr(self, "voice_emotion", True))))

    def _speech_prep(self, text):
        """The text that goes to the voice: tags stay only for Fish with emotions on."""
        return text if self._emotion_active() else strip_emotion(text)

    def set_voice_engine(self, engine):
        self.voice_engine = engine
        self.save_settings()
        self.open_section("voice")

    def toggle_voice_emotion(self, *_):
        self.voice_emotion = not getattr(self, "voice_emotion", True)
        self.save_settings()
        self.open_section("voice")

    def pick_fish_voice(self, voice_id, name, sheet_ref, desc=""):
        self._sample_stop()  # намунаи шунавоӣ қатъ мешавад
        self.fish_voice = voice_id or ""  # ID-и овози интихобшуда
        self.fish_voice_name = name or ""  # номи овоз
        self.fish_voice_desc = (desc or "")[:200]  # тавсифи овоз (барои оҳанги AI)
        self.save_settings()
        try:
            sheet_ref["s"].dismiss()
        except Exception:
            pass
        Clock.schedule_once(lambda dt: self.open_section("voice"), 0.2)

    def show_voice_library(self, lang="", page=1, query=""):
        """Settings -> Voice -> choose a voice: a list from the Fish Audio library with a short sample for each."""
        theme = THEMES[self.theme_index]
        tint = hex_color(theme["accent"])[:3]
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        sheet_ref = {}
        chips = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint=(None, 1))
        chips.bind(minimum_width=chips.setter("width"))
        for code, label in (("", self.t("lib_all")), ("tg", "Тоҷикӣ"), ("ru", "Русский"), ("en", "English"), ("mine", self.t("voice_mine"))):
            chip = FrostButton(tint=tint, alpha=0.30 if lang == code else 0.08, radius=16, text=mk(label), font_size=dp(13),
                               halign="center", size_hint=(None, 1), width=dp(130) if code == "mine" else dp(92), color=hex_color(theme["text"]))
            chip.bind(on_release=lambda inst, c=code: (sheet_ref["s"].dismiss(), Clock.schedule_once(lambda dt: self.show_voice_library(c, 1, query), 0.15)))
            chips.add_widget(chip)
        chip_scroll = ScrollView(do_scroll_y=False, size_hint_y=None, height=dp(40), bar_width=0)
        chip_scroll.add_widget(chips)
        body.add_widget(chip_scroll)
        search = TextInput(text=query, hint_text=self.t("voice_search_hint"), multiline=False, size_hint_y=None, height=dp(44),
                           font_size=dp(14), padding=[dp(12), dp(12), dp(12), dp(8)], background_color=(1, 1, 1, 0.08),
                           foreground_color=hex_color(theme["text"]), hint_text_color=(1, 1, 1, 0.45),
                           cursor_color=hex_color(theme["accent"]))
        search.bind(on_text_validate=lambda inst: (sheet_ref["s"].dismiss(),
                                                   Clock.schedule_once(lambda dt: self.show_voice_library(lang, 1, inst.text.strip()), 0.15)))
        body.add_widget(search)
        scroll = ScrollView(do_scroll_x=False)
        grid = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        scroll.add_widget(grid)
        body.add_widget(scroll)
        status = make_label(self.t("voice_lib_loading"), 13, theme["text"], False, size_hint_y=None, height=dp(60))
        grid.add_widget(status)
        sheet_ref["s"] = GlassSheet(self, self.t("voice_lib_title"), body, height=int(min(Window.height / dp(1) * 0.9, 760)),
                                    back=lambda: self.open_section("voice"))
        try:
            sheet_ref["s"].bind(on_dismiss=lambda *_: self._sample_stop())
        except Exception:
            pass
        sheet_ref["s"].open()

        state = {"page": page, "seen": set(), "more": None}

        def add_items(items):
            for it in items:
                if it["id"] in state["seen"]:
                    continue
                state["seen"].add(it["id"])
                row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(64))
                on = it["id"] == self.fish_voice
                label = "[b]" + mk(it["title"][:40]) + "[/b]\n[size=11sp][color=" + muted() + "]" + \
                        mk(", ".join(it.get("languages", [])[:4]) + ("  \u00b7  " + it["author"] if it.get("author") else "")) + "[/color][/size]"
                pick = FrostButton(tint=tint, alpha=0.26 if on else 0.10, text=label, font_size=dp(14), color=hex_color(theme["text"]))
                pick.bind(on_release=lambda inst, i=it: self.pick_fish_voice(i["id"], i["title"], sheet_ref, i.get("description", "")))
                row.add_widget(pick)
                if it.get("sample"):
                    play = IconButton(kind="play", tint=tint, alpha=0.16, radius=16, icon_rgba=hex_color(theme["text"]),
                                      size_hint_x=None, width=dp(56))
                    play._row_pick = pick
                    play.bind(on_release=lambda inst, u=it["sample"]: self._voice_sample(u, inst))
                    row.add_widget(play)
                grid.add_widget(row)

        def fill(items, error, has_more=False, append=False):
            try:
                if state["more"] is not None:
                    try:
                        grid.remove_widget(state["more"])
                    except Exception:
                        pass
                    state["more"] = None
                if not append:
                    grid.clear_widgets()
                    state["seen"].clear()
                    default_row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(56))
                    default_btn = FrostButton(tint=tint, alpha=0.26 if not self.fish_voice else 0.10, text=mk(self.t("voice_default")),
                                              font_size=dp(14), color=hex_color(theme["text"]))
                    default_btn.bind(on_release=lambda inst: self.pick_fish_voice("", "", sheet_ref))
                    default_row.add_widget(default_btn)
                    grid.add_widget(default_row)
                if error or (not items and not append):
                    grid.add_widget(make_label(self.t("voice_lib_fail" if error else ("voice_mine_empty" if lang == "mine" else "voice_lib_empty")), 13, theme["text"], False,
                                               size_hint_y=None, height=dp(70), text_size=(Window.width * 0.7, None)))
                    return
                add_items(items)
                if has_more:
                    more = FrostButton(tint=tint, alpha=0.18, text=mk(self.t("voice_more")), font_size=dp(14), size_hint_y=None,
                                       height=dp(50), color=hex_color(theme["text"]))
                    more.bind(on_release=lambda inst: load(state["page"] + 1, True))
                    state["more"] = more
                    grid.add_widget(more)
            except Exception:
                save_crash("Voice list failed:\n" + traceback.format_exc())

        def load(pg, append=False):
            if append and state["more"] is not None:
                state["more"].text = mk(self.t("voice_lib_loading"))
                state["more"].disabled = True

            def job():
                try:
                    import urllib.parse as _up
                    path = "/voices?" + _up.urlencode({"language": lang, "page": pg, "q": query})
                    data = self._json_call("GET", path, None, timeout=40)
                    items = [i for i in data.get("items", []) if isinstance(i, dict) and i.get("id")]
                    more = bool(data.get("has_more")) or len(items) >= 20
                    def done(dt):
                        state["page"] = pg
                        fill(items, False, more, append)
                    Clock.schedule_once(done, 0)
                except Exception:
                    Clock.schedule_once(lambda dt: fill([], True, False, append), 0)
            threading.Thread(target=job, daemon=True).start()
        load(page, False)

    def _sample_stop(self):
        """Stops the library sample (if any) and turns its button back into a play triangle."""
        player = getattr(self, "_sample_player", None)
        btn = getattr(self, "_sample_btn", None)
        tick = getattr(self, "_sample_tick", None)
        self._sample_player = self._sample_btn = self._sample_tick = None
        self._sample_token = None
        if tick is not None:
            try:
                tick.cancel()
            except Exception:
                pass
        if player is not None:
            for fn in (player.stop, player.release):
                try:
                    fn()
                except Exception:
                    pass
        if btn is not None:
            try:
                self._row_glow(btn, False)
                btn.opacity = 1.0
                btn.set_kind("play")
            except Exception:
                pass

    def _voice_sample(self, url, btn=None):
        """Play / pause button of a library voice: tap = play (the icon becomes ||), tap again = stop.
        The sample is downloaded once and then kept on the phone."""
        if btn is not None and getattr(self, "_sample_btn", None) is btn:
            self._sample_stop()
            return
        self._sample_stop()
        if btn is not None:
            self._sample_btn = btn
            btn.opacity = 0.55                      # downloading
        token = object()
        self._sample_token = token

        def start_play(path):
            if getattr(self, "_sample_token", None) is not token:
                return                              # the user tapped something else meanwhile
            try:
                from jnius import autoclass
                PythonActivity = autoclass("org.kivy.android.PythonActivity")
                MediaPlayer = autoclass("android.media.MediaPlayer")
                File = autoclass("java.io.File")
                Uri = autoclass("android.net.Uri")
                player = MediaPlayer.create(PythonActivity.mActivity, Uri.fromFile(File(path)))
                if player is None:
                    raise RuntimeError("cannot open sample")
                old = getattr(self, "_server_speech_player", None)
                if old is not None:
                    try:
                        old.stop()
                    except Exception:
                        pass
                self._sample_player = player
                player.start()
                if btn is not None:
                    btn.opacity = 1.0
                    btn.set_kind("pause")
                    self._row_glow(btn, True)

                def poll(dt):
                    p = getattr(self, "_sample_player", None)
                    try:
                        playing = p is not None and p is player and p.isPlaying()
                    except Exception:
                        playing = False
                    if not playing:
                        self._sample_stop()
                self._sample_tick = Clock.schedule_interval(poll, 0.3)
            except Exception:
                save_crash("Voice sample play failed:\n" + traceback.format_exc())
                self._sample_stop()
                self._media_notice(self.t("voice_lib_fail"))

        def job():
            try:
                import hashlib
                import ssl
                folder = os.path.join(self.user_data_dir, "voice_samples")
                os.makedirs(folder, exist_ok=True)
                path = os.path.join(folder, hashlib.md5(url.encode("utf-8")).hexdigest() + ".mp3")
                if not (os.path.exists(path) and os.path.getsize(path) > 500):
                    try:
                        import certifi
                        ctx = ssl.create_default_context(cafile=certifi.where())
                    except Exception:
                        ctx = None
                    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "SAI"}), timeout=30, context=ctx) as response:
                        audio = response.read(6 * 1024 * 1024)
                    if len(audio) < 500:
                        raise RuntimeError("empty sample")
                    with open(path, "wb") as out:
                        out.write(audio)
                Clock.schedule_once(lambda dt: start_play(path), 0)
            except Exception:
                save_crash("Voice sample failed:\n" + traceback.format_exc())
                def fail(dt):
                    self._sample_stop()
                    self._media_notice(self.t("voice_lib_fail"))
                Clock.schedule_once(fail, 0)
        threading.Thread(target=job, daemon=True).start()

    def choose_voice(self, name, popup):
        self.voice_profile = name
        self.save_settings()
        popup.dismiss()
        Clock.schedule_once(lambda dt: self.show_response(self.t("voice_note")), 0.2)
