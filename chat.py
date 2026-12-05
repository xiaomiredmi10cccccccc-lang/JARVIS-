"""Chat, bubbles, commands and intents, questions to the server (part of JarvisApp: ChatMixin).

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
from datetime import datetime
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
import base
from base import ChatStore, INFO_COMMANDS, LANG_NAMES, LocalizedError, MSG_ASK_RE, MSG_READ_RE, NOTE_RE, SERVER_BASE, THEMES, clean_md, danger_color, extract_facts, format_time, hex_color, muted, ok_color, save_crash
from ui import AudioCard, EmojiLabel, FlatIconButton, FrostButton, GlassButton, GlassSheet, IconButton, IndeterminateBar, SkeletonRect, flat_style, frost, make_label, mk
from voice import MEDIA_RE, RETRY_MARK, has_rich_blocks, speech_text, strip_media


COMMANDS = []


def command(name, *keywords, priority=10, targets=()):
    def register(fn):
        COMMANDS.append((priority, name, tuple(k.lower() for k in keywords), fn, tuple(targets)))
        COMMANDS.sort(key=lambda c: -c[0])
        return fn
    return register


def keyword_match(text, keyword):
    pattern = r"(?<!\w)" + re.escape(keyword) + (r"(?!\w)" if len(keyword) <= 3 else "")
    return re.search(pattern, text) is not None


# Polite / connecting words that may surround an offline command without changing its meaning.
COMMAND_FILLER = frozenset((
    "лутфан", "пожалуйста", "please", "ба", "кун", "кунед", "бикун", "иваз", "шав", "нишон", "деҳ", "деҳед",
    "бидеҳ", "кушо", "кушоед", "бикушо", "ман", "ту", "мне", "покажи", "открой", "смени", "сменить",
    "измени", "поставь", "на", "в", "show", "open", "change", "switch", "set", "to", "the", "my", "me",
    "ҳоло", "ҳозир", "сейчас", "now",
))


def command_matches(text, keywords, targets=()):
    """An offline command runs only when the WHOLE message is that command (ignoring punctuation and
    polite filler words). A message that merely contains a similar word goes to the AI instead.
    Commands with `targets` (language, theme) may also carry one or two target words, e.g. "забон русӣ"."""
    rest = [w for w in re.findall(r"\w+", text.lower()) if w not in COMMAND_FILLER]
    if not rest:
        return False
    for k in keywords:
        kw = [w for w in re.findall(r"\w+", k) if w not in COMMAND_FILLER]
        if not kw:
            continue
        if rest == kw:
            return True
        if targets and len(rest) > len(kw):
            extra = None
            if rest[:len(kw)] == kw:
                extra = rest[len(kw):]
            elif rest[-len(kw):] == kw:
                extra = rest[:-len(kw)]
            if extra and len(extra) <= 2 and all(any(e.startswith(t) for t in targets) for e in extra):
                return True
    return False


def run_command(app, text):
    low = text.lower().strip()
    for priority, name, keywords, fn, targets in COMMANDS:
        if command_matches(low, keywords, targets):
            try:
                return fn(app, low)
            except Exception:
                save_crash("Command '%s' failed:\n%s" % (name, traceback.format_exc()))
                return app.t("cmd_error")
    return app.t("unknown")


@command("new_chat", "чати нав", "чатӣ нав", "новый чат", "new chat", priority=90)
def cmd_new_chat(app, text):
    app.notice = app.t("chat_created")
    app.new_chat()
    return app.t("chat_created")


@command("chats", "чатҳои ман", "чатҳо", "мои чаты", "чаты", "my chats", "chats", priority=80)
def cmd_chats(app, text):
    Clock.schedule_once(lambda dt: app.show_chats(), 0.4)
    return app.t("chats_opened")


@command("language", "забон", "забонро", "забони барнома", "язык", "язык приложения", "language",
         priority=70, targets=("тоҷик", "таджик", "tajik", "tg", "рус", "russian", "ru", "англис", "англий", "english", "en"))
def cmd_language(app, text):
    # Mentioning a language as the target of a translation is not a UI-language command.
    if any(phrase in text for phrase in ("тарҷума", "переведи", "перевести", "translate", "translation")):
        return app.t("unknown")
    targets = (("tg", ("тоҷик", "таджик", "tajik", "tg")),
               ("ru", ("русӣ", "русск", "russian", "ru")),
               ("en", ("англис", "англий", "english", "en")))
    for code, names in targets:
        if any(keyword_match(text, n) for n in names):
            app.set_language(code)
            return app.t("lang_changed").format(LANG_NAMES[code])
    return app.t("lang_hint")


@command("settings", "танзимот", "настройки", "settings", priority=60)
def cmd_settings(app, text):
    Clock.schedule_once(lambda dt: app.show_settings(), 0.4)
    return app.t("settings_opened")


@command("theme", "мавзӯъ", "мавзуъ", "мавзӯъро", "тема", "тему", "theme", "design", "интерфейс",
         "aura", "particle", "glass", priority=50, targets=("aura", "particle", "glass"))
def cmd_theme(app, text):
    for i, item in enumerate(THEMES):
        if keyword_match(text, item["name"].lower().split()[0]):
            app.set_theme(i)
            break
    else:
        app.next_theme()
    return app.t("theme_changed").format(THEMES[app.theme_index]["name"])


@command("live", "муоширати зинда", "муошират зинда", "муоширати зиндаро", "живой разговор", "живое общение", "live mode",
         "live conversation", "режим диалога", priority=75)
def cmd_live(app, text):
    return app.toggle_live()


@command("about", "маълумот", "о программе", "о jarvis", "about", priority=40)
def cmd_about(app, text):
    Clock.schedule_once(lambda dt: app.show_about(), 0.4)
    return app.t("about_opened")


@command("voice", "овоз", "голос", "voice", "микрофон", "microphone", priority=20)
def cmd_voice(app, text):
    return app.t("voice_how") + "\n" + app.t("voice_hint")


@command("time", "соат", "соат чанд аст", "вақт чанд аст", "время", "который час", "сколько времени",
         "time", "what time is it", "clock", priority=10)
def cmd_time(app, text):
    return app.t("time") + ": " + datetime.now().strftime("%H:%M:%S")


@command("date", "сана", "санаи имрӯз", "имрӯз кадом сана аст", "дата", "какое сегодня число",
         "date", "what is the date", "what date is it", "today", priority=10)
def cmd_date(app, text):
    return app.t("date") + ": " + datetime.now().strftime("%d.%m.%Y")


@command("status", "ҳолат", "статус", "status", "system", priority=10)
def cmd_status(app, text):
    return app.t("system") + "\n\n" + THEMES[app.theme_index]["name"]


@command("help", "кӯмак", "кумак", "фармонҳо", "помощь", "команды", "help", "commands", priority=10)
def cmd_help(app, text):
    return app.t("help") + "\n" + app.t("commands")


@command("greeting", "салом", "привет", "здравствуй", "hello", "hi", "hey", priority=5)
def cmd_greeting(app, text):
    return app.t("welcome")


def find_info_command(text):
    for name, keywords, fn in INFO_COMMANDS:
        if command_matches(text, keywords):
            return fn
    return None


OLD_NAME_RE = re.compile(
    r"(?<![\w/.\-])(?:[Jj]\.?[Aa]\.?[Rr]\.?[Vv]\.?[Ii]\.?[Ss]|Джарвис|Ҷарвис|Жарвис|Чарвис|ДЖАРВИС|ҶАРВИС)"
    r"(?:[а-яёӣӯқғҳҷ]{0,3})?(?![\w\-])", re.IGNORECASE)


BASE64_BLOB_RE = re.compile(r"(?:/9j/|iVBOR|R0lGOD|UklGR)[A-Za-z0-9+/=\s]{150,}|[A-Za-z0-9+/]{400,}={0,2}")


BASE_WORDS = {
    "tg": "Салом Ташаккур Лутфан Мехоҳам Метавонед Метавонам Фармон Барнома Кӯмак Хотира Забон Имрӯз Фардо Дирӯз Ҳоло Чаро Куҷо Ҳамеша Хуб Бале Ҳаво Курс Нақша Тарҷума Нависед Бигӯед Бисоз Бикаш Ёбед Кушоед Зеркашӣ Паёмнависӣ Сомонӣ Доллар Рубл Шаҳр Душанбе Хуҷанд Тоҷикистон Тоҷикӣ Русӣ Англисӣ Маълумот Пурсиш Ҷавоб Саволи Мактаб Донишгоҳ Кор Оила Дӯст Ғизо Муҳаббат Сафар Мусиқӣ Филм Китоб Хондан Навиштан Шунидан Гуфтан Фаҳмондан Кӯтоҳ Пурра Тафсилот Мисол".split(),
    "ru": "Привет Здравствуйте Спасибо Пожалуйста Хочу Можете Можно Команда Приложение Помощь Память Язык Сегодня Завтра Вчера Сейчас Почему Где Всегда Хорошо Да Нет Погода Курс План Перевод Напиши Расскажи Нарисуй Найди Открой Скачать Сообщение Сомони Доллар Рубль Город Душанбе Таджикистан Таджикский Русский Английский Информация Вопрос Ответ Школа Университет Работа Семья Друг Еда Любовь Путешествие Музыка Фильм Книга Читать Писать Слушать Говорить Объясни Коротко Подробно Пример".split(),
    "en": "Hello Thanks Please Want Could Would Command Application Help Memory Language Today Tomorrow Yesterday Now Why Where Always Good Yes No Weather Rate Plan Translate Write Tell Draw Find Open Download Message Dollar City Tajikistan Tajik Russian English Information Question Answer School University Work Family Friend Food Love Travel Music Movie Book Read Listen Speak Explain Short Detailed Example".split(),
}


BUSY_PHRASES = {  # ибораҳои интизорӣ: ҳар забон ва ҳар навъ рӯйхати калон дорад, то зуд такрор нашаванд
    "tg": {  # забони тоҷикӣ
        "think": ["Лаҳзае сабр кунед…", "Фикр мекунам…", "Ҷавобро омода мекунам…", "Маълумотро ҷамъ мекунам…",  # ибораҳои «фикр»
                  "Масъаларо бодиққат мефаҳмам…", "Беҳтарин ҷавобро меёбам…", "Ҳамаи ҷиҳатҳоро баррасӣ мекунам…", "Ташаккур барои сабр…",
                  "Дурустии ҷавобро месанҷам…", "Ибораҳоро мураттаб мекунам…", "Нукта ба нукта андеша мекунам…", "Дар хотира ҷустуҷӯ мекунам…",
                  "Мантиқи ҷавобро мепайвандам…", "Тақрибан тайёр аст…", "Каме дигар, лутфан…", "Ҳоло ҷавоб тайёр мешавад…"],
        "image": ["Акс месозам…", "Тарҳро кашида истодаам…", "Рангҳоро мувофиқ мекунам…", "Равшаниву сояро танзим мекунам…",  # ибораҳои «акс»
                  "Тафсилотро илова мекунам…", "Таркиби аксро мечинам…", "Ин каме вақт мегирад, сабр кунед…", "Ранги охиринро мегузорам…",
                  "Нури аксро месанҷам…", "Акс дар роҳ аст…", "Кори охирин боқӣ мондааст…", "Тақрибан тайёр аст…"],
        "answer": ["Ҷавоб нишон дода мешавад…", "Ҳамааш ҳозир омода мешавад…", "Матнро дуруст мечинам…",  # ибораҳои «ҷавоб»
                   "Ҷавоб ба шумо мерасад…", "Як лаҳза, ҷавоб пайдо мешавад…", "Тақрибан тамом шуд…"]},
    "ru": {  # русский язык
        "think": ["Подождите, пожалуйста…", "Думаю…", "Готовлю ответ…", "Собираю информацию…", "Внимательно разбираю вопрос…",
                  "Подбираю лучший ответ…", "Взвешиваю все стороны…", "Проверяю точность ответа…", "Складываю формулировки…",
                  "Ищу в памяти…", "Выстраиваю логику ответа…", "Почти готово…", "Ещё мгновение, пожалуйста…"],
        "image": ["Создаю изображение…", "Набрасываю композицию…", "Подбираю цвета…", "Настраиваю свет и тени…", "Добавляю детали…",
                  "Это займёт немного времени…", "Накладываю последние штрихи…", "Картинка уже в пути…", "Почти готово…"],
        "answer": ["Ответ появляется…", "Сейчас всё будет готово…", "Аккуратно выстраиваю текст…", "Ответ уже идёт к вам…",
                   "Ещё секунду, ответ появится…", "Почти закончил…"]},
    "en": {  # English
        "think": ["Please wait…", "Thinking…", "Preparing the answer…", "Gathering information…", "Looking at this carefully…",
                  "Finding the best answer…", "Weighing all sides…", "Checking the answer…", "Putting the wording together…",
                  "Searching my memory…", "Building the logic of the answer…", "Almost ready…", "Just a moment, please…"],
        "image": ["Creating the picture…", "Sketching the composition…", "Matching the colours…", "Adjusting light and shadow…",
                  "Adding the details…", "This takes a little time…", "Adding the final touches…", "The picture is on its way…", "Almost ready…"],
        "answer": ["The answer is appearing…", "Everything will be ready shortly…", "Arranging the text neatly…", "The answer is on its way…",
                   "One more second, it will appear…", "Almost done…"]},
}


MEDIA_PREFIXES = (
    # (kind, prefixes) – the message must START with one of them; the rest is the request
    ("image", ("акс бисоз", "акс созед", "акс кашед", "акс бикаш", "акс сохта деҳ", "тасвир бисоз", "тасвир созед", "тасвир бикаш",
               "нарисуй картинку", "нарисуй", "создай картинку", "создай изображение", "сгенерируй картинку", "сгенерируй изображение",
               "generate an image of", "generate image of", "generate an image", "generate image", "create an image of", "create image of",
               "create a picture of", "draw me", "draw")),
    ("search", ("аксҳоро ёб", "аксҳо ёб", "акс ёб", "аксҳо нишон деҳ", "акс нишон деҳ", "найди фотографии", "найди фото", "найди картинки",
                "найди картинку", "покажи фотографии", "покажи фото", "покажи картинки", "find photos of", "find pictures of", "find images of",
                "show me photos of", "show me pictures of", "show photos of", "show pictures of", "find photos", "find pictures", "find images")),
    ("file", ("файли нав бисоз", "файл бисоз", "файл созед", "файл эҷод кун", "файл эҷод кунед", "создай текстовый файл", "создай файл", "сделай файл",
              "create a file", "create file", "make a file", "make file", "write a file")),
)


_PICTURE_NOUNS = ("фотография ", "фото ", "картинка ", "картинку ", "изображение ", "рисунок ", "акси ", "расми ", "тасвири ",
                  "photo of ", "picture of ", "image of ")


_DRAW_VERBS = ("нарисуй", "сгенерируй", "создай картинку", "создай изображение", "создай фото", "сделай картинку", "сделай фото",
               "акс бисоз", "аксе бисоз", "расм бикаш", "расме бикаш", "тасвир бисоз", "акс созед", "draw me", "generate an image",
               "generate a picture", "create an image", "create a picture", "make a picture")


_PIC_WORDS = ("акс", "расм", "тасвир", "фото", "картин", "изображен", "рисунок", "photo", "picture", "image")


_GIVE_WORDS = ("деҳ", "дихед", "диҳед", "фирист", "нишон деҳ", "нишон диҳед", "хоҳам", "мехоҳам", "лозим", "дай", "дайте", "пришли", "отправь",
               "покажи", "хочу", "нужн", "give me", "send me", "show me", "i want", "i need", "need a", "want a")


_CHAT_WORDS = ("чатҳо", "чатҳои", "чатҳоро", "суҳбатҳо", "чатов", "чаты", "чатах", "переписк", "разговоры", "chats", "conversations")


_ANALYSIS_WORDS = ("таҳлил", "анализ", "analy", "ҷамъбаст", "итог", "резюм", "summar", "хулоса", "бозбинӣ", "ёд дорӣ", "помнишь", "review")


def parse_chats_analysis(text):
    low = " ".join(str(text).lower().split())
    return any(c in low for c in _CHAT_WORDS) and any(a in low for a in _ANALYSIS_WORDS)


_WHERE_WORDS = ("где", "куҷо", "кучо", "where", "нишон", "покажи", "show", "ҳани", "хани", "аз куҷо", "не вижу", "намебинам", "не показ", "нишон надод")


def is_photo_followup(text):
    """A short follow-up such as "where is the photo?" / "акс куҷост?" (the topic is the user's previous message)."""
    low = " ".join(str(text).lower().split())
    return 0 < len(low.split()) <= 5 and any(n in low for n in _PIC_WORDS) and any(w in low for w in _WHERE_WORDS)


def parse_media_intent(text):
    """('image'|'search'|'file', request) when the message starts with a media command, else None."""
    low = " ".join(str(text).lower().split())
    for kind, prefixes in MEDIA_PREFIXES:
        for prefix in sorted(prefixes, key=len, reverse=True):
            if low.startswith(prefix) and (len(low) == len(prefix) or not low[len(prefix)].isalnum()):
                rest = " ".join(str(text).split())[len(prefix):].lstrip(" :,;-–—")
                return kind, rest.strip()
    # a bare description of a picture ("photo of high mountains ...") or a drawing verb anywhere in the sentence
    plain = " ".join(str(text).split())
    if plain and not plain.endswith("?") and not low.startswith(_QUESTION_STARTS):
        if low.startswith(_PICTURE_NOUNS) and len(low.split()) >= 2:
            return "image", plain
        if any(v in low for v in _DRAW_VERBS):
            return "image", plain
        if any(n in low for n in _PIC_WORDS) and any(v in low for v in _GIVE_WORDS):
            return "image", plain
    return None


_EDIT_PREFIXES = ("таҳрир", "тағйир", "edit", "измени", "отредактируй", "исправь", "ислоҳ кун")


_QUESTION_STARTS = ("чӣ", "чи ", "ин чист", "киро", "оё", "тавсиф", "шарҳ", "опиши", "что", "кто", "объясни", "describe", "what", "explain", "who")


_TEXT_VERBS = ("таҳрир", "тағйир", "ислоҳ", "иваз", "илова", "тарҷума", "кӯтоҳ кун", "дароз кун", "ҳазф", "нест кун", "пок кун", "тоза кун",
               "нависед", "бо тартиб", "edit", "fix", "change", "replace", "add ", "translate", "rewrite", "shorten", "remove", "delete", "format",
               "исправ", "измени", "замени", "добав", "перевед", "сократи", "перепиши", "удали", "убери")


_IMAGE_VERBS = ("бурр", "чарх", "давр", "сиёҳ", "сафед", "равшан", "торик", "хира", "андоза", "калон кун", "хурд кун", "кӯчак", "инъикос",
                "мирор", "ранг", "фильтр", "сепия", "контраст", "тағйир", "таҳрир", "тез кун", "edit", "crop", "rotate", "flip", "mirror", "blur",
                "bright", "dark", "grayscale", "black", "sepia", "resize", "smaller", "bigger", "обрез", "поверн", "отзеркал", "чёрно", "чорно",
                "ярче", "темнее", "размыт", "размер", "измени", "отредакт", "цвет")


def looks_like_edit(prompt, kind):
    """Decide if an attachment request asks to CHANGE the file (True) or to analyze it (False)."""
    low = " ".join(str(prompt).lower().split())
    if not low:
        return False
    if low.startswith(_EDIT_PREFIXES):
        return True
    if low.startswith(_QUESTION_STARTS) or low.endswith("?"):
        return False
    return any(v in low for v in (_IMAGE_VERBS if kind == "image" else _TEXT_VERBS))


_REMIX_WORDS = ("бисоз", "созед", "сохта деҳ", "табдил", "мисли ин", "ҳамин гуна", "ба шакли", "мултфилм", "мультфильм", "аниме", "услуб", "стиль",
                "сделай", "создай", "преврати", "нарисуй", "в стиле", "cartoon", "anime", "style", "turn it", "turn into", "convert", "create",
                "make it", "make me", "make a", "paint", "draw")


def looks_like_remix(prompt):
    """A request for a NEW picture made from the photo (not a simple crop/rotate/filter)."""
    low = " ".join(str(prompt).lower().split())
    if not low or low.endswith("?") or low.startswith(_QUESTION_STARTS):
        return False
    return any(w in low for w in _REMIX_WORDS)


def copy_java_stream(stream, output, limit=None):
    """Copy a Java InputStream into a Java OutputStream through NIO channels (works without Java arrays)."""
    from jnius import autoclass
    Channels = autoclass("java.nio.channels.Channels")
    ByteBuffer = autoclass("java.nio.ByteBuffer")
    src, dst = Channels.newChannel(stream), Channels.newChannel(output)
    buf = ByteBuffer.allocate(65536)
    total = 0
    while True:
        count = src.read(buf)
        if count < 0:
            break
        total += count
        if limit and total > limit:
            raise RuntimeError("too big")
        buf.flip()
        while buf.hasRemaining():
            dst.write(buf)
        buf.clear()
    return total


def java_bytes(array):
    """Python bytes from a Java byte[] (pyjnius may hand back signed ints)."""
    try:
        return bytes(bytearray(array))
    except Exception:
        return bytes((b & 0xFF) for b in array)


# Silent SMS sending needs the SEND_SMS permission, which Play Protect / phone security often blocks for apps installed by hand.
# False: the message is prepared in the SMS app (the user taps Send). To turn it on: True here and SEND_SMS in buildozer.spec.
SMS_DIRECT_SEND = False


CALL_DIRECT = False      # True (and CALL_PHONE in buildozer.spec): the call starts at once; False: the dialer opens with the number


DEVICE_HINTS = ("выключи всё", "выключи все", "ҳамаро хомӯш", "turn everything off", "отмени", "бекор кун", "cancel", "будилник", "будильник", "alarm", "хезон", "бедор", "ҳушдор", "разбуди", "разбудить", "wake me", "wake up", "проснуть",
                "таймер", "timer", "фонарик", "чароғак", "чирог", "flashlight", "torch", "вай-фай", "вайфай", "wi-fi", "wifi",
                "блютус", "блютуз", "bluetooth", "овозро", "овозашро", "звук", "громкост", "volume", "mute", "bluetooth",
                "акс гир", "расм гир", "сфотографируй", "сделай фото", "сделай снимок", "take a photo", "take a picture", "take photo",
                "фирист", "отправь", "отправить сообщение", "send a message", "send message", "паёмҳоро хон", "паёмро хон", "прочитай сообщения",
                "прочти сообщения", "read my messages", "read messages", "смс", "sms", "равшани", "яркость", "brightness",
                "занг зан", "занг", "позвони", "позвонить", "call ", "дар бораи телефон", "о телефоне", "про телефон", "about my phone", "phone info", "характеристик")


DEVICE_OPENERS = ("кушо", "кушой", "бикуш", "открой", "запусти", "включи", "open ", "launch ", "start ", "иҷро кун", "оғоз кун")


DEVICE_APPS = ("whatsapp", "telegram", "youtube", "instagram", "tiktok", "chrome", "камера", "camera", "калькулятор", "calculator",
               "gallery", "галерея", "галерея", "карт", "maps", "facebook", "viber", "imo", "gmail", "настройк", "танзимот", "settings",
               "музык", "music", "spotify", "контакт", "contacts", "ватсап", "вацап", "ватсапп", "телеграм", "ютуб", "инстаграм", "тикток",
               "хром", "вайбер", "джимейл", "мусиқ", "тамос", "харита", "акс", "расм", "соат")


PLAN_HINTS = ("пагоҳ", "саҳар", "барвақт", "дер", "дарс", "имтиҳон", "вохӯрӣ", "кор дорам", "рафтан", "парвоз", "ҳавопаймо", "қатор", "бояд",
              "завтра", "утром", "рано", "урок", "занятия", "лекци", "экзамен", "встреч", "собеседован", "рейс", "поезд", "нужно", "надо", "проспать",
              "tomorrow", "early", "class", "lesson", "exam", "meeting", "interview", "flight", "train", "i have to", "i need to", "oversleep",
              "бедор", "хоб", "спать", "sleep")


PROMISE_RE = re.compile(r"(тайёр карда (мешавад|шуда истодааст|истодаам)|дар ҳоли тайёр|ҳоло тайёр|вақте тайёр шуд|баъд аз тайёр шудан|хабар медиҳам|"
                        r"хабар дода мешавад|нишон дода мешавад|готовится|подготавлива|будет готов|как только будет готов|сообщу|уведомлю|"
                        r"покажу, когда|is being (prepared|generated|created)|will (notify|let you know|show)|once (it'?s )?ready|when (it'?s )?ready)",
                        re.IGNORECASE)


def looks_like_plan(text):
    """A statement about plans or duties (not a command): the server may still find a phone action behind it (an alarm, a timer...)."""
    low = " ".join(str(text).lower().split())
    return 8 <= len(low) <= 300 and any(h in low for h in PLAN_HINTS)


def looks_like_device_command(text):
    low = " ".join(str(text).lower().split())
    if not low or len(low) > 200:
        return False
    if any(h in low for h in DEVICE_HINTS):
        return True
    words = low.split()
    # a short "open <anything>" goes to the server too: it knows the installed apps and says honestly when the app is not there
    return len(words) <= 6 and any(o in low for o in DEVICE_OPENERS)


DEVICE_MSG = {
    "tg": {"alarm": "Будилник барои {t} танзим шуд.", "alarm_ui": "Будилник барои {t} омода шуд. Дар барномаи соат онро тасдиқ кунед.",
           "timer": "Таймер барои {d} танзим шуд.", "flash_on": "Чароғак фурӯзон шуд.", "flash_off": "Чароғак хомӯш шуд.",
           "open_app": "Барномаи «{a}» кушода мешавад.", "app_missing": "Барномаи «{a}» дар телефон ёфт нашуд.",
           "settings": "Танзимоти «{p}» кушода шуд.", "panel": "Android иҷозат намедиҳад, ки онро бесадо иваз кунам. Панели интихоб кушода шуд.",
           "vol_up": "Овоз баланд шуд.", "vol_down": "Овоз паст шуд.", "vol_mute": "Овоз хомӯш шуд.", "vol_set": "Овоз ба {n}% гузошта шуд.",
           "photo": "Камера кушода шуд. Акс гиред.", "msg_ready": "Паём барои «{a}» омода шуд. Дар он «Фиристодан»-ро пахш кунед.", "perm": "Иҷозат пурсида шуд. Иҷозат диҳед ва фармонро дубора гӯед.", "no_sms": "Паёми нав нест.", "sms_item": "Паём аз {f}: {b}.", "sms_head": "Паёмҳои охирин:", "bright": "Равшании экран {n}% шуд.", "perm_write": "Иҷозати «Тағйири танзимоти система»-ро диҳед ва фармонро дубора гӯед.", "sms_sent": "Паём ба «{a}» фиристода шуд.", "info": "Телефон: {model}, Android {ver}. Батарея: {bat}%. Барномаҳо: {apps}. Ҷойи озод: {free} ГБ. Равшании экран: {br}%.", "no_number": "Рақами «{a}» ёфт нашуд.", "calling": "Ба «{a}» занг мезанам.", "dial": "Рақами «{a}» дар тамос омода шуд. Тугмаи занг пахш кунед.", "fail": "Иҷро нашуд: {e}", "no_phone": "Ин амал танҳо дар телефони Android кор мекунад."},
    "ru": {"alarm": "Будильник установлен на {t}.", "alarm_ui": "Будильник на {t} подготовлен. Подтвердите его в приложении «Часы».",
           "timer": "Таймер установлен на {d}.", "flash_on": "Фонарик включён.", "flash_off": "Фонарик выключен.",
           "open_app": "Открываю «{a}».", "app_missing": "Приложение «{a}» на телефоне не найдено.",
           "settings": "Открыл настройки: {p}.", "panel": "Android не позволяет менять это без вашего участия. Открыл панель выбора.",
           "vol_up": "Громкость увеличена.", "vol_down": "Громкость уменьшена.", "vol_mute": "Звук выключен.", "vol_set": "Громкость {n}%.",
           "photo": "Камера открыта. Сделайте снимок.", "msg_ready": "Сообщение для «{a}» подготовлено. Нажмите в нём «Отправить».", "perm": "Запросил разрешение. Разрешите и повторите команду.", "no_sms": "Новых сообщений нет.", "sms_item": "Сообщение от {f}: {b}.", "sms_head": "Последние сообщения:", "bright": "Яркость экрана {n}%.", "perm_write": "Дайте разрешение «Изменение системных настроек» и повторите команду.", "sms_sent": "Сообщение отправлено: «{a}».", "info": "Телефон: {model}, Android {ver}. Батарея: {bat}%. Приложений: {apps}. Свободно: {free} ГБ. Яркость: {br}%.", "no_number": "Номер «{a}» не найден.", "calling": "Звоню: «{a}».", "dial": "Номер «{a}» набран. Нажмите кнопку вызова.", "fail": "Не удалось выполнить: {e}", "no_phone": "Это действие работает только на телефоне Android."},
    "en": {"alarm": "Alarm set for {t}.", "alarm_ui": "The alarm for {t} is ready. Confirm it in the Clock app.",
           "timer": "Timer set for {d}.", "flash_on": "Flashlight is on.", "flash_off": "Flashlight is off.",
           "open_app": "Opening “{a}”.", "app_missing": "The app “{a}” was not found on this phone.",
           "settings": "Opened settings: {p}.", "panel": "Android does not let me change this silently. I opened the selection panel.",
           "vol_up": "Volume up.", "vol_down": "Volume down.", "vol_mute": "Sound muted.", "vol_set": "Volume set to {n}%.",
           "photo": "Camera is open. Take the picture.", "msg_ready": "The message for “{a}” is ready. Tap Send in it.", "perm": "Permission requested. Allow it and say the command again.", "no_sms": "No new messages.", "sms_item": "Message from {f}: {b}.", "sms_head": "Latest messages:", "bright": "Screen brightness {n}%.", "perm_write": "Allow “Modify system settings” and say the command again.", "sms_sent": "Message sent to “{a}”.", "info": "Phone: {model}, Android {ver}. Battery: {bat}%. Apps: {apps}. Free space: {free} GB. Brightness: {br}%.", "no_number": "No number found for “{a}”.", "calling": "Calling “{a}”.", "dial": "The number for “{a}” is in the dialer. Tap the call button.", "fail": "Could not do it: {e}", "no_phone": "This action works only on an Android phone."},
}


SETTINGS_ACTIONS = {"wifi": "android.settings.WIFI_SETTINGS", "bluetooth": "android.settings.BLUETOOTH_SETTINGS",
                    "display": "android.settings.DISPLAY_SETTINGS", "sound": "android.settings.SOUND_SETTINGS",
                    "battery": "android.settings.BATTERY_SAVER_SETTINGS", "location": "android.settings.LOCATION_SOURCE_SETTINGS",
                    "airplane": "android.settings.AIRPLANE_MODE_SETTINGS", "apps": "android.settings.APPLICATION_SETTINGS",
                    "date": "android.settings.DATE_SETTINGS", "accessibility": "android.settings.ACCESSIBILITY_SETTINGS",
                    "main": "android.settings.SETTINGS"}


APP_ALIASES = {"whatsapp": ("com.whatsapp",), "telegram": ("org.telegram.messenger", "org.telegram.plus"), "youtube": ("com.google.android.youtube",),
               "instagram": ("com.instagram.android",), "tiktok": ("com.zhiliaoapp.musically", "com.ss.android.ugc.trill"),
               "chrome": ("com.android.chrome",), "facebook": ("com.facebook.katana",), "viber": ("com.viber.voip",),
               "gmail": ("com.google.android.gm",), "maps": ("com.google.android.apps.maps",), "spotify": ("com.spotify.music",)}


def format_duration(seconds, lang):
    h, rest = divmod(int(seconds), 3600)
    m, sec = divmod(rest, 60)
    unit = {"tg": ("соат", "дақиқа", "сония"), "ru": ("ч", "мин", "сек"), "en": ("h", "min", "s")}.get(lang, ("h", "min", "s"))
    parts = [("%d %s" % (v, u)) for v, u in zip((h, m, sec), unit) if v]
    return " ".join(parts) or "0 " + unit[2]


_TRANSLIT = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k",
             "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "ts",
             "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya", "ғ": "g", "ӣ": "i",
             "қ": "k", "ӯ": "u", "ҳ": "h", "ҷ": "j"}


