"""Phone actions: apps, messages reader, alarms, permissions (part of JarvisApp: DeviceMixin).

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
from datetime import datetime
from kivy.clock import Clock
from base import LocalizedError, MSG_APPS, SERVER_BASE, save_crash
from chat import APP_ALIASES, CALL_DIRECT, DEVICE_MSG, SETTINGS_ACTIONS, format_duration, match_installed_app, parse_local_device
from voice import MEDIA_RE, RETRY_MARK





class DeviceMixin(object):
    """Methods of JarvisApp: Phone actions: apps, messages reader, alarms, permissions."""

    def _device_execute_many(self, acts):
        """Several actions from one message. Quiet ones (alarm, timer, torch, volume ...) run first; only ONE action that takes the
        screen (open an app, call, message, camera, settings) runs, last."""
        screen = ("open_app", "open_settings", "take_photo", "call", "send_message")
        quiet = [a for a in acts if str(a.get("action")) not in screen]
        loud = [a for a in acts if str(a.get("action")) in screen]
        results = []
        for a in quiet:
            try:
                results.append(self._device_execute(a))
            except Exception:
                save_crash("Action failed:\n" + traceback.format_exc())
        if loud:
            results.append(self._device_execute(loud[0]))
            if len(loud) > 1:
                results.append(self.t("multi_skip"))
        return "\n".join(r for r in results if r)

    def _local_device_actions(self, text):
        try:
            return parse_local_device(text)
        except Exception:
            save_crash("Local parse failed:\n" + traceback.format_exc())
            return []

    def _device_execute(self, act):
        """Runs ONE phone action from the server and returns the text to tell the user."""
        lang = self._lang_code()
        M = DEVICE_MSG.get(lang, DEVICE_MSG["tg"])
        kind = str(act.get("action", ""))
        try:
            from jnius import autoclass, cast
        except Exception:
            return M["no_phone"]
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity = PythonActivity.mActivity
            Intent = autoclass("android.content.Intent")
            Context = autoclass("android.content.Context")
            if kind == "alarm":
                AlarmClock = autoclass("android.provider.AlarmClock")
                hour, minute = int(act.get("hour", 0)), int(act.get("minute", 0))
                label = str(act.get("label", "") or "")
                shown = "%02d:%02d" % (hour, minute)

                def fire(skip):
                    Bundle = autoclass("android.os.Bundle")
                    extras = Bundle()                                  # typed values: an int must arrive as an int
                    extras.putInt(AlarmClock.EXTRA_HOUR, hour)
                    extras.putInt(AlarmClock.EXTRA_MINUTES, minute)
                    if label:
                        extras.putString(AlarmClock.EXTRA_MESSAGE, label)
                    if skip:
                        extras.putBoolean(AlarmClock.EXTRA_SKIP_UI, True)
                    intent = Intent(AlarmClock.ACTION_SET_ALARM)
                    intent.putExtras(extras)
                    activity.startActivity(intent)
                try:
                    fire(True)
                    self._made_add({"k": "alarm", "h": hour, "m": minute, "t": time.time()})
                    return M["alarm"].format(t=shown)
                except Exception:
                    save_crash("Alarm (silent) failed, asking the Clock app:\n" + traceback.format_exc())
                    fire(False)
                    return M["alarm_ui"].format(t=shown)
            if kind == "timer":
                AlarmClock = autoclass("android.provider.AlarmClock")
                seconds = int(act.get("seconds", 0))

                def fire_timer(skip):
                    Bundle = autoclass("android.os.Bundle")
                    extras = Bundle()
                    extras.putInt(AlarmClock.EXTRA_LENGTH, seconds)
                    if act.get("label"):
                        extras.putString(AlarmClock.EXTRA_MESSAGE, str(act.get("label")))
                    if skip:
                        extras.putBoolean(AlarmClock.EXTRA_SKIP_UI, True)
                    intent = Intent(AlarmClock.ACTION_SET_TIMER)
                    intent.putExtras(extras)
                    activity.startActivity(intent)
                try:
                    fire_timer(True)
                except Exception:
                    fire_timer(False)
                self._made_add({"k": "timer", "sec": seconds, "end": time.time() + seconds, "t": time.time()})
                return M["timer"].format(d=format_duration(seconds, lang))
            if kind == "flashlight":
                state = str(act.get("state", "toggle"))
                target = (state == "on") or (state == "toggle" and not getattr(self, "_torch_on", False))
                after, hold = int(act.get("after", 0) or 0), int(act.get("hold", 0) or 0)
                if after > 0:
                    threading.Timer(after, lambda: self._torch_set(bool(target))).start()
                    if hold > 0:
                        threading.Timer(after + hold, lambda: self._torch_set(False)).start()
                    return self.t("torch_after_on" if target else "torch_after_off").format(n=format_duration(after, lang))
                self._torch_set(bool(target))
                if target and hold > 0:
                    threading.Timer(hold, lambda: self._torch_set(False)).start()
                    return self.t("torch_hold").format(n=format_duration(hold, lang))
                return M["flash_on" if target else "flash_off"]
            if kind == "cancel":
                return self._cancel_things(act, activity, Intent)
            if kind == "open_settings":
                page = str(act.get("page", "main"))
                action = SETTINGS_ACTIONS.get(page, SETTINGS_ACTIONS["main"])
                if page == "wifi":
                    try:                                  # Android 10+: a small panel with the switch, no silent switching allowed
                        activity.startActivity(Intent("android.settings.panel.action.INTERNET_CONNECTIVITY"))
                        return M["panel"]
                    except Exception:
                        pass
                activity.startActivity(Intent(action))
                return M["settings"].format(p=page)
            if kind == "volume":
                audio = cast("android.media.AudioManager", activity.getSystemService(Context.AUDIO_SERVICE))
                mode = str(act.get("mode", ""))
                stream = 3                                  # music / assistant voice
                if mode == "up":
                    audio.adjustStreamVolume(stream, 1, 1)
                    return M["vol_up"]
                if mode == "down":
                    audio.adjustStreamVolume(stream, -1, 1)
                    return M["vol_down"]
                if mode == "mute":
                    audio.setStreamVolume(stream, 0, 1)
                    return M["vol_mute"]
                level = max(0, min(100, int(act.get("level", 50))))
                audio.setStreamVolume(stream, int(round(audio.getStreamMaxVolume(stream) * level / 100.0)), 1)
                return M["vol_set"].format(n=level)
            if kind == "brightness":
                SettingsSystem = autoclass("android.provider.Settings$System")
                if not SettingsSystem.canWrite(activity):
                    Settings = autoclass("android.provider.Settings")
                    Uri = autoclass("android.net.Uri")
                    perm_intent = Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS, Uri.parse("package:" + str(activity.getPackageName())))
                    activity.startActivity(perm_intent)
                    return M["perm_write"]
                level = max(1, min(100, int(act.get("level", 50))))
                resolver = activity.getContentResolver()
                SettingsSystem.putInt(resolver, "screen_brightness_mode", 0)
                SettingsSystem.putInt(resolver, "screen_brightness", int(round(level * 255 / 100.0)))
                return M["bright"].format(n=level)
            if kind == "device_info":
                return self._device_report(M, activity)
            if kind == "take_photo":
                MediaStore = autoclass("android.provider.MediaStore")
                activity.startActivity(Intent(MediaStore.ACTION_IMAGE_CAPTURE))
                return M["photo"]
            if kind == "read_sms":
                if not self._perm_ok("android.permission.READ_SMS"):
                    return M["perm"]
                Uri = autoclass("android.net.Uri")
                cursor = activity.getContentResolver().query(Uri.parse("content://sms/inbox"), None, None, None, "date DESC")
                items = []
                if cursor is not None:
                    ia, ib = cursor.getColumnIndex("address"), cursor.getColumnIndex("body")
                    while cursor.moveToNext() and len(items) < 4:
                        items.append((str(cursor.getString(ia) or "?"), " ".join(str(cursor.getString(ib) or "").split())[:300]))
                    cursor.close()
                if not items:
                    return M["no_sms"]
                return M["sms_head"] + "\n" + "\n".join(M["sms_item"].format(f=self._contact_name(a), b=b) for a, b in items)
            if kind == "send_message":
                return self._send_message_action(act, M, activity, Intent)
            if kind == "call":
                Uri = autoclass("android.net.Uri")
                to = str(act.get("to", "")).strip()
                number = re.sub(r"[^0-9+]", "", to)
                if len(re.sub(r"\D", "", number)) < 5:
                    from android.permissions import check_permission
                    if not check_permission("android.permission.READ_CONTACTS"):
                        self._perm_ok("android.permission.READ_CONTACTS")
                        return M["perm"]
                    number = self._contact_number(to)
                    if not number:
                        return M["no_number"].format(a=to)
                uri = Uri.parse("tel:" + Uri.encode(number))
                if CALL_DIRECT and self._perm_ok("android.permission.CALL_PHONE"):
                    activity.startActivity(Intent(Intent.ACTION_CALL, uri))
                    return M["calling"].format(a=to)
                activity.startActivity(Intent(Intent.ACTION_DIAL, uri))
                return M["dial"].format(a=to)
            if kind == "open_app":
                name = str(act.get("name", "")).strip()
                pm = activity.getPackageManager()
                if not self.apps_master():
                    return M["apps_off"] if "apps_off" in M else self.t("apps_off")
                all_apps = self.installed_apps()
                pkg = match_installed_app(name, all_apps)
                if not pkg:
                    low = name.lower()
                    for key, pkgs in APP_ALIASES.items():
                        if key in low:
                            for cand in pkgs:
                                if pm.getLaunchIntentForPackage(cand) is not None:
                                    pkg = cand
                                    break
                        if pkg:
                            break
                launch = pm.getLaunchIntentForPackage(pkg) if pkg else None
                if launch is None:
                    return M["app_missing"].format(a=name)
                label = next((a[0] for a in all_apps if a[1] == pkg), name)
                if not self.app_allowed(label, pkg):
                    Clock.schedule_once(lambda dt: self._offer_enable_app(label, pkg), 0.3)
                    return self.t("app_blocked").format(a=label)
                self._opening_say = True
                self._say_then(self.t("app_opened_say").format(a=label), lambda: activity.startActivity(launch))
                return self.t("app_opened_say").format(a=label)
        except Exception as exc:
            save_crash("Device action failed (" + kind + "):\n" + traceback.format_exc())
            return M["fail"].format(e=str(exc)[:120])
        return M["fail"].format(e=kind)

    def _torch_set(self, target):
        from jnius import autoclass, cast
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        Context = autoclass("android.content.Context")
        manager = cast("android.hardware.camera2.CameraManager", activity.getSystemService(Context.CAMERA_SERVICE))
        done, last = False, None
        for cid in list(manager.getCameraIdList()):
            try:
                manager.setTorchMode(str(cid), bool(target))
                done = True
                break
            except Exception as exc:
                last = exc
        if not done:
            raise RuntimeError(str(last) if last else "no flash")
        self._torch_on = bool(target)

    def _alarms_list_text(self):
        """What the assistant has set and what it has not, plus the system's next alarm (Android gives no full list of alarms)."""
        lang = self._lang_code()
        made = self._made_load()
        now = time.time()
        lines = []
        mine = [d for d in made if d.get("k") in ("alarm", "timer")]
        if mine:
            lines.append(self.t("al_set"))
            for d in mine:
                if d.get("k") == "alarm":
                    lines.append("\u2022 %02d:%02d" % (int(d.get("h", 0)), int(d.get("m", 0))))
                else:
                    lines.append("\u2022 " + self.t("al_timer").format(d=format_duration(int(d.get("sec", 0)), lang),
                                                                  r=format_duration(max(1, int(float(d.get("end", now)) - now)), lang)))
        else:
            lines.append(self.t("al_none_set"))
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            info = activity.getSystemService("alarm").getNextAlarmClock()
            if info is not None:
                lines.append(self.t("al_sys").format(t=time.strftime("%d.%m %H:%M", time.localtime(info.getTriggerTime() / 1000.0))))
            else:
                lines.append(self.t("al_sys_none"))
        except Exception:
            pass
        lines.append(self.t("al_note"))
        return "\n".join(lines)

    def _contact_name(self, address):
        """The contact's name for a phone number (or the number itself when there is no such contact / no permission)."""
        try:
            from android.permissions import check_permission
            if not check_permission("android.permission.READ_CONTACTS"):
                return address
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            PhoneLookup = autoclass("android.provider.ContactsContract$PhoneLookup")
            Uri = autoclass("android.net.Uri")
            uri = Uri.withAppendedPath(PhoneLookup.CONTENT_FILTER_URI, Uri.encode(address))
            cursor = activity.getContentResolver().query(uri, ["display_name"], None, None, None)
            name = address
            if cursor is not None:
                if cursor.moveToFirst():
                    name = str(cursor.getString(0) or address)
                cursor.close()
            return name
        except Exception:
            return address

    def _contact_number(self, name):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Phone = autoclass("android.provider.ContactsContract$CommonDataKinds$Phone")
            cursor = activity.getContentResolver().query(Phone.CONTENT_URI, ["display_name", "data1"],
                                                         "display_name LIKE ?", ["%" + name + "%"], None)
            number = ""
            if cursor is not None:
                if cursor.moveToFirst():
                    number = str(cursor.getString(1) or "")
                cursor.close()
            return number
        except Exception:
            save_crash("Contact lookup failed:\n" + traceback.format_exc())
            return ""

    # ---- which apps the assistant may open (the user decides; stored only on this phone) ----
    def _apps_cfg(self):
        cfg = getattr(self, "_apps_cfg_cache", None)
        if cfg is None:
            cfg = {"master": True, "asked": False, "allow": {}}
            try:
                path = os.path.join(self.user_data_dir, "apps_allow.json")
                if os.path.exists(path):
                    with open(path, "r", encoding="utf-8") as handle:
                        data = json.load(handle)
                    cfg["master"] = bool(data.get("master", True))
                    cfg["asked"] = bool(data.get("asked", False))
                    cfg["allow"] = {str(k): bool(v) for k, v in dict(data.get("allow", {})).items()}
            except Exception:
                pass
            self._apps_cfg_cache = cfg
        return cfg

    def _apps_cfg_save(self):
        try:
            path = os.path.join(self.user_data_dir, "apps_allow.json")
            with open(path + ".tmp", "w", encoding="utf-8") as handle:
                json.dump(self._apps_cfg(), handle, ensure_ascii=False)
            os.replace(path + ".tmp", path)
        except Exception:
            save_crash("Apps settings not saved:\n" + traceback.format_exc())

    def set_apps_master(self, value):
        self._apps_cfg()["master"] = bool(value)
        self._apps_cfg()["asked"] = True
        self._apps_cfg_save()

    def installed_apps(self, refresh=False):
        """[(label, package)] of every app that has a launcher icon; cached after the first call."""
        cache = getattr(self, "_apps_cache", None)
        if cache and not refresh:
            return cache
        apps = []
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Intent = autoclass("android.content.Intent")
            pm = activity.getPackageManager()
            main = Intent(Intent.ACTION_MAIN)
            main.addCategory(Intent.CATEGORY_LAUNCHER)
            infos = pm.queryIntentActivities(main, 0)
            seen = set()
            for i in range(infos.size()):
                info = infos.get(i)
                pkg = str(info.activityInfo.packageName)
                if pkg in seen or pkg == str(activity.getPackageName()):
                    continue
                seen.add(pkg)
                apps.append((str(info.loadLabel(pm).toString()), pkg))
        except Exception:
            save_crash("App list failed:\n" + traceback.format_exc())
        if apps:
            self._apps_cache = apps
        return apps

    def _device_report(self, M, activity):
        from jnius import autoclass
        Build = autoclass("android.os.Build")
        Version = autoclass("android.os.Build$VERSION")
        bat = -1
        try:
            IntentFilter = autoclass("android.content.IntentFilter")
            status = activity.registerReceiver(None, IntentFilter("android.intent.action.BATTERY_CHANGED"))
            level, scale = status.getIntExtra("level", -1), status.getIntExtra("scale", 100)
            bat = int(level * 100 / max(1, scale))
        except Exception:
            pass
        free = 0.0
        try:
            StatFs = autoclass("android.os.StatFs")
            st = StatFs(str(self.user_data_dir))
            free = st.getAvailableBytes() / (1024.0 ** 3)
        except Exception:
            pass
        br = -1
        try:
            br = int(round(autoclass("android.provider.Settings$System").getInt(activity.getContentResolver(), "screen_brightness") * 100 / 255.0))
        except Exception:
            pass
        names = ", ".join(a[0] for a in self.installed_apps()[:40])
        text = M["info"].format(model=str(Build.MANUFACTURER) + " " + str(Build.MODEL), ver=str(Version.RELEASE), bat=bat,
                                apps=len(self.installed_apps()), free="%.1f" % free, br=br)
        return text + ("\n" + names if names else "")

    def _intent_context(self, current_text):
        """What the assistant already knows: the 'about me' note, the facts and the user's latest messages from all chats."""
        lines = []
        if self.profile.note:
            lines.append("About the user: " + self.profile.note[:900])
        facts = [f["text"] for f in self.profile.facts][-20:]
        if facts:
            lines.append("Facts: " + "; ".join(facts)[:900])
        recent = []
        for chat in self.chats.sorted_chats()[:15]:
            for m in chat.get("messages", [])[-15:]:
                if m.get("role") == "user":
                    t = " ".join(MEDIA_RE.sub("", str(m.get("text", ""))).replace(RETRY_MARK, "").split())
                    if len(t) >= 6 and t != " ".join(str(current_text).split()):
                        recent.append((str(m.get("time", "")), t[:220]))
        recent.sort(key=lambda x: x[0])
        for when, t in recent[-35:]:
            lines.append("- " + (when[:16] + " " if when else "") + t)
        if time.monotonic() < getattr(self, "_intent_ask_until", 0) and getattr(self, "_last_ask", ""):
            lines.append("The assistant has just asked the user: " + self._last_ask + " (his new message answers this question)")
        return "\n".join(lines)[:6800]

    def _start_device_intent(self, chat_id, text, history):
        """The server works out what the phone should do (alarm, flashlight, app...); anything else goes on as a normal chat."""
        self.set_orb_state("thinking")
        self.busy_start("think")
        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        context = self._intent_context(text)
        self._intent_ask_until = 0
        err = None

        def job():
            nonlocal err
            try:
                pre = self._local_device_actions(text)
                if any(a.get("action") == "cancel" or a.get("after") or a.get("hold") for a in pre):
                    raise RuntimeError("local-first")          # delays and cancelling are done on the phone, not by the AI
                act = self._json_call("POST", "/device/intent", {"text": text[:400], "language": self._lang_code(), "now": now,
                                                                  "apps": self.allowed_app_labels()[:300],
                                                                  "context": context}, timeout=45)
            except Exception as exc:
                act = None
                if str(exc) != "local-first":
                    save_crash("Device intent request failed:\n" + traceback.format_exc())
                err = exc

            if act is None:
                local_acts = self._local_device_actions(text)                       # no server: every simple command
            elif str(act.get("action", "none")) == "none":
                local_acts = self._local_device_actions(text)   # the AI missed a clear simple command (alarm, timer, torch, volume, open app)
            else:
                local_acts = []

            def done(dt):
                if local_acts:
                    # the server was not reached (or missed a clear alarm/timer): simple commands still work on the phone itself
                    self._opening_say = False
                    message = self._device_execute_many(local_acts)
                    self.set_orb_state("speaking", 2.5)
                    if self._opening_say:
                        self._opening_say = False
                        self.busy_stop()
                        self.add_chat_message(chat_id, "jarvis", message)
                    else:
                        self.deliver_answer(chat_id, message)
                    return
                if act is None:
                    self.busy_stop()
                    self.set_orb_state("idle")
                    code = getattr(err, "code", "")
                    self.deliver_answer(chat_id, "\u26a0 " + self.t("device_srv_fail") + " " + str(code or type(err).__name__)
                                        + (" (" + str(getattr(err, "reason", "") or "")[:80] + ")" if getattr(err, "reason", "") else ""))
                    self._send_resend = lambda: self._start_device_intent(chat_id, text, history)
                    self._send_fail()
                    return
                if act and str(act.get("action", "")) == "ask" and act.get("question"):
                    self.busy_stop()
                    self.set_orb_state("speaking", 2.5)
                    self._intent_ask_until = time.monotonic() + 300
                    self._last_ask = str(act["question"])[:300]
                    self.deliver_answer(chat_id, str(act["question"]))           # one missing fact is asked; the answer continues the talk
                    return
                if act and str(act.get("action", "none")) != "none":
                    self._opening_say = False
                    message = self._device_execute_many(act.get("actions") or [act])
                    if act.get("say") and not self._opening_say:
                        message = str(act["say"]) + "\n" + message
                    self.set_orb_state("speaking", 2.5)
                    if self._opening_say:                     # the sentence is already being spoken before the other app opens
                        self._opening_say = False
                        self.busy_stop()
                        self.add_chat_message(chat_id, "jarvis", message)
                    else:
                        self.deliver_answer(chat_id, message)
                else:
                    self.busy_stop()
                    self.set_orb_state("idle")
                    self._continue_send(chat_id, text, history)
            if act is None or str((act or {}).get("action", "none")) != "none":
                self._bg_notify()
            Clock.schedule_once(done, 0)

        threading.Thread(target=job, daemon=True).start()

    def ensure_notification_permission(self):
        """Android 13+: the user is asked once (at the first question) whether the app may show notifications."""
        if getattr(self, "_notify_asked", False):
            return
        self._notify_asked = True
        try:
            from android.permissions import request_permissions
            request_permissions(["android.permission.POST_NOTIFICATIONS"])
        except Exception:
            pass

    def notify_answer(self):
        """The app is not on screen: a notification says that the answer is ready (in the chosen language only)."""
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity = PythonActivity.mActivity
            Context = autoclass("android.content.Context")
            Build = autoclass("android.os.Build$VERSION")
            Notification = autoclass("android.app.Notification")
            PendingIntent = autoclass("android.app.PendingIntent")
            manager = activity.getSystemService(Context.NOTIFICATION_SERVICE)
            channel_id = "sai_answers"
            if Build.SDK_INT >= 26:
                NotificationChannel = autoclass("android.app.NotificationChannel")
                channel = NotificationChannel(channel_id, "S.A.I", 3)           # IMPORTANCE_DEFAULT
                manager.createNotificationChannel(channel)
                builder = autoclass("android.app.Notification$Builder")(activity, channel_id)
            else:
                builder = autoclass("android.app.Notification$Builder")(activity)
            launch = activity.getPackageManager().getLaunchIntentForPackage(activity.getPackageName())
            flags = PendingIntent.FLAG_UPDATE_CURRENT | (PendingIntent.FLAG_IMMUTABLE if Build.SDK_INT >= 23 else 0)
            pending = PendingIntent.getActivity(activity, 0, launch, flags)
            builder.setSmallIcon(activity.getApplicationInfo().icon)
            builder.setContentTitle(self.assistant_name or "S.A.I")
            builder.setContentText(self.t("notify_title") + ". " + self.t("notify_text"))
            builder.setContentIntent(pending)
            builder.setAutoCancel(True)
            manager.notify(self.NOTIFY_ID, builder.build())
        except Exception:
            save_crash("Notification failed:\n" + traceback.format_exc())

    def _bg_notify(self):
        """Called from a worker thread when a result is ready: while the app is paused the Kivy clock does not run,
        so the notification is posted right here instead of through Clock."""
        try:
            if not getattr(self, "app_paused", False):
                return
            now = time.time()
            if now - getattr(self, "_last_bg_notify", 0) < 3:
                return
            self._last_bg_notify = now
            self.notify_answer()
        except Exception:
            pass

    def clear_notification(self):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            activity.getSystemService(autoclass("android.content.Context").NOTIFICATION_SERVICE).cancel(self.NOTIFY_ID)
        except Exception:
            pass

    def _server_call(self, path, body, content_type, timeout=120):
        """POST to the JARVIS server. Returns (lower-case headers, bytes). Raises LocalizedError (text in the app language)."""
        import ssl
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = None
        failure = None
        for attempt in (1, 2):   # the second try covers a sleeping Render server
            try:
                req = urllib.request.Request(SERVER_BASE + path, data=body, method="POST",
                                             headers={"Content-Type": content_type, "Authorization": "Bearer " + self.server_token})
                with urllib.request.urlopen(req, timeout=timeout, context=ctx) as response:
                    headers = {k.lower(): v for k, v in response.headers.items()}
                    return headers, response.read(30 * 1024 * 1024)
            except urllib.error.HTTPError as exc:
                failure = exc
                save_crash("Server call %s failed with HTTP %s" % (path, exc.code))
                if exc.code == 422:        # the AI explains in the user's language why this edit is impossible
                    try:
                        raise LocalizedError(str(json.loads(exc.read().decode("utf-8")).get("detail", "")) or self.friendly_error(exc))
                    except LocalizedError:
                        raise
                    except Exception:
                        raise LocalizedError(self.friendly_error(exc))
                if exc.code in (502, 503, 504) and attempt == 1:
                    time.sleep(4)
                    continue
                raise LocalizedError(self.friendly_error(exc))
            except Exception as exc:
                failure = exc
                save_crash("Server call %s failed:\n%s" % (path, traceback.format_exc()))
        raise LocalizedError(self.friendly_error(failure))

    def open_app_details(self):
        """The system page of this app (Permissions -> 'Installed apps' / 'App list' can be switched on there)."""
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Intent = autoclass("android.content.Intent")
            Uri = autoclass("android.net.Uri")
            intent = Intent("android.settings.APPLICATION_DETAILS_SETTINGS", Uri.parse("package:" + str(activity.getPackageName())))
            activity.startActivity(intent)
        except Exception:
            save_crash("App details failed:\n" + traceback.format_exc())

    def msg_reader_built(self):
        """True only in the APK that has the Java service inside."""
        try:
            from jnius import autoclass
            autoclass("org.jarvis.jarvis.NotifyListener")
            return True
        except Exception:
            return False

    def msg_access_granted(self):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            value = autoclass("android.provider.Settings$Secure").getString(activity.getContentResolver(), "enabled_notification_listeners")
            return bool(value) and str(activity.getPackageName()) in str(value)
        except Exception:
            return False

    def msg_reader_on(self):
        try:
            return os.path.exists(os.path.join(self._files_dir(), "reader_on"))
        except Exception:
            return False

    def msg_set_on(self, on):
        try:
            flag = os.path.join(self._files_dir(), "reader_on")
            if on:
                open(flag, "w").close()
            elif os.path.exists(flag):
                os.remove(flag)
        except Exception:
            save_crash("Reader switch failed:\n" + traceback.format_exc())

    def msg_clear(self):
        try:
            for name in ("incoming.jsonl",):
                path = os.path.join(self._files_dir(), name)
                if os.path.exists(path):
                    os.remove(path)
            seen = os.path.join(self.user_data_dir, "msg_seen.txt")
            if os.path.exists(seen):
                os.remove(seen)
        except Exception:
            save_crash("Reader clear failed:\n" + traceback.format_exc())

    def msg_open_access_settings(self):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Intent = autoclass("android.content.Intent")
            self._external()
            activity.startActivity(Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS"))
        except Exception:
            save_crash("Open listener settings failed:\n" + traceback.format_exc())

    def msg_read_new(self, mark=True, skip_spoken=False):
        """New messages since the last reading: a list of dicts (pkg, title, text, ts)."""
        path = os.path.join(self._files_dir(), "incoming.jsonl")
        seen_path = os.path.join(self.user_data_dir, "msg_seen.txt")
        try:
            seen = float(open(seen_path).read().strip() or 0)
        except Exception:
            seen = 0.0
        if skip_spoken:                                  # already read aloud by the background service
            try:
                seen = max(seen, float(open(os.path.join(self._files_dir(), "spoken_ts.txt")).read().strip() or 0))
            except Exception:
                pass
        items = []
        try:
            with open(path, "r", encoding="utf-8") as handle:
                for line in handle:
                    try:
                        d = json.loads(line)
                    except Exception:
                        continue
                    if float(d.get("ts", 0)) > seen:
                        items.append(d)
        except Exception:
            return []
        if items and mark:
            try:
                with open(seen_path, "w") as handle:
                    handle.write(str(max(float(d.get("ts", 0)) for d in items)))
            except Exception:
                pass
        return items[-40:]

    def msg_mode(self):
        """off / always / headphones: when a new message is read aloud (app open or closed)."""
        try:
            with open(os.path.join(self.user_data_dir, "msg_mode"), "r") as handle:
                value = handle.read().strip()
            if value in ("off", "always", "headphones"):
                return value
        except Exception:
            pass
        return "always" if os.path.exists(os.path.join(self.user_data_dir, "msg_speak")) else "off"

    def msg_set_mode(self, mode):
        try:
            with open(os.path.join(self.user_data_dir, "msg_mode"), "w") as handle:
                handle.write(mode)
        except Exception:
            pass
        self._msg_cfg_write()

    def _msg_cfg_write(self):
        """The settings the Java reader needs while the app is closed (mode, server address, token, language, the spoken intro)."""
        try:
            cfg = {"mode": self.msg_mode(), "token": self.server_token.strip(), "url": SERVER_BASE + "/speak",
                   "lang": self._lang_code(), "intro": self.t("msg_intro")}
            cfg.update(self._tts_extra())  # овози интихобшуда низ барои хонандаи пасзамина
            text = json.dumps(cfg, ensure_ascii=False)
            if text == getattr(self, "_msg_cfg_last", None):
                return
            with open(os.path.join(self._files_dir(), "reader_cfg.json"), "w", encoding="utf-8") as handle:
                handle.write(text)
            self._msg_cfg_last = text
        except Exception:
            pass

    def msg_open_notif_settings(self):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Intent = autoclass("android.content.Intent")
            self._external()
            try:
                activity.startActivity(Intent("android.settings.ALL_APPS_NOTIFICATION_SETTINGS"))
            except Exception:
                activity.startActivity(Intent("android.settings.APPLICATION_SETTINGS"))
        except Exception:
            save_crash("Open notification settings failed:\n" + traceback.format_exc())

    def _msg_poll(self, dt):
        """While the app is open: a new message is read aloud: 'From WhatsApp, Father, a message came: ...'."""
        try:
            if self.app_paused:
                return
            self._msg_cfg_write()
            try:
                with open(os.path.join(self._files_dir(), "app_fg"), "w") as handle:
                    handle.write("1")                    # tells the background reader the app is open and reads by itself
            except Exception:
                pass
            mode = self.msg_mode()
            if getattr(self, "_locked_pad", None) is not None or mode == "off":
                return
            if mode == "headphones" and not self._headphones_on():
                return
            if not (self.msg_reader_built() and self.msg_reader_on() and self.msg_access_granted()):
                return
            if getattr(self, "_busy", False) or getattr(self, "_stream_active", False):
                return                                  # the assistant is busy: the message waits for the next tick
            items = self.msg_read_new(skip_spoken=True)
            if not items:
                return
            lines = []
            for d in items[:3]:
                app = MSG_APPS.get(d.get("pkg", ""), str(d.get("pkg", "")).split(".")[-1].capitalize())
                who = str(d.get("title", "")).strip()
                body = " ".join(str(d.get("text", "")).split())[:300]
                lines.append(self.t("msg_say").format(app=app, who=(who + ", ") if who else "", text=body))
            if len(items) > 3:
                lines.append(self.t("msg_more").format(n=len(items) - 3))
            self.deliver_answer(self.chats.current_id, "\n".join(lines))
        except Exception:
            save_crash("Message poll failed:\n" + traceback.format_exc())

    def msg_answer(self):
        """The text for 'what are my new messages': grouped by app and sender, newest last."""
        if not self.msg_reader_built():
            return self.t("msg_not_built")
        if not self.msg_access_granted():
            return self.t("msg_no_access")
        if not self.msg_reader_on():
            return self.t("msg_off")
        items = self.msg_read_new()
        if not items:
            return self.t("msg_none")
        groups = {}
        for d in items:
            app = MSG_APPS.get(d.get("pkg", ""), str(d.get("pkg", "")).split(".")[-1].capitalize())
            groups.setdefault((app, d.get("title", "")), []).append(str(d.get("text", "")).strip())
        lines = [self.t("msg_head").format(len(items))]
        for (app, who), texts in groups.items():
            lines.append("**" + app + " \u00b7 " + (who or "?") + "**")
            for t in texts[-4:]:
                lines.append("\u2022 " + t[:300])
        return "\n".join(lines)
