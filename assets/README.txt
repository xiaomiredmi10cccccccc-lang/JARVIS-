# S.A.I (JARVIS) — ёвари зеҳнии шахсӣ дар телефон

**Забонҳо:** Тоҷикӣ | Русский | English • **Платформа:** Android (Kivy + Buildozer) • **Сервер:** FastAPI + PostgreSQL

S.A.I — ёвари гӯшоҳ (voice-first) барои Android: гап занед ё нависед, файлу акс фиристед,
будилнику чароғак танзим кунед — ҳамааш бо тоҷикии равон.

---

## ✨ Имкониятҳо

- 🎙️ **Сухан дар амал** — сабти овоз (MediaRecorder) → матн (Groq Whisper), хондан бо овоз (Edge TTS / Fish Audio / тоҷикии локалӣ)
- 🗣️ **Тоҷикии аслии овозӣ** — модели MMS-TTS дар сервер бо ONNX, бе хизмати пулакӣ
- 🌐 **3 забон** — тоҷикӣ, русӣ, англисӣ (интерфейс ва сӯҳбат)
- 🔐 **Аккаунтҳо** — email ё username, JWT (90 рӯз), argon2, quota-и рӯзона
- 📎 **Файлҳо** — акс, PDF, Word, матн: таҳлил, таҳрир, тарҷума; сохтани акси нав аз матн
- 🔔 **Хондани паёмҳо** — матни огоҳиҳо (WhatsApp, Telegram, SMS) дар телефон нигоҳ дошта мешавад; барои овози сервер матн ба сервер фиристода мешавад (ниг. «Амният»)
- ⏰ **Амалҳо** — будилник, таймер, чароғак, якчанд амал дар як фармон, бекоркунӣ
- 📚 **Китобхона** — код, ҷадвал, аксҳо худ дар як ҷо нигоҳ дошта мешаванд
- 🎭 **Овозҳо** — интихоби овоз аз китобхонаи Fish Audio, клон кардани овози худ
- 🗝️ **Wake word (дар сохт)** — WakeCore.java: номи шахсии шумо, бе интернет
- 🛡️ **PIN-қулф**, торик/равшон, 3 мавзӯи ранг, ёддошти шахсии AI

## 🏗️ Дархили лоиҳа

```
┌────────────────────┐        ┌─────────────────────────┐
│  Android app (Kivy)│  HTTPS │  Server: FastAPI         │
│  main.py (Kivy UI) │───────▶│  • auth (JWT, argon2)    │
│  wake_audio.py     │        │  • chat (provider chain) │
│  java/ (Notify,    │        │  • /transcribe (Groq ST) │
│   WakeCore)        │        │  • /speak (Edge/Fish/    │
└────────────────────┘        │    Tajik-ONNX)           │
                              │  • /analyze, /image/*    │
                              │  • Tavily веб-ҷустуҷӯ    │
                              └────────────┬─────────────┘
                                           ▼
                    Groq • OpenAI-compatible • Fish Audio •
                    Edge TTS • Wikimedia • Tavily
```

## 🚀 Оғози кор

### 1) Сервер (Render + PostgreSQL)

```bash
cd server
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

**Тағйирёбандаҳои муҳит (env):**

| Калид | Лозим? | Тавсиф |
|---|---|---|
| `DATABASE_URL` | ҳатмӣ | PostgreSQL (Render даромад мекунад) |
| `JWT_SECRET` | ҳатмӣ | ≥ 32 аломат |
| `GROQ_API_KEY` | ҳатмӣ | шиносоии овоз (STT) |
| `OPENAI_API_KEY` / дигар | тавсия | сӯҳбат (ниг. `ai_tools.py`) |
| `FISH_API_KEY` | ихтиёрӣ | овозҳои Fish Audio ва клон |
| `TAVILY_API_KEY` | ихтиёрӣ | ҷустуҷӯи веб |
| `TAJIK_TTS_REPO` | ихтиёрӣ | репои Hugging Face бо model.onnx тоҷикӣ |
| `BACKUP_TOKEN` | ихтиёрӣ | ≥ 32 аломат, барои backup |
| `JARVIS_SERVER_TOKEN` | кӯҳна | танҳо барои версияҳои кӯҳнаи app; нест кунед |
| `QUOTA_CHAT` ва ғ. | ихтиёрӣ | маҳдудияти рӯзона (пешфарз: 150 чат) |

### 2) Android app

**Бо GitHub Actions:** push кунед — workflow `build.yml` APK-ро месозад.

**Маҳалӣ (Linux):**

```bash
pip install buildozer
buildozer android debug      # ё release
```

Далелҳо: Python 3.11.5, Kivy 2.3.0, API 33, min API 24, NDK 25b.

> ⚠️ `android.add_src = java` дар buildozer.spec **ҳатмӣ** аст — бе он
> `NotifyListener.java` ва `WakeCore.java` таркиб намешаванд.

## 🔒 Амният

- Паролҳо: argon2 • Токенҳо: JWT (90 рӯз), refresh дар ҳар оғоз
- Rate-limit (30/дақ) + quota-и рӯзона барои ҳар корбар
- Калидҳои API танҳо дар сервер; дар ҷавобҳо маълумоти шахсӣ нест
- Backup-и ҳафтаина бо AES-256 (openssl), танҳо дар GitHub artifact 90 рӯз
- Матни паёмҳо аз огоҳиҳо дар телефон нигоҳ дошта мешавад. Танҳо вақте хондани паёмҳо фаъол аст ва интернет ҳаст, 320 ҳарфи аввали паём ва номи фиристанда барои овоз ба сервер (`/speak`) фиристода мешавад. Бе интернет бо овози телефон хонда мешавад. Хондани паёмҳо хомӯш бошад, ҳеҷ чиз ҷамъ намешавад
- PIN маҳаллист; модели тоҷикии TTS CC-BY-NC (натиҷаи тиҷоратӣ манъ)

## 🗺️ Роҳнамо (кӯтоҳ)

- [ ] Санҷиши `wake_audio.py` дар телефони воқеӣ + хидмати доимӣ (foreground service)
- [ ] Тақсими `main.py` (15k сатр) ба модулҳо
- [ ] Streaming-и ҷавоби чат (навиштани зинда)
- [ ] armeabi-v7a барои телефонҳои 32-бит
- [ ] Пуш (FCM) барои ёддоштҳо
- [ ] Тестҳо (pytest) + CI барои сервер
- [ ] i18n: ӯзбекӣ, қирғизӣ

---

## English (short)

S.A.I is a voice-first AI assistant for Android (Kivy) with a FastAPI backend.
It speaks **Tajik** natively (local ONNX MMS-TTS on the server), plus Russian and English.
Features: voice in/out, file & image analysis, alarms/timer/torch, notification-text reading
(stored on the phone; the text is sent to the server only to synthesize the voice), chat with web search, voice library & cloning, PIN lock, weekly encrypted backups.

- App: `main.py` (Kivy) + `wake_audio.py` + `java/` (notification listener, wake-word core)
- Server: `server/` (FastAPI, PostgreSQL, JWT, quotas)
- Build: GitHub Actions (`build.yml`) or `buildozer android debug`
- Env vars: see the table above (Далелҳо)

> ⚠️ License: the Tajik TTS model used by the server (downloaded from Hugging Face) is CC-BY-NC (non-commercial).
> Pick a `LICENSE` for the code (MIT is suggested in this repo draft).

---

Лоиҳаи кушодааст — хуш омадед! 🎉