def _app_key(text):
    out = "".join(_TRANSLIT.get(ch, ch) for ch in str(text).lower())
    return re.sub(r"[^a-z0-9]", "", out)


def match_installed_app(name, apps):
    """Package of the installed app that best fits the spoken / written name (exact, prefix, part of the name, then similar sound)."""
    import difflib
    want = _app_key(name)
    if not want or not apps:
        return None
    best, best_score = None, 0.0
    for label, pkg in apps:
        key = _app_key(label)
        if not key:
            continue
        if key == want:
            score = 3.0
        elif len(want) >= 3 and (key.startswith(want) or want.startswith(key)) and len(key) >= 3:
            score = 2.0 + min(len(key), len(want)) / max(len(key), len(want))
        elif len(want) >= 3 and (want in key or (len(key) >= 4 and key in want)):
            score = 1.5
        else:
            ratio = difflib.SequenceMatcher(None, want, key).ratio()
            score = ratio if ratio >= 0.72 else 0.0
        if score > best_score:
            best, best_score = pkg, score
    return best


LOCAL_SPLIT_RE = re.compile(r"\s*(?:,|;|\bва\b|\bҳам\b|\bи\b|\bа также\b|\band\b|\bthen\b|\bсипас\b|\bбаъд\b)\s*", re.I)


LOCAL_UNITS = ((re.compile(r"^(сония|сония|сек|секунд|second|sec|s)", re.I), 1),
               (re.compile(r"^(дақиқа|дакика|дақ|мин|минут|minute|min|m)", re.I), 60),
               (re.compile(r"^(соат|час|hour|hr|h)", re.I), 3600))


def _norm_digits(text):
    """'1о' typed with a letter instead of zero, extra spaces."""
    text = re.sub(r"(?<=\d)[оОoO](?![A-Za-zА-Яа-яЁёӢӣӮӯҒғҚқҲҳҶҷ])", "0", text)
    return text


_TORCH_RE = re.compile(r"фонарик|фонарь|чароғак|чирог|flashlight|torch", re.I)


_ON_RE = re.compile(r"включ|зажги|фурӯз|фуруз|равшан|гирён|turn on|switch on|\bon\b", re.I)


_OFF_RE = re.compile(r"выключ|погаси|хомӯш|хомуш|ӯчир|учир|turn off|switch off|\boff\b", re.I)


_DELAY_RE = re.compile(r"(?:через|баъд\s+аз|пас\s+аз|after|in)\s*(\d+)\s*([^\W\d_]+)", re.I)


_CANCEL_RE = re.compile(r"бекор|хомӯш|хомуш|ӯчир|учир|нест\s*кун|удали|отмени|отключи|выключи|cancel|delete|remove|turn off|\bstop\b|\boff\b", re.I)


_YES_RE = re.compile(r"^\s*(ҳа|ха|бале|оре|да|ага|ок|окей|yes|yep|yeah|sure|ok|okay|конечно|давай)(?!\w)", re.I)


_NO_RE = re.compile(r"^\s*(не|нет|no|nope|нахер|на|бас|стоп|cancel)(?!\w)", re.I)


_LIST_Q_RE = re.compile(r"кадом|кай\b|чанд|чӣ\s*хел|руйхат|рӯйхат|which|what|list|show|how many|какие|какой|какая|сколько|список|покажи|есть ли|ҳастанд|ҳаст\b|барои\s*ман", re.I)


_ALARM_WORD_RE = re.compile(r"будилник|будильник|alarm|таймер|timer", re.I)


_SET_VERB_RE = re.compile(r"гузор|танзим|насб|постав|заведи|\bset\b|create|разбуди|бедор\s*кун", re.I)


_LIST_STRONG_RE = re.compile(r"кадом|руйхат|рӯйхат|which|\blist\b|how many|какие|какой|сколько|список|чанд", re.I)


def is_alarm_list_question(text):
    t = str(text)
    if not (len(t) < 140 and _ALARM_WORD_RE.search(t) and _LIST_Q_RE.search(t)):
        return False
    if _CANCEL_RE.search(t) or re.search(r"\d{1,2}\s*[:.]\d{2}", t):
        return False
    return bool(_LIST_STRONG_RE.search(t) or not _SET_VERB_RE.search(t))


def parse_torch_timing(raw):
    """'turn on the torch, off after 2 seconds' / 'on in 5 seconds' -> one flashlight action with after/hold seconds."""
    low = raw.lower()
    if not _TORCH_RE.search(low):
        return None
    m = _DELAY_RE.search(low)
    if not m:
        return None
    secs = 0
    for rx, mult in LOCAL_UNITS:
        if rx.match(m.group(2)):
            secs = int(m.group(1)) * mult
            break
    if not 1 <= secs <= 24 * 3600:
        return None
    on, off = bool(_ON_RE.search(low)), bool(_OFF_RE.search(low))
    if on and off:
        return {"action": "flashlight", "state": "on", "hold": secs}
    if off:
        return {"action": "flashlight", "state": "off", "after": secs}
    if on:
        return {"action": "flashlight", "state": "on", "after": secs}
    return None


def parse_local_device(text, app_labels=()):
    """Simple phone commands understood without the server (alarm, timer, torch, volume, open app). Returns a list of actions."""
    out = []
    raw = _norm_digits(" ".join(str(text).split()))
    timed = parse_torch_timing(raw)
    if timed:
        return [timed]
    for part in [p for p in LOCAL_SPLIT_RE.split(raw) if p and p.strip()]:
        low = part.lower()
        act = None
        if _CANCEL_RE.search(low) and re.search(r"будилник|будильник|alarm|таймер|timer|\bвсё\b|\bвсе\b|ҳама|everything|\ball\b", low) \
                and not _TORCH_RE.search(low):
            what = "alarm" if re.search(r"будилник|будильник|alarm", low) else ("timer" if re.search(r"таймер|timer", low) else "all")
            act = {"action": "cancel", "what": what, "every": bool(re.search(r"ҳама|\bвсё\b|\bвсе\b|everything|\ball\b|every", low))}
            tm = re.search(r"(\d{1,2})\s*(?:[:.]|\s)\s*(\d{2})\b", low)
            if tm and what == "alarm" and int(tm.group(1)) < 24 and int(tm.group(2)) < 60:
                act["hour"], act["minute"] = int(tm.group(1)), int(tm.group(2))
            out.append(act)
            continue
        if re.search(r"будилник|будильник|alarm|бедор\s*кун|хезон|разбуди", low):
            m = re.search(r"(\d{1,2})\s*(?:[:.]|\s)\s*(\d{2})\b", low) or re.search(r"(?:соати|в|at|ба)?\s*(\d{1,2})\b()", low)
            if m:
                hour = int(m.group(1))
                minute = int(m.group(2)) if m.group(2) else 0
                if re.search(r"бегоҳ|шом|вечер|pm|evening|\bшаб\b|ночи|night", low) and hour < 12:
                    hour += 12
                if 0 <= hour <= 23 and 0 <= minute <= 59:
                    act = {"action": "alarm", "hour": hour, "minute": minute, "label": ""}
        elif re.search(r"таймер|timer", low):
            m = re.search(r"(\d+)\s*([^\W\d_]+)", low)
            if m:
                for rx, mult in LOCAL_UNITS:
                    if rx.match(m.group(2)):
                        seconds = int(m.group(1)) * mult
                        if 1 <= seconds <= 24 * 3600:
                            act = {"action": "timer", "seconds": seconds, "label": ""}
                        break
        elif re.search(r"фонарик|фонарь|чароғак|чирог|flashlight|torch", low):
            off = re.search(r"хомӯш|хомуш|выключ|погаси|off|ӯчир|учир", low)
            on = re.search(r"гирён|фурӯз|фуруз|равшан|включ|зажги|\bon\b|turn on", low)
            act = {"action": "flashlight", "state": "off" if off else ("on")}
        elif re.search(r"овоз|звук|громк|volume|sound", low):
            if re.search(r"хомӯш|хомуш|выключ|без звука|mute|silent", low):
                act = {"action": "volume", "mode": "mute", "level": 0}
            elif re.search(r"баланд|зиёд|больше|громче|louder|up|increase", low):
                act = {"action": "volume", "mode": "up", "level": 0}
            elif re.search(r"паст|кам|тише|меньше|lower|down|decrease", low):
                act = {"action": "volume", "mode": "down", "level": 0}
        elif re.search(r"^(?:лутфан\s+)?(?:барномаи?|приложение|app)?\s*(?:кушо|кушой|открой|запусти|open|launch)\b|(?:кушо|кушой|открой|запусти|open|launch)\s*$", low):
            name = re.sub(r"\b(кушо|кушой|барномаи?|барномаро|приложение|открой|запусти|open|launch|the|app|лутфан)\b", " ", low)
            name = " ".join(name.split()).strip(" .!?")
            name = re.sub(r"(?<=\S)ро$", "", name)
            if name:
                act = {"action": "open_app", "name": name}
        if act is not None:
            out.append(act)
    return out



class ChatMixin(object):
    """Methods of JarvisApp: Chat, bubbles, commands and intents, questions to the server."""

    def chat_title(self, chat=None):
        chat = chat or self.chats.current()
        return chat.get("title") or self.t("chat_default")

    def make_bubble(self, role, text, full_text=None):
        text = self.brand(text)
        if full_text is not None:
            full_text = self.brand(full_text)
        theme = THEMES[self.theme_index]
        user = role == "user"
        accent = hex_color(theme["accent"])[:3]
        if user:
            tint, fill, who = accent, 0.20, self.t("you")
            who_color = (1, 1, 1, 0.9) if base.UI_LIGHT else (accent[0], accent[1], accent[2], 1)
        else:
            tint, fill, who = (0.05, 0.07, 0.14), 0.55, self.assistant_name
            who_color = (accent[0], accent[1], accent[2], 1)
        # ChatGPT-like transcript: user messages appear in a distinct rounded
        # accent bubble; JARVIS replies use the full available width on the
        # dark background. Keep the animated engine area unchanged in size.
        bubble = BoxLayout(orientation="vertical", size_hint=(None, None),
                           padding=[dp(14), dp(11), dp(14), dp(11)] if user else [dp(12), dp(9), dp(12), dp(7)],
                           spacing=dp(4))
        bubble.bind(minimum_height=bubble.setter("height"))
        accent2 = hex_color(theme["accent2"])[:3]
        panel = hex_color(theme["panel"])[:3]
        if user:
            # User bubble: tinted glass with a soft accent light from the top.
            flat_style(bubble, (*accent, 0.80 if base.UI_LIGHT else 0.22), dp(18), sheen_rgb=accent2)
        else:
            # Assistant reply: a very light glass card so the text sits on a calm surface.
            flat_style(bubble, (*panel, 0.30), dp(16))
        caption = Label(text=who, font_size=dp(10), bold=True, color=who_color,
                        halign="right" if user else "left", valign="middle",
                        size_hint_y=None, height=dp(14))
        caption.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        bubble.add_widget(caption)
        label = EmojiLabel(text="", font_size=dp(15),
                           color=(1, 1, 1, 1) if user else hex_color(theme["text"]),
                           halign="right" if user else "left", valign="top", size_hint_y=None)
        media_items = MEDIA_RE.findall(str(text))
        label.set_plain(strip_media(text) if media_items else text)
        label.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        label.bind(texture_size=lambda inst, ts: setattr(inst, "height", ts[1]))
        user_media = user and bool(media_items)
        rich = (not user) and has_rich_blocks(text)
        if rich:
            try:
                self._build_rich(bubble, text, theme, accent)
            except Exception:
                save_crash("Rich message failed:\n" + traceback.format_exc())
                rich = False
            else:
                media_items = []
        if not user_media and not rich:
            bubble.add_widget(label)
        if user_media:
            try:
                paths = [pm.strip() for km, pm in media_items if os.path.isfile(pm.strip())]
                squares = [pm for pm in paths if self._kind_of_path(pm) != "audio"]
                for pm in paths:
                    if self._kind_of_path(pm) == "audio":
                        bubble.add_widget(AudioCard(self, pm, accent, hex_color(theme["text"])))
                if squares:
                    cols = 1 if len(squares) == 1 else 2 if len(squares) in (2, 4) else 3
                    grid = GridLayout(cols=cols, spacing=dp(6), size_hint_y=None)
                    tiles = [self._media_tile(dp(90), pm, "", self.open_media) for pm in squares]
                    for tl in tiles:
                        grid.add_widget(tl)

                    def fit_grid(inst, width, tl_list=tiles, c=cols):
                        side = (width - dp(6) * (c - 1)) / float(c)
                        side = max(dp(60), min(side, dp(210) if c == 1 else dp(150)))
                        for tl in tl_list:
                            tl.size = (side, side)
                        rows = int(math.ceil(len(tl_list) / float(c)))
                        inst.height = rows * side + (rows - 1) * dp(6)
                        inst.cols = c
                        inst.size_hint_x = None
                        inst.width = c * side + (c - 1) * dp(6)
                    grid.bind(width=fit_grid)
                    holder = AnchorLayout(anchor_x="right", size_hint_y=None, height=dp(100))
                    holder.add_widget(grid)
                    bubble.add_widget(holder)
                    bubble.bind(width=lambda inst, w, g=grid, h=holder, f=fit_grid: (f(g, w - dp(24)), setattr(h, "height", g.height)))
                    fit_grid(grid, dp(270))
                    holder.height = grid.height
                state = getattr(self, "_delivery", {}).get(paths[-1]) if paths else None
                if state:
                    dl = make_label("", 11, muted(), False, size_hint_y=None, height=dp(16), halign="right")
                    dl.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
                    for pm in paths:
                        self._delivery_labels[pm] = dl
                    self._paint_delivery(dl, state)
                    if state == "sending":
                        bar = IndeterminateBar(color=accent)
                        self._delivery_bars[paths[-1]] = bar
                        bubble.add_widget(bar)
                    bubble.add_widget(dl)
            except Exception:
                save_crash("Media bubble failed:\n" + traceback.format_exc())
        else:
          for kind_m, path_m in media_items:
            path_m = path_m.strip()
            if not os.path.isfile(path_m):
                continue
            try:
                if kind_m == "img":
                    from kivy.uix.image import Image as KivyImage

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
            except Exception:
                save_crash("Media bubble failed:\n" + traceback.format_exc())
        if user_media and strip_media(text):
            bubble.add_widget(label)
        if False and RETRY_MARK in str(text) and getattr(self, "_retry", None) is not None:
            retry_btn = GlassButton(text=self.t("retry_btn"), tint=accent, active=True, radius=12, size_hint_y=None,
                                    height=dp(40), font_size=dp(14), color=hex_color(theme["text"]))

            def do_retry(btn):
                btn.disabled = True
                btn.opacity = 0.4
                self.retry_last()

            retry_btn.bind(on_release=do_retry)
            bubble.add_widget(retry_btn)
        message = strip_media(full_text if full_text is not None else text)
        if not user and message.strip():
            icon_color = (*hex_color(theme["text"])[:3], 0.8)
            actions = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36), spacing=dp(4))
            copy_btn = FlatIconButton(icon_kind="copy", icon_rgba=icon_color,
                                      size_hint=(None, None), size=(dp(36), dp(36)))
            read_btn = FlatIconButton(icon_kind="speaker", icon_rgba=icon_color,
                                      size_hint=(None, None), size=(dp(36), dp(36)))
            copy_btn.bind(on_release=lambda btn, m=message: self.copy_message(m, btn))
            read_btn.bind(on_release=lambda btn, m=message: self.read_message(m))
            actions.add_widget(copy_btn)
            actions.add_widget(read_btn)
            actions.add_widget(Widget())
            bubble.add_widget(actions)
        row = BoxLayout(orientation="horizontal", size_hint=(1, None))
        row.jarvis_label = label
        # Explicitly size each bubble from the full chat-row width. This avoids
        # Kivy measuring assistant replies only as wide as their text texture.
        def fit_bubble_width(instance, width):
            target = width * (0.86 if user else 0.99)
            bubble.width = max(dp(80), target)
        row.bind(width=fit_bubble_width)
        bubble.width = dp(300)
        bubble.bind(height=lambda inst, h: setattr(row, "height", h))
        if user:
            row.add_widget(Widget())
            row.add_widget(bubble)
        else:
            row.add_widget(bubble)
            row.add_widget(Widget())
        return row

    def _init_chat_fade_overlay(self, theme):
        """Create a narrow fade overlay clipped to the visible chat viewport.

        The overlay is background-colored, so it visually dissolves whatever
        part of a message frame reaches the top/bottom edge. It does not change
        the alpha of the message Label or fade the entire message.
        """
        bg = hex_color(theme["background"])
        self._chat_fade_rects = []
        self._chat_fade_colors = []
        # Twelve half-dp strips on each edge create a smoother, narrow fade.
        # The edge is covered most strongly; each strip inward is lighter.
        with self.chat_scroll.canvas.after:
            for i in range(24):
                layer = i % 12
                alpha = 0.88 * (1.0 - (layer / 12.0))
                c = Color(bg[0], bg[1], bg[2], alpha)
                r = Rectangle(pos=(0, 0), size=(0, 0))
                self._chat_fade_colors.append(c)
                self._chat_fade_rects.append(r)
        self.update_chat_fades()

    def update_chat_fades(self, *_):
        """Position the edge-fade strips without changing message opacity."""
        if not getattr(self, "_chat_fade_rects", None):
            return
        x, y = self.chat_scroll.pos
        w, h = self.chat_scroll.size
        strip_h = dp(0.5)
        for i, rect in enumerate(self._chat_fade_rects):
            layer = i % 12
            if i < 12:
                # Top edge: strongest strip at the very top.
                rect.pos = (x, y + h - strip_h * (layer + 1))
            else:
                # Bottom edge: strongest strip at the very bottom.
                rect.pos = (x, y + strip_h * layer)
            rect.size = (w, strip_h)

    def scroll_chat_down(self):
        def finish_scroll(_dt):
            self.chat_scroll.scroll_y = 0
            self.update_chat_fades()
        Clock.schedule_once(finish_scroll, 0.15)

    def render_chat(self):
        self._chips_row = None
        self.chat_box.clear_widgets()
        chat = self.chats.current()
        messages = chat["messages"][-100:]
        self.chat_placeholder = not messages
        if not messages:
            self.chat_box.add_widget(self.make_bubble("jarvis", self.notice or self.t("welcome")))
            self.notice = None
        for m in messages:
            self.chat_box.add_widget(self.make_bubble(m["role"], m["text"]))
        self.response_title.text = self.chat_title(chat)
        if getattr(self, "_send_state", "idle") in ("sending", "failed"):
            self._send_render(self._send_state)
        Clock.schedule_once(lambda dt: self.update_chat_fades(), 0.2)
        self.scroll_chat_down()

    def pull_chats(self):
        """Bring the account's chats to this phone (after sign-in, and when the app starts)."""
        if not self.server_token.strip():
            return

        def job():
            try:
                data = self._json_call("GET", "/chats", None, timeout=60)
                chats = data.get("chats", []) if isinstance(data, dict) else []
                Clock.schedule_once(lambda d: self._merge_chats(chats), 0)
            except Exception:
                pass

        threading.Thread(target=job, daemon=True).start()

    def _merge_chats(self, remote):
        changed = False
        for item in remote:
            try:
                chat_id = str(item["id"])
                messages = [{"role": m["role"], "text": str(m["text"]), "time": str(m.get("time", ""))}
                            for m in item.get("messages", []) if m.get("role") in ("user", "jarvis")]
                local = self.chats.get(chat_id)
                if chat_id in self.chats.deleted:
                    continue
                if local is None:
                    self.chats.chats.append({"id": chat_id, "title": str(item.get("title", "")), "created": str(item.get("created", "")) or ChatStore.now(),
                                             "updated": str(item.get("updated", "")) or ChatStore.now(), "messages": messages})
                    local = self.chats.get(chat_id)
                    changed = True
                elif str(item.get("updated", "")) > str(local.get("updated", "")) and len(messages) >= len(local.get("messages", [])):
                    local["messages"], local["title"], local["updated"] = messages, str(item.get("title", "")), str(item["updated"])
                    changed = True
                else:
                    continue
                self.chats.synced[chat_id] = ChatStore.signature(local)
            except Exception:
                continue
        self._chats_pulled = True
        if changed:
            self.chats.save()
            try:
                self.render_chat()
            except Exception:
                pass

    def _switch_chat_owner(self):
        """A different account signed in on this phone: its chats must not be mixed with the previous person's."""
        try:
            owner = self.store.get("chats_owner")["name"] if self.store.exists("chats_owner") else ""
        except Exception:
            owner = ""
        if owner and owner.lower() != self.username.lower():
            self.chats.chats, self.chats.deleted, self.chats.synced, self.chats.current_id = [], [], {}, None
            self.chats.new_chat()
        try:
            self.store.put("chats_owner", name=self.username)
        except Exception:
            pass
        self._chats_pulled = False

    def _cancel_things(self, act, activity, Intent):
        """Cancels alarms and timers. What the assistant set is cancelled at once; when it set nothing the user is asked first,
        and after a 'yes' everything is switched off (the Clock app decides what it supports)."""
        from jnius import autoclass
        what = str(act.get("what", "all"))
        AlarmClock = autoclass("android.provider.AlarmClock")
        made = self._made_load()
        mine = [d for d in made if what == "all" or d.get("k") == what]
        confirmed = bool(act.get("confirmed"))
        every = bool(act.get("every")) or confirmed
        if not mine and not every and act.get("hour") is None and what in ("alarm", "timer", "all"):
            self._confirm_act = (dict(act, confirmed=True), time.monotonic() + 120)
            return self.t("cancel_ask")
        sent = False
        if what in ("alarm", "all"):
            items = [(int(d.get("h", 0)), int(d.get("m", 0))) for d in mine if d.get("k") == "alarm"]
            if act.get("hour") is not None:
                items = [(int(act["hour"]), int(act["minute"]))]
            for item in items:
                try:
                    intent = Intent(AlarmClock.ACTION_DISMISS_ALARM)
                    intent.putExtra("android.intent.extra.alarm.SEARCH_MODE", "android.time")
                    intent.putExtra(AlarmClock.EXTRA_HOUR, int(item[0]))
                    intent.putExtra(AlarmClock.EXTRA_MINUTES, int(item[1]))
                    activity.startActivity(intent)
                    sent = True
                except Exception:
                    save_crash("Dismiss alarm failed:\n" + traceback.format_exc())
            if every and act.get("hour") is None:
                try:
                    intent = Intent(AlarmClock.ACTION_DISMISS_ALARM)
                    intent.putExtra("android.intent.extra.alarm.SEARCH_MODE", "android.all")
                    activity.startActivity(intent)
                    sent = True
                except Exception:
                    save_crash("Dismiss all alarms failed:\n" + traceback.format_exc())
        if what in ("timer", "all") and (every or any(d.get("k") == "timer" for d in mine)):
            try:
                activity.startActivity(Intent(AlarmClock.ACTION_DISMISS_TIMER))
                sent = True
            except Exception:
                save_crash("Dismiss timer failed:\n" + traceback.format_exc())
        self._made_save([d for d in made if d not in mine] if act.get("hour") is None else made)
        parts = []
        if what == "all" and not mine and not confirmed:
            pass
        if what == "all":
            try:
                self._torch_set(False)
                parts.append(self.t("cancel_torch"))
            except Exception:
                pass
        if sent:
            parts.append(self.t("cancel_sent"))
        return "\n".join(parts) or self.t("cancel_none")

    def _send_message_action(self, act, M, activity, Intent):
        """Prepares the message in WhatsApp / Telegram / SMS with the right contact; the user taps Send (Android does not allow more)."""
        from urllib.parse import quote
        from jnius import autoclass
        Uri = autoclass("android.net.Uri")
        app, text, to = str(act.get("app", "sms")), str(act.get("text", "")), str(act.get("to", "")).strip()
        digits = re.sub(r"[^0-9+]", "", to)
        number = digits if len(re.sub(r"\D", "", digits)) >= 7 else ""
        if to and not number:
            from android.permissions import check_permission
            if not check_permission("android.permission.READ_CONTACTS"):
                self._perm_ok("android.permission.READ_CONTACTS")
                return M["perm"]
            number = self._contact_number(to)
        clean = re.sub(r"\D", "", number)
        label = {"whatsapp": "WhatsApp", "telegram": "Telegram", "sms": "SMS"}[app]
        if app == "sms" and number and SMS_DIRECT_SEND:
            if not self._perm_ok("android.permission.SEND_SMS"):
                return M["perm"]
            SmsManager = autoclass("android.telephony.SmsManager")
            manager = SmsManager.getDefault()
            parts = manager.divideMessage(text)
            if parts.size() > 1:
                manager.sendMultipartTextMessage(number, None, parts, None, None)
            else:
                manager.sendTextMessage(number, None, text, None, None)
            return M["sms_sent"].format(a=(to or number))
        if to and not number and app == "sms":
            return M["no_number"].format(a=to)
        if app == "sms":
            intent = Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:" + (number or "")))
            intent.putExtra("sms_body", text)
            activity.startActivity(intent)
            return M["msg_ready"].format(a=(to or label))
        try:  # матнро ба клипборд низ нусха мекунем: агар WhatsApp матнро нагирад, корбар онро часбонда метавонад
            from kivy.core.clipboard import Clipboard  # клипборди Kivy
            Clipboard.copy(text)  # матни паёмро нусха мекунем
        except Exception:  # агар нусха нашуд
            pass  # хомӯш мегузарем
        save_crash("send_message info: app=%s to_len=%d number_len=%d text_len=%d" % (app, len(to), len(clean), len(text)))  # сабт барои ташхис (бе матни худи паём)
        if app == "whatsapp" and clean and text.strip():  # агар рақам ва матн ҳаст
            intent = Intent(Intent.ACTION_VIEW, Uri.parse("https://api.whatsapp.com/send?phone=%s&text=%s" % (clean, quote(text, safe=""))))  # суроғаи расмии WhatsApp бо матни пурра рамзшуда
            intent.setPackage("com.whatsapp")
            try:
                activity.startActivity(intent)
            except Exception:
                intent.setPackage("com.whatsapp.w4b")
                activity.startActivity(intent)
            return M["msg_ready"].format(a=(to or label))
        share = Intent(Intent.ACTION_SEND)
        share.setType("text/plain")
        share.putExtra(Intent.EXTRA_TEXT, text)
        share.setPackage("com.whatsapp" if app == "whatsapp" else "org.telegram.messenger")
        activity.startActivity(share)
        return M["msg_ready"].format(a=label + (" › " + to if to else ""))

    def _start_chat_analysis(self, chat_id, question):
        if not self.server_token.strip():
            self._media_done(chat_id, self.t("server_missing"))
            return
        self.set_orb_state("thinking")
        self.busy_start("think")
        dirty, deleted = self._sync_snapshot()

        def job():
            try:
                done, gone = self._sync_send(dirty, deleted)          # the account must hold the latest chats first
                Clock.schedule_once(lambda d: self._sync_applied(done, gone), 0)
                result = self._json_call("POST", "/chats/analyze", {"question": question[:1000], "language": self._lang_code(), "name": self.person_name()}, timeout=170)
                answer = str(result.get("answer", "")) or self.t("file_no_answer")
                self._bg_notify()
                Clock.schedule_once(lambda d: self._finish_server_answer(chat_id, answer), 0)
            except Exception as exc:
                message = self.friendly_error(exc)
                self._bg_notify()
                Clock.schedule_once(lambda d: self._media_done(chat_id, message), 0)

        threading.Thread(target=job, daemon=True).start()

    def _show_skeleton(self):
        self._remove_skeleton()
        theme = THEMES[self.theme_index]
        accent = hex_color(theme["accent"])[:3]
        card = BoxLayout(orientation="vertical", size_hint=(0.82, None), height=dp(268), padding=dp(12), spacing=dp(8))
        frost(card, 18, (0.05, 0.07, 0.14), 0.55, 0.30)
        card.add_widget(make_label(self.assistant_name, 11, theme["accent"], True, size_hint_y=None, height=dp(16), halign="left"))
        card.add_widget(SkeletonRect(color=accent))
        card.add_widget(SkeletonRect(color=accent, size_hint_y=None, height=dp(12)))
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(276), padding=(dp(6), dp(4)))
        row.add_widget(card)
        row.add_widget(Widget())
        self._skeleton = row
        self.chat_box.add_widget(row)
        self.scroll_chat_down()

    def _remove_skeleton(self):
        row = getattr(self, "_skeleton", None)
        if row is not None and row.parent is not None:
            row.parent.remove_widget(row)
        self._skeleton = None

    def append_bubble(self, role, text):
        self._chips_hide()
        self.chat_box.add_widget(self.make_bubble(role, text))
        if role == "jarvis" and len(str(text)) >= 160 and RETRY_MARK not in str(text) and not getattr(self, "_ob_active", False):
            self._chips_show(str(text))
        Clock.schedule_once(lambda dt: self.update_chat_fades(), 0.1)
        self.scroll_chat_down()

    def _chip_ask(self, key):
        self._chips_hide()
        self.command_input.text = self.t(key)
        Clock.schedule_once(lambda dt: self.send_command(), 0.05)

    def add_chat_message(self, chat_id, role, text):
        text = self.brand(text)
        self.chats.add_message(chat_id, role, text)
        if role == "jarvis" and RETRY_MARK not in str(text):
            self._library_auto(text)
        if role == "user":
            self.hide_intro()
        if role == "jarvis":
            if RETRY_MARK in str(text):
                self._send_fail()
            else:
                self._send_ok()
            self.busy_stop()
            self._remove_skeleton()
            if self.app_paused:
                self.notify_answer()
                self._hold_awake(False)
        if self.chats.current_id != chat_id:
            return
        if self.chat_placeholder:
            self.render_chat()
        else:
            self.append_bubble(role, text)
            self.response_title.text = self.chat_title()

    def show_response(self, message):
        self.add_chat_message(self.chats.current_id, "jarvis", message)

    def new_chat(self):
        chat = self.chats.new_chat()
        self.chats.open_chat(chat["id"])
        self.render_chat()

    def open_chat(self, chat_id):
        self.chats.open_chat(chat_id)
        self.render_chat()
        if getattr(self, "chats_popup", None) is not None:
            self.chats_popup.dismiss()

    def busy_start(self, kind="think"):
        """While an answer is not fully shown, the status line cycles through several waiting phrases."""
        self._busy = True
        phrases = BUSY_PHRASES.get(self.language, BUSY_PHRASES["tg"]).get(kind) or BUSY_PHRASES["tg"]["think"]  # рӯйхати ибораҳо барои ин забон ва навъ
        for ev in (self._busy_ev, self._busy_safety):  # ҳар ду таймери кӯҳнаро мебинем
            if ev is not None:  # агар таймер ҳаст
                ev.cancel()  # онро бекор мекунем
        self._busy_i = 0  # ҳисобкунакро аз сифр оғоз мекунем
        queue = []  # навбати ибораҳои омехташуда (аввал холӣ)
        last = [getattr(self, "_busy_last", "")]  # ибораи охирине, ки пештар нишон дода шуда буд

        def next_phrase():
            if not queue:  # агар ҳама ибораҳо истифода шуданд
                fresh = list(phrases)  # нусхаи рӯйхатро мегирем
                random.shuffle(fresh)  # онро тасодуфӣ омехта мекунем
                if len(fresh) > 1 and fresh[0] == last[0]:  # агар аввалин ибора ҳамонест, ки охирин буд
                    fresh[0], fresh[-1] = fresh[-1], fresh[0]  # онро ба охир мегузаронем, то пай дар пай такрор нашавад
                queue.extend(fresh)  # навбатро пур мекунем
            phrase = queue.pop(0)  # ибораи навбатиро мегирем
            last[0] = phrase  # ба ёд мегирем, ки охирин кадом буд
            self._busy_last = phrase  # онро барои даври навбатӣ нигоҳ медорем
            return phrase  # ибораро бармегардонем

        def tick(dt):
            label = getattr(self, "status_label", None)  # хати ҳолат (зери орб)
            if label is None or not self._busy:  # агар хат нест ё интизорӣ тамом шуд
                return False  # таймерро қатъ мекунем
            label.text = next_phrase()  # ибораи навро менависем
            self._busy_i += 1  # ҳисобкунакро зиёд мекунем
            return True  # таймер идома меёбад

        tick(0)
        self._pulse_start()
        self._busy_ev = Clock.schedule_interval(tick, 2.2)
        self._busy_safety = Clock.schedule_once(lambda dt: self.busy_stop(), 150)

    def busy_stop(self):
        if not self._busy:
            return
        self._busy = False
        self._pulse_stop()
        for ev in (self._busy_ev, self._busy_safety):
            if ev is not None:
                ev.cancel()
        self._busy_ev = self._busy_safety = None
        label = getattr(self, "status_label", None)
        if label is not None:
            label.text = self.t("speaking" if getattr(self, "orb_state", "idle") == "speaking" else "ready")

    def _set_busy(self, message):
        self.set_orb_state("thinking")
        self.busy_start("image" if message == self.t("media_image") else "think")

    def _job_generate(self, chat_id, prompt):
        try:
            body = json.dumps({"prompt": prompt[:500], "language": self._lang_code()}, ensure_ascii=False).encode("utf-8")
            headers, data = self._server_call("/image/generate", body, "application/json", timeout=150)
            ext = ".png" if headers.get("content-type", "").startswith("image/png") else ".jpg"
            path = self._save_private(data, "jarvis_image" + ext)
            text = self.t("image_ready") + "\n[[img:" + path + "]]"
            say = self.t("image_ready")
        except Exception as exc:
            save_crash("Image generation failed:\n" + traceback.format_exc())
            text, say = self.t("image_failed").format(self.friendly_error(exc)), ""
        self._bg_notify()
        Clock.schedule_once(lambda dt: self._media_done(chat_id, text, say), 0)

    def _job_search(self, chat_id, query):
        import ssl
        try:
            body = json.dumps({"query": query[:200], "language": self._lang_code(), "limit": 4}, ensure_ascii=False).encode("utf-8")
            _headers, data = self._server_call("/image/search", body, "application/json", timeout=60)
            results = json.loads(data.decode("utf-8")).get("results", [])
            try:
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except Exception:
                ctx = None
            lines = [self.t("search_title")]
            count = 0
            for item in results[:4]:
                try:
                    req = urllib.request.Request(item["thumb"], headers={"User-Agent": "SAI-app/1.0"})
                    with urllib.request.urlopen(req, timeout=25, context=ctx) as response:
                        blob = response.read(6 * 1024 * 1024)
                    ext = ".png" if blob[:4] == b"\x89PNG" else ".jpg"
                    path = self._save_private(blob, "photo" + ext)
                    caption = item.get("title", "")[:60] + (" – " + item["license"] if item.get("license") else "")
                    lines.append(caption + "\n[[img:" + path + "]]")
                    count += 1
                except Exception:
                    save_crash("Search thumbnail failed:\n" + traceback.format_exc())
            text = "\n".join(lines) if count else self.t("search_none")
        except Exception as exc:
            save_crash("Image search failed:\n" + traceback.format_exc())
            text = self.t("image_failed").format(self.friendly_error(exc))
        self._bg_notify()
        Clock.schedule_once(lambda dt: self._media_done(chat_id, text, ""), 0)

    # ---- "sending" strip under the chat: progress while the command travels, a retry icon when it did not arrive ----
    def _send_begin(self, resend):
        """resend(): sends the SAME command again (the message is already in the chat and is not added twice)."""
        self._send_resend = resend
        self._send_render("sending")
        try:
            ev = getattr(self, "_send_timeout_ev", None)
            if ev is not None:
                ev.cancel()
            self._send_timeout_ev = Clock.schedule_once(lambda dt: self._send_fail() if self._send_state == "sending" else None, 50)
        except Exception:
            pass

    def _send_ok(self):
        if getattr(self, "_send_state", "idle") in ("sending", "failed"):
            self._send_render("sent")
            Clock.schedule_once(lambda dt: self._send_render("idle") if self._send_state == "sent" else None, 1.7)

    def _send_fail(self):
        if getattr(self, "_send_state", "idle") != "idle" or getattr(self, "_send_resend", None) or getattr(self, "_retry", None):
            self._send_render("failed")

    def _send_tap_retry(self, *_):
        fn = getattr(self, "_retry", None)
        if fn is not None:
            self._retry = None
            self._send_begin(fn)
            fn()
            return
        again = getattr(self, "_send_resend", None)
        if again is not None:
            self._send_begin(again)
            again()

    def _send_render(self, state):
        """Under the user's message (right side): a thin progress bar while it travels, a small check that fades, or a retry icon."""
        strip = getattr(self, "send_strip", None)
        self._send_state = state
        if strip is None:
            return
        try:
            for w in list(strip.children):
                for sub in ([w] + list(getattr(w, "children", []))):
                    if isinstance(sub, IndeterminateBar):
                        sub.stop()
            Animation.cancel_all(strip)
            if strip.parent is not None:
                strip.parent.remove_widget(strip)
            strip.clear_widgets()
            if state == "idle":
                return
            theme = THEMES[self.theme_index]
            accent = hex_color(theme["accent"])[:3]
            strip.opacity = 1
            strip.size_hint_y = None
            strip.add_widget(Widget())
            if state == "sending":
                strip.height = dp(20)
                col = BoxLayout(orientation="vertical", spacing=dp(2), size_hint=(None, 1), width=dp(96), padding=(0, dp(6), 0, 0))
                col.add_widget(IndeterminateBar(color=accent))
                strip.add_widget(col)
            elif state == "sent":
                strip.height = dp(20)
                strip.add_widget(IconButton(kind="check", icon_rgba=hex_color(ok_color()), alpha=0.0, size_hint=(None, None), size=(dp(18), dp(18))))
                strip.add_widget(make_label(self.t("st_sent"), 10, ok_color(), False, size_hint=(None, 1), width=dp(58), halign="left"))
                Clock.schedule_once(lambda dt: Animation(opacity=0, d=0.7, t="in_quad").start(strip) if self._send_state == "sent" else None, 0.9)
            else:                                      # failed
                strip.height = dp(40)
                strip.add_widget(make_label(self.t("st_failed"), 12, danger_color(), True, size_hint=(None, 1), width=dp(84), halign="right"))
                btn = IconButton(kind="retry", tint=accent, alpha=0.22, radius=16, icon_rgba=hex_color(theme["text"]),
                                 size_hint=(None, None), size=(dp(36), dp(36)), pos_hint={"center_y": 0.5})
                btn.bind(on_release=self._send_tap_retry)
                strip.add_widget(btn)
            box = getattr(self, "chat_box", None)
            if box is not None:
                box.add_widget(strip)
                self.scroll_chat_down()
        except Exception:
            save_crash("Send strip failed:\n" + traceback.format_exc())

    def friendly_error(self, exc):
        """A short, non-technical error text in the app language. Details go to the crash log only."""
        if isinstance(exc, LocalizedError):
            return str(exc)
        code = ""
        key = "err_generic"
        if isinstance(exc, urllib.error.HTTPError):
            c = int(exc.code)
            code = " [%d]" % c
            if c in (401, 403):
                key = "server_missing"
                Clock.schedule_once(lambda dt: self._session_expired(), 0)
            elif c == 413:
                key = "file_too_big"
            elif c == 415:
                key = "err_unsupported"
            elif c == 422:
                key = "err_cannot"
            elif c == 429:
                key = "err_too_many"
            elif c in (400, 404):
                key = "err_bad"
            elif c >= 500:
                key = "err_busy"
            try:                                    # short technical hint from the server (provider names only)
                detail = json.loads(exc.read(400).decode("utf-8", "replace")).get("detail", "")
                if isinstance(detail, str) and detail:
                    code += "\n" + detail[:300]
            except Exception:
                pass
        elif isinstance(exc, TimeoutError) or "timed out" in str(exc).lower():
            key = "err_timeout"
        elif isinstance(exc, OSError) or str(exc) == "network":
            key = "err_network"
        else:
            where = ""
            try:                                             # where it happened: our last two code lines
                tb = exc.__traceback__
                mine = []
                while tb is not None:
                    if str(tb.tb_frame.f_code.co_filename).endswith("main.py"):
                        mine.append(tb.tb_frame.f_code.co_name[:22] + ":" + str(tb.tb_lineno))
                    tb = tb.tb_next
                if mine:
                    where = " @" + ">".join(mine[-2:])
            except Exception:
                pass
            code = " [" + type(exc).__name__[:30] + where + "]"
        return self.t(key) + code

    def _stream_chunks(self, chunks, fetch_path, gen, on_fail):
        self._stream_active = True
        try:
            self._stream_chunks_run(chunks, fetch_path, gen, on_fail)
        finally:
            self._stream_active = False

    def _stream_chunks_run(self, chunks, fetch_path, gen, on_fail):
        if not chunks:
            Clock.schedule_once(lambda dt: self._voice_ready(), 0)
            return
        got = {}
        started_fetch = {}

        def fetch(i):
            got[i] = self._fetch_piece(fetch_path, chunks[i])

        fetch(0)
        for i in range(len(chunks)):
            if gen != getattr(self, "_tajik_gen", 0):
                Clock.schedule_once(lambda dt: self._voice_ready(), 0)
                return                      # stopped by the user
            if not got.get(i):
                if on_fail is not None:
                    on_fail(chunks[i:])     # the rest is read by the phone's own voice
                else:
                    Clock.schedule_once(lambda dt: self._note_tajik_voice_error(self.t("err_generic")), 0)
                    Clock.schedule_once(lambda dt: self._voice_ready(), 0)
                return
            following = None
            for j in (i + 1, i + 2):        # the next two pieces are made while this one is spoken
                if j < len(chunks) and j not in started_fetch:
                    started_fetch[j] = threading.Thread(target=fetch, args=(j,), daemon=True)
                    started_fetch[j].start()
            following = started_fetch.get(i + 1)
            started = threading.Event()

            def play(dt, path=got[i], size=len(chunks[i])):
                self.set_orb_state("speaking", min(20.0, 1.0 + size * 0.08))
                self._play_server_audio(path)
                started.set()

            Clock.schedule_once(play, 0)
            started.wait(5)
            time.sleep(0.25)
            while gen == getattr(self, "_tajik_gen", 0):
                player = getattr(self, "_server_speech_player", None)
                try:
                    playing = bool(player is not None and player.isPlaying())
                except Exception:
                    playing = False
                if not playing:
                    break
                time.sleep(0.05)
            if following is not None:
                following.join(timeout=100)
        if gen == getattr(self, "_tajik_gen", 0):
            Clock.schedule_once(lambda dt: self.set_orb_state("idle"), 0)

    def send_command(self, *_):
        if not hasattr(self, "command_input"):
            return
        command_text = self.command_input.get_text().strip()
        pending = getattr(self, "_pending_attachment", None)
        if not command_text and not pending:
            return
        self._chips_hide()
        self.close_attach_panel()
        self.command_input.text = ""
        self.command_input.clear_native()
        self.ensure_notification_permission()
        chat_id = self.chats.current_id
        if pending:                         # pictures/files/videos + the typed instruction go to the AI
            queue = list(getattr(self, "_pending_list", None) or [pending])
            self._pending_attachment = None
            self._pending_list = []
            self._refresh_attach_strip()
            self._sync_action_mode()
            markers = "".join(("[[img:" if a["mime"].startswith("image/") else "[[file:") + a["path"] + "]]\n" for a in queue).rstrip("\n")
            shown = (command_text + "\n" if command_text else "") + markers
            for a in queue:
                self._set_delivery(a["path"], "sending")
            self.add_chat_message(chat_id, "user", shown)
            for fact in extract_facts(command_text):
                self.profile.add(fact)
            first = queue[0]
            self._att_queue = [(chat_id, a, command_text) for a in queue[1:]]
            self._send_begin(lambda: self._process_attachment(chat_id, first, command_text))
            self._process_attachment(chat_id, first, command_text)
            return
        # Keep prior turns for the API before adding the current user message.
        chat = self.chats.get(chat_id) or self.chats.current()
        history = []
        for item in chat.get("messages", [])[-24:]:
            role = "assistant" if item.get("role") == "jarvis" else item.get("role")
            if role in ("user", "assistant") and item.get("text"):
                history.append({"role": role, "content": MEDIA_RE.sub("[акс/файл]", self.brand(item["text"])).replace(RETRY_MARK, "")[:4000]})
        history = self._with_memory(chat_id, history, command_text)
        for fact in extract_facts(command_text):
            self.profile.add(fact)
        self.add_chat_message(chat_id, "user", command_text)

        def route():
            conf = getattr(self, "_confirm_act", None)
            if conf:
                self._confirm_act = None
                if time.monotonic() < conf[1]:
                    if _YES_RE.match(command_text):
                        self.deliver_answer(chat_id, self._device_execute_many([conf[0]]))
                        return
                    if _NO_RE.match(command_text):
                        self.deliver_answer(chat_id, self.t("cancel_no"))
                        return
            if is_alarm_list_question(command_text):
                self.deliver_answer(chat_id, self._alarms_list_text())
                return
            if parse_chats_analysis(command_text):
                self._start_chat_analysis(chat_id, command_text)
                return
            media = parse_media_intent(command_text)
            if media is None and is_photo_followup(command_text):
                earlier = [m.get("text", "") for m in (self.chats.get(chat_id) or {}).get("messages", [])[:-1] if m.get("role") == "user"]
                earlier = [strip_media(" ".join(str(t).split())) for t in earlier]
                earlier = [t for t in earlier if t and not is_photo_followup(t)]
                if earlier:
                    media = ("search", earlier[-1][:200])
            if media is not None:
                self._start_media_job(chat_id, media[0], media[1])
                return
            note = NOTE_RE.match(command_text)
            if note and len(command_text) < 4000:
                body = note.group(2).strip()
                if body:
                    self.library_add("text", body)
                    self.deliver_answer(chat_id, self.t("note_saved"))
                else:
                    self._lib_filter = "text"
                    Clock.schedule_once(lambda dt: self.show_library(), 0.1)
                    self.deliver_answer(chat_id, self.t("note_open"))
                return
            if MSG_READ_RE.search(command_text) and MSG_ASK_RE.search(command_text) and len(command_text) < 120 \
                    and not re.search(r"(фирист|навис|send|write|отправ|напиши)", command_text, re.I):
                self.deliver_answer(chat_id, self.msg_answer())
                return
            if not self.server_token.strip() and looks_like_device_command(command_text):
                local = self._local_device_actions(command_text)
                if local:
                    self.deliver_answer(chat_id, self._device_execute_many(local))
                    return
            awaiting = time.monotonic() < getattr(self, "_intent_ask_until", 0)       # the assistant has just asked a question about a plan
            if self.server_token.strip() and (awaiting or looks_like_device_command(command_text) or looks_like_plan(command_text)):
                self._start_device_intent(chat_id, command_text, history)
                return
            self._continue_send(chat_id, command_text, history)

        self._send_begin(route)
        route()

    def _continue_send(self, chat_id, command_text, history):
        info_fn = find_info_command(command_text)
        if info_fn is not None:
            self.set_orb_state("thinking")
            self.busy_start("think")
            threading.Thread(target=self._run_info, args=(chat_id, info_fn), daemon=True).start()
            return
        answer = run_command(self, command_text)
        if answer == self.t("unknown"):
            if not self.server_token.strip():
                answer = self.t("server_missing")
                self.deliver_answer(chat_id, answer)
                return
            self.set_orb_state("thinking")
            self.busy_start("think")
            threading.Thread(target=self._ask_server,
                             args=(chat_id, command_text, history), daemon=True).start()
            return
        self.deliver_answer(chat_id, answer)
        self.set_orb_state("speaking", min(4.0, 0.8 + len(answer) * 0.03))

    def _with_memory(self, chat_id, history, query=""):
        """Everything the assistant should know before answering, as two leading messages: who the user is,
        all older commands of this chat, the topics of other chats and the earlier messages that fit the question.
        (The server accepts 12 messages; older turns are squeezed into this note instead of being dropped.)"""
        try:
            def one_line(text, n):
                return " ".join(strip_media(text).split())[:n]

            recent = history[-10:]
            cut = max(0, len(history) - 10)
            chat = self.chats.get(chat_id)
            parts = ["Background about this user and this app (use it when relevant, never mention this note). "
                     "assistant name: " + str(self.assistant_name) + "; app language: " + str(self.language) +
                     "."]
            person = self.person_name()
            if person:
                parts[0] += (" The user's name (from his own profile): " + person + ". Always address and recognise him by this name; "
                             "his account login is only a technical id, never use it as his name.")
            else:
                parts[0] += " The user's name is not known yet; do not call him by his account login."
            facts = [f["text"] for f in self.profile.facts][-40:]
            if facts:
                block, size = [], 0
                for fact in reversed(facts):
                    if size + len(fact) > 1300:
                        break
                    block.append("- " + fact)
                    size += len(fact) + 3
                parts.append("What the user told about himself:\n" + "\n".join(reversed(block)))
            messages = chat.get("messages", []) if chat else []
            older = [one_line(m.get("text", ""), 110) for m in messages[:-10] if m.get("role") == "user"]
            older = [o for o in older if o][-30:]
            if older:
                parts.append("Earlier user messages in this chat (oldest first):\n" + "\n".join("- " + o for o in older))
            titles = [c.get("title") for c in self.chats.sorted_chats() if c is not chat and c.get("title")][:14]
            if titles:
                parts.append("Topics of the user's other chats: " + "; ".join(titles) + ".")
            tokens = {w[:5] for w in re.findall(r"\w{4,}", str(query).lower())}
            if tokens:
                scored = []
                for c in self.chats.chats:
                    msgs = c.get("messages", [])
                    for i, m in enumerate(msgs):
                        if c is chat and i >= len(msgs) - 10:
                            continue
                        low = strip_media(m.get("text", "")).lower()
                        score = sum(1 for t in tokens if t in low)
                        if score:
                            scored.append((score, c.get("updated", ""), c.get("title") or "?", m.get("role"), m.get("text", "")))
                scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
                lines = ["- [" + t + "] " + ("user" if r == "user" else "assistant") + ": " + one_line(txt, 200)
                         for _sc, _up, t, r, txt in scored[:6]]
                if lines:
                    parts.append("Earlier messages that may be related:\n" + "\n".join(lines))
            note = "\n\n".join(parts)[:3800]
            return [{"role": "user", "content": note}, {"role": "assistant", "content": "OK."}] + recent
        except Exception:
            save_crash("Memory block failed:\n" + traceback.format_exc())
            return history[-12:]

    def _title_job(self, chat_id, transcript):
        try:
            name = {"tg": "Tajik (Cyrillic)", "ru": "Russian", "en": "English"}[self._lang_code()]
            ask = ("Name the topic of this conversation with a very short title: 2 to 5 words, in " + name +
                   ", no quotes, no final punctuation. Output only the title.\n\nConversation:\n" + transcript)
            payload = json.dumps({"message": ask[:3900], "history": [], "web_search": False,
                                  "language": self._lang_code(), "assistant_name": self.assistant_name},
                                 ensure_ascii=False).encode("utf-8")
            _headers, data = self._server_call("/chat", payload, "application/json", timeout=60)
            answer = str(json.loads(data.decode("utf-8")).get("answer", "")).strip()
            title = answer.splitlines()[0].strip().strip("\"'«»*#").strip() if answer else ""
            for prefix in ("Title:", "Сарлавҳа:", "Название:", "Тема:"):
                if title.lower().startswith(prefix.lower()):
                    title = title[len(prefix):].strip()
            title = title.rstrip(".!:;,")[:40]
            if len(title) < 3:
                return

            def apply(dt):
                chat = self.chats.get(chat_id)
                if chat is not None:
                    chat["title"] = title
                    self.chats.save()
                    if self.chats.current_id == chat_id and hasattr(self, "response_title"):
                        self.response_title.text = self.chat_title()
            Clock.schedule_once(apply, 0)
        except Exception:
            save_crash("Title job failed:\n" + traceback.format_exc())

    def _status_after_answer(self):
        if self._busy:
            return
        if hasattr(self, "status_label"):
            waiting = self.speak_enabled and self.server_token.strip()
            self.status_label.text = self.t("voice_preparing" if waiting else "ready")
            if waiting:
                Clock.schedule_once(lambda dt: self._voice_ready(), 45)   # safety: never stay in "preparing"

    def _ask_server(self, chat_id, message, history):
        import ssl
        url = SERVER_BASE + "/chat"
        payload = {
            "message": message[:4000],
            "history": history[-12:],
            "web_search": False,
            "language": self.language if self.language in ("tg", "ru", "en") else "tg",
            "assistant_name": self.assistant_name,
            "emotion_tags": bool(self._emotion_active()),
        }
        if self.voice_engine == "fish" and self.speak_enabled and self.fish_voice_name and self.fish_voice != getattr(self, "my_voice_id", "x"):
            payload["voice_title"] = self.fish_voice_name[:60]  # номи овози интихобшуда (масалан Jarvis)
            payload["voice_desc"] = (self.fish_voice_desc or "")[:200]  # тавсифи он аз китобхона
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = None

        def extract(data):
            if isinstance(data, str):
                return data.strip()
            if isinstance(data, dict):
                for key in ("answer", "reply", "response", "message", "text", "content"):
                    value = data.get(key)
                    if isinstance(value, str) and value.strip():
                        return value.strip()
            return ""

        answer, last, net_failed = "", "", False
        for attempt in (1, 2):  # дафъаи дуюм барои Render-и хобида
            try:
                req = urllib.request.Request(
                    url, data=body, method="POST",
                    headers={"Content-Type": "application/json",
                             "Authorization": "Bearer " + self.server_token})
                with urllib.request.urlopen(req, timeout=90, context=ctx) as response:
                    data = json.loads(response.read().decode("utf-8"))
                answer = extract(data)
                if not answer:
                    keys = ",".join(list(data.keys())[:6]) if isinstance(data, dict) else type(data).__name__
                    last = self.t("reply_format").format(keys)
                break
            except urllib.error.HTTPError as exc:
                save_crash("Chat HTTP error: %s" % exc.code)
                if exc.code in (401, 403):
                    answer = self.friendly_error(exc)
                else:
                    last = self.friendly_error(exc)
                break
            except Exception as exc:
                save_crash("Chat request failed:\n" + traceback.format_exc())
                last = self.friendly_error(exc)
                net_failed = True
        if not answer:
            answer = last or self.t("server_error")
            if net_failed:
                def offer(dt):
                    self._retry = lambda: self._resend_text(chat_id, message, history)
                    self._finish_server_answer(chat_id, answer + "\n" + RETRY_MARK)
                self._bg_notify()
                Clock.schedule_once(offer, 0)
                return
        self._bg_notify()
        Clock.schedule_once(lambda dt: self._finish_server_answer(chat_id, answer), 0)

    def _resend_text(self, chat_id, message, history):
        self.set_orb_state("thinking")
        self.busy_start("think")
        threading.Thread(target=self._ask_server, args=(chat_id, message, history), daemon=True).start()

    def _finish_server_answer(self, chat_id, answer):
        # only the app itself puts [[img:..]] / [[file:..]] markers into the chat; one written by the AI is invented
        fake = MEDIA_RE.findall(str(answer))
        if fake:
            answer = strip_media(answer)
            stem = os.path.splitext(os.path.basename(fake[0][1]))[0]
            guess = re.sub(r"[_\-]+", " ", stem).strip()
            if guess and len(answer) < 400:
                self._status_after_answer()
                if answer:
                    self.add_chat_message(chat_id, "jarvis", answer)
                self._start_media_job(chat_id, "image", guess)
                return
        answer = strip_media(answer) if fake else answer
        if PROMISE_RE.search(str(answer)):
            earlier = [strip_media(" ".join(str(m.get("text", "")).split())) for m in (self.chats.get(chat_id) or {}).get("messages", [])
                       if m.get("role") == "user"]
            earlier = [t for t in earlier if t]
            lowq = earlier[-1].lower() if earlier else ""
            if lowq and (any(n in lowq for n in _PIC_WORDS) or any(v in lowq for v in _DRAW_VERBS)):
                self._start_media_job(chat_id, "image", earlier[-1][:300])        # a promise is not an answer: make the picture now
                return
        # the AI pasted a picture as a Base64 blob ("here is your file"): that is never a real picture; make a real one instead
        if BASE64_BLOB_RE.search(str(answer)):
            earlier = [strip_media(" ".join(str(m.get("text", "")).split())) for m in (self.chats.get(chat_id) or {}).get("messages", [])
                       if m.get("role") == "user"]
            earlier = [t for t in earlier if t]
            if earlier:
                self._start_media_job(chat_id, "image", earlier[-1][:300])
                return
            answer = BASE64_BLOB_RE.sub("", str(answer)).strip()
        m = re.search(r"!\[([^\]]*)\]\(([^)\s]+)[^)]*\)", str(answer))
        if m:
            # the AI wrote a picture link that cannot be shown: make the picture itself from its description
            from urllib.parse import urlparse, parse_qs
            try:
                prompt = (parse_qs(urlparse(m.group(2)).query).get("prompt") or [""])[0]
            except Exception:
                prompt = ""
            prompt = (prompt or m.group(1)).replace("+", " ").strip()
            rest = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", str(answer)).strip()
            if prompt and not rest:
                self._start_media_job(chat_id, "image", prompt)
                return
            answer = rest or answer
        self._status_after_answer()
        self.set_orb_state("speaking", min(4.0, 0.8 + len(answer) * 0.02))
        self.deliver_answer(chat_id, answer)

    def read_message(self, text):
        """Read a reply aloud: the text goes to the server again (works even if auto-voice is off)."""
        text = (speech_text(text) if has_rich_blocks(text) else clean_md(str(text))).strip()[:4000]
        if not text:
            return
        player = getattr(self, "_server_speech_player", None)
        try:
            playing = bool(player is not None and player.isPlaying())
        except Exception:
            playing = False
        self.stop_speaking()
        if playing:
            return  # a second tap while it is reading stops it
        if self.server_token.strip():
            self.set_orb_state("speaking", min(4.0, 0.8 + len(text) * 0.02))
            threading.Thread(target=self._request_server_speech, args=(text, True), daemon=True).start()
        else:
            self._speak_local_fallback(text, force=True)

    def process_command(self, command_text):
        return run_command(self, command_text)

    def on_text_change(self, instance, value):
        self._sync_action_mode()

    def _update_suggestions(self, value):
        strip = getattr(self, "sugg_strip", None)
        if strip is None:
            return
        strip.clear_widgets()
        m = re.search(r"([A-Za-zА-Яа-яЁёҒғӢӣҚқӮӯҲҳҶҷ]{2,})$", value or "")
        found = []
        if m:
            prefix = m.group(1).lower()
            ranked = sorted(self._vocab().items(), key=lambda kv: (-kv[1], len(kv[0])))
            for word, _w in ranked:
                if word.lower().startswith(prefix) and word.lower() != prefix and word not in found:
                    found.append(word)
                if len(found) == 3:
                    break
        if not found:
            strip.height = 0
            strip.opacity = 0
            return
        theme = THEMES[self.theme_index]
        tint = hex_color(theme["accent"])[:3]
        strip.height = dp(38)
        strip.opacity = 1
        for word in found:
            b = FrostButton(tint=tint, alpha=0.14, radius=14, text=mk(word), font_size=dp(14), halign="center",
                            color=hex_color(theme["text"]))
            b.bind(on_release=lambda inst, w=word, pre=m.group(1): self._apply_suggestion(w, pre))
            strip.add_widget(b)

    def _apply_suggestion(self, word, prefix):
        text = self.command_input.text
        if text.endswith(prefix):
            if prefix[:1].isupper() and not word[:1].isupper():
                word = word[:1].upper() + word[1:]
            self.command_input.text = text[:len(text) - len(prefix)] + word + " "
            self.command_input.cursor = self.command_input.get_cursor_from_index(len(self.command_input.text))
        self.command_input.focus = True

    def on_action(self, *_):
        if self.command_input.text.strip() or getattr(self, "_pending_attachment", None):
            self.send_command()
        else:
            self.toggle_listening()

    def show_chats(self, *_):
        theme = THEMES[self.theme_index]
        tint = hex_color(theme["accent"])[:3]
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        scroll = ScrollView(do_scroll_x=False)
        grid = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        chats = self.chats.sorted_chats()
        for chat in chats:
            row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(64))
            active = chat["id"] == self.chats.current_id
            text = ("[b]" + mk(self.chat_title(chat)) + "[/b]" if active else mk(self.chat_title(chat))) + \
                   "\n[size=11sp][color=" + muted() + "]" + mk(format_time(chat.get("created", ""))) + "[/color][/size]"
            open_btn = FrostButton(tint=tint, alpha=0.24 if active else 0.10, marker=active, text=text,
                                   font_size=dp(14), color=hex_color(theme["text"]))
            open_btn.bind(on_release=lambda inst, cid=chat["id"]: self.open_chat(cid))
            del_btn = IconButton(kind="trash", tint=(1.0, 0.42, 0.48), alpha=0.12, radius=16, icon_rgba=hex_color(theme["text"]),
                                 size_hint_x=None, width=dp(56))
            del_btn.bind(on_release=lambda inst, cid=chat["id"]: self.confirm_delete(cid))
            row.add_widget(open_btn)
            row.add_widget(del_btn)
            grid.add_widget(row)
        if not chats:
            grid.add_widget(make_label(self.t("chats_empty"), 13, theme["text"], False, size_hint_y=None, height=dp(50)))
        scroll.add_widget(grid)
        body.add_widget(scroll)
        self.chats_popup = GlassSheet(self, self.t("chats_title"), body)
        self.chats_popup.open()
