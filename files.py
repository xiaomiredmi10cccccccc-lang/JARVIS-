"""Library, attachments, photos, video and camera (part of JarvisApp: FilesMixin).

Part of S.A.I (main.py was split into 10 files; see README).
"""

import json
import os
import random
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
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from base import LocalizedError, SERVER_BASE, TEXT_FILE_EXTS, THEMES, _ACTIVE_THEME, _AVATAR, format_time, hex_color, is_text_file, muted, request_microphone, save_crash
from chat import PROMISE_RE, copy_java_stream, java_bytes, looks_like_edit, looks_like_remix
from ui import BlockViewer, EMOJI_GROUPS, FrostButton, GlassButton, GlassSheet, IconButton, IconRow, MediaTile, MediaViewer, emoji_cell, make_label, mk
from voice import MY_VOICE_SCRIPTS, RETRY_MARK, parse_blocks





class FilesMixin(object):
    """Methods of JarvisApp: Library, attachments, photos, video and camera."""

    def save_settings(self):
        self.store.put("settings", language=self.language,
                       theme_v2=self.theme_index,
                       voice_profile=self.voice_profile,
                       voice_engine=getattr(self, "voice_engine", "fish"),
                       fish_voice=getattr(self, "fish_voice", ""),
                       fish_voice_name=getattr(self, "fish_voice_name", ""),
                       fish_voice_desc=getattr(self, "fish_voice_desc", ""),
                       my_voice_id=getattr(self, "my_voice_id", ""),
                       voice_emotion=getattr(self, "voice_emotion", True),
                       speak=self.speak_enabled,
                       speak_v2=self.speak_enabled,
                       server_token=getattr(self, "server_token", ""),
                       tajik_tts_url=getattr(self, "tajik_tts_url", ""),
                       assistant_name=getattr(self, "assistant_name", "S.A.I"),
                       username=getattr(self, "username", ""),
                       ui_mode=getattr(self, "ui_mode", "auto"),
                       onboarded=getattr(self, "onboarded", False),
                       profile_done=getattr(self, "profile_done", False))

    def share_text(self, text):
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Intent = autoclass("android.content.Intent")
            intent = Intent(Intent.ACTION_SEND)
            intent.setType("text/plain")
            intent.putExtra(Intent.EXTRA_TEXT, text)
            self._external()
            activity.startActivity(Intent.createChooser(intent, "S.A.I"))
        except Exception:
            save_crash("Share text failed:\n" + traceback.format_exc())

    def _library_auto(self, text):
        """Everything the assistant makes (code, tables, pictures, files) is also kept in the Library, without a tap."""
        import hashlib
        try:
            added = False
            for b in parse_blocks(text):
                kind = b[0]
                if kind == "code":
                    lang, payload = b[1], b[2]
                    if len(str(payload).strip()) < 30:
                        continue
                    lib_kind, extra = "code", lang or ""
                elif kind == "table":
                    payload, lib_kind, extra = b[1], "table", ""
                elif kind in ("img", "file"):
                    payload, lib_kind, extra = b[1], ("image" if kind == "img" else "file"), ""
                else:
                    continue
                sig = hashlib.md5((lib_kind + json.dumps(payload, ensure_ascii=False, default=str)).encode("utf-8")).hexdigest()
                if self.library.has_sig(sig):
                    continue
                self.library.add(lib_kind, payload, "", extra, sig)
                added = True
            if added:
                self._library_push()
        except Exception:
            save_crash("Library auto-save failed:\n" + traceback.format_exc())

    def avatar_path(self):
        return os.path.join(self.user_data_dir, "avatar.img")

    def pick_avatar(self, after=None):
        self._external()
        """Android picker for a profile photo (own request code, the result is stored as the avatar)."""
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("image/*")
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            self._avatar_after = after
            self._avatar_pending = True
            PythonActivity.mActivity.startActivityForResult(intent, 7413)
        except Exception as exc:
            save_crash("Avatar picker failed: " + str(exc))
            self.show_response(self.t("file_picker_failed"))

    def remove_avatar(self):
        try:
            if os.path.exists(self.avatar_path()):
                os.remove(self.avatar_path())
        except Exception:
            pass
        _AVATAR["key"] = None

    def _avatar_picked(self, result_code, data):
        """Android thread: read the photo; the screen is updated in the Kivy thread."""
        try:
            from jnius import autoclass
            if result_code != autoclass("android.app.Activity").RESULT_OK or data is None or data.getData() is None:
                return
            uri = data.getData()
            resolver = autoclass("org.kivy.android.PythonActivity").mActivity.getContentResolver()
            raw = self._read_uri_bytes(resolver, uri, 12 * 1024 * 1024)
            if not raw or len(raw) > 12 * 1024 * 1024:
                raise LocalizedError(self.t("file_too_big"))
            with open(self.avatar_path(), "wb") as handle:
                handle.write(raw)
            _AVATAR["key"] = None

            def done(dt):
                after = getattr(self, "_avatar_after", None)
                if after:
                    try:
                        after()
                    except Exception:
                        save_crash("Avatar callback failed:\n" + traceback.format_exc())
            Clock.schedule_once(done, 0)
        except Exception as exc:
            save_crash("Avatar read failed:\n" + traceback.format_exc())
            message = self.friendly_error(exc)
            Clock.schedule_once(lambda dt: self.show_response(self.t("file_read_failed").format(message)), 0)

    # ---------------------------------------------------------------- attach panel (+): camera, gallery, file
    def _media_perm(self):
        try:
            from jnius import autoclass
            from android.permissions import check_permission
            sdk = int(autoclass("android.os.Build$VERSION").SDK_INT)
            perms = (["android.permission.READ_MEDIA_IMAGES", "android.permission.READ_MEDIA_VIDEO"] if sdk >= 33
                     else ["android.permission.READ_EXTERNAL_STORAGE"])
            return perms, all(check_permission(x) for x in perms)
        except Exception:
            return [], False

    def toggle_attach_panel(self, *_):
        if getattr(self, "_attach_open", False):
            self.close_attach_panel()
        else:
            self.open_attach_panel()

    def close_attach_panel(self, *_):
        panel = getattr(self, "attach_panel", None)
        self._attach_open = False
        self._attach_gen = getattr(self, "_attach_gen", 0) + 1
        if panel is not None:
            panel.clear_widgets()
            panel.height = 0
            panel.opacity = 0
        self._attach_sel = []

    def open_attach_panel(self):
        panel = getattr(self, "attach_panel", None)
        if panel is None:
            self.pick_attachment()
            return
        theme = THEMES[self.theme_index]
        tint = hex_color(theme["accent"])[:3]
        self._attach_open = True
        self._attach_sel = []
        self._attach_tiles = {}
        self._attach_gen = getattr(self, "_attach_gen", 0) + 1
        gen = self._attach_gen
        panel.clear_widgets()
        panel.height = dp(188)
        panel.opacity = 1
        side = dp(84)
        scroll = ScrollView(do_scroll_y=False, size_hint_y=None, height=side + dp(4), bar_width=0)
        row = BoxLayout(orientation="horizontal", size_hint=(None, 1), spacing=dp(8))
        row.bind(minimum_width=row.setter("width"))
        self._attach_row = row
        cam = MediaTile(side, tint=tint, icon="camera", label=self.t("att_camera"))
        cam.bind(on_release=lambda *_: (self.close_attach_panel(), self.open_camera_ask()))
        row.add_widget(cam)
        perms, ok = self._media_perm()
        if not ok:
            gal = MediaTile(side, tint=tint, icon="grid", label=self.t("att_gallery"))

            def ask(*_):
                try:
                    from android.permissions import request_permissions

                    def done(p, g):
                        Clock.schedule_once(lambda dt: (self.open_attach_panel() if getattr(self, "_attach_open", False) else None), 0.3)
                    request_permissions(perms, done)
                except Exception:
                    self.close_attach_panel()
                    self.pick_attachment(media=True)
            gal.bind(on_release=ask)
            row.add_widget(gal)
        scroll.add_widget(row)
        panel.add_widget(scroll)
        bar = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(46), spacing=dp(8))
        file_btn = IconRow(icon="doc", chevron=False, icon_rgba=(1, 1, 1, 0.92), tint=tint, alpha=0.12, font_size=dp(15),
                           color=hex_color(theme["text"]), text=self.t("att_file"))
        file_btn.bind(on_release=lambda *_: (self.close_attach_panel(), self.pick_attachment()))
        self._attach_add = FrostButton(tint=tint, alpha=0.30, radius=16, text=self.t("att_add").format(0), font_size=dp(15),
                                       color=hex_color(theme["text"]), halign="center")
        self._attach_add.disabled = True
        self._attach_add.bind(on_release=lambda *_: self._attach_add_selected())
        bar.add_widget(file_btn)
        bar.add_widget(self._attach_add)
        panel.add_widget(bar)
        if ok:
            threading.Thread(target=self._attach_load_gallery, args=(gen,), daemon=True).start()

    def _attach_toggle(self, uri, tile):
        sel = self._attach_sel
        room = 8 - len(getattr(self, "_pending_list", None) or [])
        if uri in sel:
            sel.remove(uri)
            tile.set_selected(False)
        elif len(sel) < room:
            sel.append(uri)
            tile.set_selected(True)
        else:
            self._media_notice(self.t("attach_max"))
        n = len(sel)
        try:
            self._attach_add.text = self.t("att_add").format(n)
            self._attach_add.disabled = n == 0
        except Exception:
            pass

    def _attach_add_tile(self, gen, uri, thumb, is_video, length):
        if gen != getattr(self, "_attach_gen", -1) or not getattr(self, "_attach_open", False):
            return
        theme = THEMES[self.theme_index]
        tile = MediaTile(dp(84), tint=hex_color(theme["accent"])[:3])
        tile.set_image(thumb)
        if is_video:
            tile.set_video(length)
        tile.bind(on_release=lambda t, u=uri: self._attach_toggle(u, t))
        self._attach_row.add_widget(tile)

    def _attach_load_gallery(self, gen):
        """Background thread: the newest pictures and videos of the phone as small thumbnails."""
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            resolver = activity.getContentResolver()
            FilesStore = autoclass("android.provider.MediaStore$Files")
            ImagesMedia = autoclass("android.provider.MediaStore$Images$Media")
            VideoMedia = autoclass("android.provider.MediaStore$Video$Media")
            ImagesThumbs = autoclass("android.provider.MediaStore$Images$Thumbnails")
            VideoThumbs = autoclass("android.provider.MediaStore$Video$Thumbnails")
            ContentUris = autoclass("android.content.ContentUris")
            Compress = autoclass("android.graphics.Bitmap$CompressFormat")
            FileOutputStream = autoclass("java.io.FileOutputStream")
            Size = autoclass("android.util.Size")
            sdk = int(autoclass("android.os.Build$VERSION").SDK_INT)
            files = FilesStore.getContentUri("external")
            cur = resolver.query(files, ["_id", "media_type", "duration"], "media_type IN (1,3)", None, "date_added DESC")
            cache = os.path.join(self.user_data_dir, "thumbs")
            os.makedirs(cache, exist_ok=True)
            count = 0
            while cur is not None and cur.moveToNext() and count < 36:
                if gen != getattr(self, "_attach_gen", -1):
                    break
                try:
                    mid, mtype, dur = int(cur.getLong(0)), int(cur.getInt(1)), int(cur.getLong(2) or 0)
                    is_video = mtype == 3
                    base = (VideoMedia if is_video else ImagesMedia).EXTERNAL_CONTENT_URI
                    uri = ContentUris.withAppendedId(base, mid)
                    bmp = None
                    if sdk >= 29:
                        bmp = resolver.loadThumbnail(uri, Size(256, 256), None)
                    else:
                        th = VideoThumbs if is_video else ImagesThumbs
                        bmp = th.getThumbnail(resolver, mid, 1, None)
                    if bmp is None:
                        continue
                    path = os.path.join(cache, ("v" if is_video else "i") + str(mid) + ".jpg")
                    out = FileOutputStream(path)
                    bmp.compress(Compress.JPEG, 82, out)
                    out.close()
                    length = ("%d:%02d" % (dur // 60000, (dur // 1000) % 60)) if is_video and dur else ""
                    Clock.schedule_once(lambda dt, u=str(uri.toString()), pth=path, v=is_video, ln=length:
                                        self._attach_add_tile(gen, u, pth, v, ln), 0)
                    count += 1
                except Exception:
                    continue
            if cur is not None:
                cur.close()
        except Exception:
            save_crash("Gallery load failed:\n" + traceback.format_exc())

    def _attach_add_selected(self):
        sel = list(getattr(self, "_attach_sel", []))
        self.close_attach_panel()
        if not sel:
            return

        def job():
            from jnius import autoclass
            resolver = autoclass("org.kivy.android.PythonActivity").mActivity.getContentResolver()
            Uri = autoclass("android.net.Uri")
            for u in sel:
                try:
                    item = self._read_picked(resolver, Uri.parse(u))
                    Clock.schedule_once(lambda dt, it=item: self._attachment_ui(*it), 0)
                except Exception as exc:
                    save_crash("Gallery item failed:\n" + traceback.format_exc())
                    message = self.friendly_error(exc)
                    Clock.schedule_once(lambda dt, m=message: self.show_response(self.t("file_read_failed").format(m)), 0)
        threading.Thread(target=job, daemon=True).start()

    def pick_attachment(self, *_, media=False):
        self._external()
        """Open Android document picker and send the selected image/text file to JARVIS."""
        try:
            from jnius import autoclass
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            Intent = autoclass("android.content.Intent")
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("*/*")
            if media:
                intent.putExtra(Intent.EXTRA_MIME_TYPES, ["image/*", "video/*"])
            intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, True)
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            self._attachment_pending = True
            PythonActivity.mActivity.startActivityForResult(intent, 7412)
        except Exception as exc:
            save_crash("Attachment picker failed: " + str(exc))
            self.show_response(self.t("file_picker_failed"))

    def _read_uri_bytes(self, resolver, uri, limit):
        """Bytes of a picked document. Three independent ways; the first one that returns data wins."""
        from jnius import autoclass
        raw = b""
        try:                                                        # 1) plain file descriptor, read by Python
            pfd = resolver.openFileDescriptor(uri, "r")
            fd = pfd.detachFd()
            with os.fdopen(fd, "rb") as handle:
                raw = handle.read(limit + 1)
        except Exception:
            save_crash("Read way 1 (descriptor) failed:\n" + traceback.format_exc())
            raw = b""
        if raw:
            return raw
        try:                                                        # 2) Android copies the stream into a temp file
            tmp = os.path.join(self.media_dir(), "_incoming.tmp")
            stream = resolver.openInputStream(uri)
            out = autoclass("java.io.FileOutputStream")(tmp)
            autoclass("android.os.FileUtils").copy(stream, out)
            out.close()
            stream.close()
            with open(tmp, "rb") as handle:
                raw = handle.read(limit + 1)
            os.remove(tmp)
        except Exception:
            save_crash("Read way 2 (FileUtils) failed:\n" + traceback.format_exc())
            raw = b""
        if raw:
            return raw
        stream = resolver.openInputStream(uri)                      # 3) Java channels
        output = autoclass("java.io.ByteArrayOutputStream")()
        try:
            copy_java_stream(stream, output, limit)
        except RuntimeError:
            raise LocalizedError(self.t("file_too_big"))
        stream.close()
        return java_bytes(output.toByteArray())

    def open_camera_ask(self, *_):
        """Menu 'Camera': a photo is taken and goes to the AI with the question 'what is this?'. The picture is removed from the gallery."""
        try:
            from jnius import autoclass, cast
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Intent = autoclass("android.content.Intent")
            MediaStore = autoclass("android.provider.MediaStore")
            ContentValues = autoclass("android.content.ContentValues")
            values = ContentValues()
            values.put("_display_name", "sai_camera_%d.jpg" % int(time.time()))
            values.put("mime_type", "image/jpeg")
            values.put("relative_path", "Pictures/SAI")
            uri = activity.getContentResolver().insert(autoclass("android.provider.MediaStore$Images$Media").EXTERNAL_CONTENT_URI, values)
            if uri is None:
                raise RuntimeError("MediaStore refused the file")
            self._cam_uri, self._cam_pending = uri, True
            intent = Intent(MediaStore.ACTION_IMAGE_CAPTURE)
            intent.putExtra(MediaStore.EXTRA_OUTPUT, cast("android.os.Parcelable", uri))
            self._external()
            activity.startActivityForResult(intent, 7415)
        except Exception:
            save_crash("Camera ask failed:\n" + traceback.format_exc())
            self.show_response(self.t("cam_failed"))

    def _camera_result(self, result_code):
        from jnius import autoclass
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        resolver = activity.getContentResolver()
        uri, self._cam_uri = getattr(self, "_cam_uri", None), None
        if uri is None:
            return
        try:
            Activity = autoclass("android.app.Activity")
            if result_code != Activity.RESULT_OK:
                return
            raw = self._read_uri_bytes(resolver, uri, 20 * 1024 * 1024)
            if not raw:
                raise RuntimeError("empty photo")

            Clock.schedule_once(lambda dt: self._attachment_ui("photo_%d.jpg" % int(time.time()), "image/jpeg", raw), 0)
        except Exception:
            save_crash("Camera result failed:\n" + traceback.format_exc())
            Clock.schedule_once(lambda dt: self.show_response(self.t("cam_failed")), 0)
        finally:
            try:
                resolver.delete(uri, None, None)          # the picture is not left in the gallery
            except Exception:
                pass

    def _read_picked(self, resolver, uri):
        """One picked file -> (name, mime, raw, video_path, frames_jpeg). A video is copied to the app folder in pieces (up to 100 MB)
        and the AI gets a sheet of a few frames; a picture or a file is read into memory (up to 20 MB)."""
        from jnius import autoclass
        mime = str(resolver.getType(uri) or "application/octet-stream")
        name, size = self._picked_name_size(resolver, uri)
        if mime.startswith("video/"):
            if size > 100 * 1024 * 1024:
                raise LocalizedError(self.t("video_too_big"))
            path = os.path.join(self.media_dir(), uuid.uuid4().hex[:8] + "__" + os.path.basename(name).replace("]", "_"))
            stream = resolver.openInputStream(uri)
            out = autoclass("java.io.FileOutputStream")(path)
            try:
                copy_java_stream(stream, out, 100 * 1024 * 1024)
            except RuntimeError:
                out.close()
                stream.close()
                try:
                    os.remove(path)
                except Exception:
                    pass
                raise LocalizedError(self.t("video_too_big"))
            out.close()
            stream.close()
            sheet = b""
            if size <= 25 * 1024 * 1024 or size == 0:
                sheet = self._video_frames(path)
            return name, mime, b"", path, sheet
        limit = 20 * 1024 * 1024
        raw = self._read_uri_bytes(resolver, uri, limit)
        if len(raw) > limit:
            raise LocalizedError(self.t("file_too_big"))
        if not raw:
            raise LocalizedError(self.t("file_empty"))
        return name, mime, raw, None, b""

    def _video_frames(self, path):
        """Four frames of the video (start, 1/3, 2/3, end) glued into one JPEG for the AI; b"" if it cannot be done."""
        try:
            from jnius import autoclass
            Retriever = autoclass("android.media.MediaMetadataRetriever")
            Bitmap = autoclass("android.graphics.Bitmap")
            Config = autoclass("android.graphics.Bitmap$Config")
            Canvas = autoclass("android.graphics.Canvas")
            Compress = autoclass("android.graphics.Bitmap$CompressFormat")
            Rect = autoclass("android.graphics.Rect")
            ByteArrayOutputStream = autoclass("java.io.ByteArrayOutputStream")
            r = Retriever()
            r.setDataSource(path)
            duration = int(r.extractMetadata(Retriever.METADATA_KEY_DURATION) or 0) * 1000        # microseconds
            frames = []
            for k in (0.05, 0.35, 0.65, 0.92):
                f = r.getFrameAtTime(int(duration * k), Retriever.OPTION_CLOSEST_SYNC)
                if f is not None:
                    frames.append(f)
            r.release()
            if not frames:
                return b""
            cell_w, cell_h = 640, 360
            sheet = Bitmap.createBitmap(cell_w * 2, cell_h * 2, Config.ARGB_8888)
            canvas = Canvas(sheet)
            for i, f in enumerate(frames[:4]):
                x, y = (i % 2) * cell_w, (i // 2) * cell_h
                canvas.drawBitmap(f, None, Rect(x, y, x + cell_w, y + cell_h), None)
            out = ByteArrayOutputStream()
            sheet.compress(Compress.JPEG, 80, out)
            return java_bytes(out.toByteArray())
        except Exception:
            save_crash("Video frames failed:\n" + traceback.format_exc())
            return b""

    def _media_tile(self, side, path, mime="", tap=None):
        """One square for any file: picture, video (poster + play mark), audio, or a file with its type."""
        theme = THEMES[self.theme_index]
        accent = hex_color(theme["accent"])[:3]
        kind = self._kind_of_path(path, mime)
        name = os.path.basename(path).split("__", 1)[-1]
        if kind == "image":
            tile = MediaTile(side, tint=accent)
            tile.set_image(path)
        elif kind == "video":
            tile = MediaTile(side, tint=accent)
            tile.set_video("")
            self._video_poster_async(path, tile)
        elif kind == "audio":
            tile = MediaTile(side, tint=accent, icon="speaker", label=name)
        else:
            tile = MediaTile(side, tint=accent, label=name)
            tile.set_center((os.path.splitext(name)[1][1:5] or "FILE").upper())
        if tap is not None:
            tile.bind(on_release=lambda *_: tap(path))
        return tile

    def _video_poster_async(self, path, tile):
        def job():
            try:
                import hashlib
                from jnius import autoclass
                cache = os.path.join(self.user_data_dir, "thumbs")
                os.makedirs(cache, exist_ok=True)
                key = hashlib.md5(path.encode("utf-8")).hexdigest()[:12]
                out_path, meta = os.path.join(cache, "vp_" + key + ".jpg"), os.path.join(cache, "vp_" + key + ".txt")
                length = ""
                if not os.path.exists(out_path):
                    Retriever = autoclass("android.media.MediaMetadataRetriever")
                    Compress = autoclass("android.graphics.Bitmap$CompressFormat")
                    r = Retriever()
                    r.setDataSource(path)
                    dur = int(r.extractMetadata(Retriever.METADATA_KEY_DURATION) or 0)
                    frame = r.getFrameAtTime(min(1000000, dur * 500) if dur else 0, Retriever.OPTION_CLOSEST_SYNC)
                    r.release()
                    if frame is None:
                        return
                    fos = autoclass("java.io.FileOutputStream")(out_path)
                    frame.compress(Compress.JPEG, 80, fos)
                    fos.close()
                    length = "%d:%02d" % (dur // 60000, (dur // 1000) % 60) if dur else ""
                    with open(meta, "w") as handle:
                        handle.write(length)
                else:
                    try:
                        length = open(meta).read().strip()
                    except Exception:
                        length = ""

                def apply(dt):
                    tile.set_image(out_path)
                    tile.set_video(length)
                Clock.schedule_once(apply, 0)
            except Exception:
                pass
        threading.Thread(target=job, daemon=True).start()

    def _attachment_ui(self, name, mime, raw, vpath=None, sheet=b""):
        """Kivy thread: picked pictures/files/videos wait above the input field; they go to the AI with the send button."""
        stage = "save"
        try:
            path = vpath or self._save_private(raw, os.path.basename(name).replace("]", "_"))
            stage = "stage"
            item = {"chat_id": self.chats.current_id, "name": name, "mime": mime, "raw": raw, "path": path, "sheet": sheet}
            queue = getattr(self, "_pending_list", None)
            if queue is None or (queue and queue[0].get("chat_id") != self.chats.current_id):
                queue = self._pending_list = []
            if len(queue) >= 8:
                self.show_response(self.t("attach_max"))
                return
            queue.append(item)
            self._pending_attachment = queue[0]
            self._refresh_attach_strip()
            self._sync_action_mode()
            if hasattr(self, "command_input"):
                self.command_input.focus = True
        except Exception as exc:
            save_crash("Attachment display failed at stage " + stage + ":\n" + traceback.format_exc())
            self.show_response(self.t("file_read_failed").format(self.friendly_error(exc) + " <" + stage + ">"))

    def clear_attachment(self, *_):
        queue = getattr(self, "_pending_list", None) or []
        if queue:
            queue.pop()                                  # the x removes the last added file
        self._pending_attachment = queue[0] if queue else None
        if not queue:
            self._pending_list = []
        self._refresh_attach_strip()
        self._sync_action_mode()

    def _attach_remove(self, index):
        queue = getattr(self, "_pending_list", None) or []
        if 0 <= index < len(queue):
            queue.pop(index)
        self._pending_attachment = queue[0] if queue else None
        self._refresh_attach_strip()
        self._sync_action_mode()

    def _refresh_attach_strip(self):
        """The preview row above the input: a small square for every waiting file, each with its own remove button."""
        strip = getattr(self, "attach_strip", None)
        if strip is None:
            return
        strip.clear_widgets()
        queue = getattr(self, "_pending_list", None) or []
        if not queue:
            strip.height = 0
            strip.opacity = 0
            return
        side = dp(62)
        strip.height = side + dp(10)
        strip.opacity = 1
        scroll = ScrollView(do_scroll_y=False, bar_width=0)
        row = BoxLayout(orientation="horizontal", size_hint=(None, 1), spacing=dp(8), padding=[dp(4), dp(4), dp(4), dp(2)])
        row.bind(minimum_width=row.setter("width"))
        for i, att in enumerate(queue):
            tile = self._media_tile(side, att["path"], att.get("mime", ""))
            rm = IconButton(kind="cross", tint=(1.0, 0.42, 0.48), alpha=0.85, radius=11, icon_rgba=(1, 1, 1, 1),
                            size_hint=(None, None), size=(dp(22), dp(22)), pos_hint={"right": 1.0, "top": 1.0})
            rm.bind(on_release=lambda *_, k=i: self._attach_remove(k))
            tile.add_widget(rm)
            row.add_widget(tile)
        scroll.add_widget(row)
        strip.add_widget(scroll)

    def _process_attachment(self, chat_id, att, prompt, force=None):
        name, mime, raw = att["name"], att["mime"], att["raw"]
        self._last_att = (chat_id, att, prompt)
        self._set_delivery(att.get("path"), "sending")
        if self._kind_of_path(att.get("path") or name, mime) == "audio" and not force:
            self._set_busy(self.t("server_thinking"))
            self._audio_to_ai(chat_id, att, prompt)
            return
        if mime.startswith("video/"):
            if att.get("sheet"):
                name, mime, raw = "frames.jpg", "image/jpeg", att["sheet"]
                prompt = (self.t("video_prompt") + " " + (prompt or "")).strip()
                att = dict(att, name=name, mime=mime, raw=raw)
            else:
                self._set_delivery(att.get("path"), "sent")
                self._attachment_answer(chat_id, self.t("video_noai"))
                return
        mode = "analyze"
        if force:
            mode = force
        elif mime.startswith("image/") and looks_like_remix(prompt):
            mode = "image_remix"
        elif mime.startswith("image/") and looks_like_edit(prompt, "image"):
            mode = "image_edit"
        elif is_text_file(name, mime) and looks_like_edit(prompt, "text"):
            mode = "text_edit"
        if mode in ("image_remix", "image_edit"):
            self._show_skeleton()
        self._set_busy(self.t("media_image") if mode == "image_remix" else self.t("media_edit") if mode != "analyze" else self.t("server_thinking"))
        target = self._upload_attachment if mode == "analyze" else self._attachment_edit_job
        args = (chat_id, name, mime, raw, prompt) if mode == "analyze" else (chat_id, name, mime, raw, prompt, mode)
        threading.Thread(target=target, args=args, kwargs={"path": att.get("path")}, daemon=True).start()

    def _attachment_net_failed(self, chat_id, path, message):
        """No connection: show the error with a Retry button below the sent file."""
        def show(dt):
            self._set_delivery(path, "failed")
            last = getattr(self, "_last_att", None)
            self._retry = (lambda: self._process_attachment(*last)) if last else None
            self._attachment_answer(chat_id, message + ("\n" + RETRY_MARK if self._retry else ""))
        Clock.schedule_once(show, 0)

    def _upload_attachment(self, chat_id, filename, mime, raw, prompt, path=None):
        import ssl
        boundary = "----SAI" + uuid.uuid4().hex
        def field(name, value):
            return ("--" + boundary + "\r\nContent-Disposition: form-data; name=\"" + name + "\"\r\n\r\n" + value + "\r\n").encode("utf-8")
        safe_name = os.path.basename(filename).replace('"', "_")
        body = field("prompt", prompt or self.t("file_prompt_server"))
        body += field("language", self.language if self.language in ("tg", "ru", "en") else "tg")
        body += ("--" + boundary + "\r\nContent-Disposition: form-data; name=\"file\"; filename=\"" + safe_name + "\"\r\nContent-Type: " + mime + "\r\n\r\n").encode("utf-8") + raw + ("\r\n--" + boundary + "--\r\n").encode("utf-8")
        try:
            ctx = None
            try:
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except Exception:
                pass
            req = urllib.request.Request(SERVER_BASE + "/analyze", data=body, method="POST", headers={"Content-Type": "multipart/form-data; boundary=" + boundary, "Authorization": "Bearer " + self.server_token})
            with urllib.request.urlopen(req, timeout=90, context=ctx) as response:
                result = json.loads(response.read().decode("utf-8"))
            answer = str(result.get("answer", self.t("file_no_answer")))
            Clock.schedule_once(lambda dt: self._set_delivery(path, "sent"), 0)
            self._bg_notify()
            Clock.schedule_once(lambda dt: self._attachment_answer(chat_id, answer), 0)
        except urllib.error.HTTPError as exc:
            save_crash("Attachment upload HTTP error: %s" % exc.code)
            detail = self.friendly_error(exc)
            Clock.schedule_once(lambda dt: self._set_delivery(path, "sent"), 0)
            self._bg_notify()
            Clock.schedule_once(lambda dt: self._attachment_answer(chat_id, detail), 0)
        except Exception as exc:
            save_crash("Attachment upload failed:\n" + traceback.format_exc())
            self._attachment_net_failed(chat_id, path, self.t("file_send_failed").format(self.friendly_error(exc)))

    def _attachment_answer(self, chat_id, answer):
        last = getattr(self, "_last_att", None)
        if last and PROMISE_RE.search(str(answer)) and last[1]["mime"].startswith("image/") and not getattr(self, "_promise_redo", False):
            # the text model only promised a picture ("being prepared..."): the picture is made now, for real
            self._promise_redo = True
            self._process_attachment(last[0], last[1], last[2] or "", force="image_remix")
            return
        self._promise_redo = False
        self._status_after_answer()
        self.deliver_answer(chat_id, answer)
        queue = getattr(self, "_att_queue", None)
        if queue:
            nxt = queue.pop(0)
            Clock.schedule_once(lambda dt: self._process_attachment(*nxt), 0.6)

    # ------------------------------------------------------------------ media: pictures and files
    def media_dir(self):
        path = os.path.join(self.user_data_dir, "media")
        os.makedirs(path, exist_ok=True)
        return path

    def _media_done(self, chat_id, text, say=""):
        self._status_after_answer() if say else self._voice_ready()
        self.set_orb_state("idle")
        self.add_chat_message(chat_id, "jarvis", text)
        if say:
            self.speak_answer(say)

    def _start_media_job(self, chat_id, kind, request):
        if not self.server_token.strip():
            self.add_chat_message(chat_id, "jarvis", self.t("server_missing"))
            return
        if not request:
            self.add_chat_message(chat_id, "jarvis", self.t("need_prompt"))
            return
        self._set_busy(self.t({"image": "media_image", "search": "media_search", "file": "media_file"}[kind]))
        if kind == "image":
            self._show_skeleton()
        target = {"image": self._job_generate, "search": self._job_search, "file": self._job_create_file}[kind]
        threading.Thread(target=target, args=(chat_id, request), daemon=True).start()

    def _job_create_file(self, chat_id, request):
        try:
            body, ctype = self._multipart({"prompt": request[:3000], "language": self._lang_code()})
            _headers, data = self._server_call("/edit-text", body, ctype, timeout=120)
            result = json.loads(data.decode("utf-8"))
            name, content = str(result.get("filename", "jarvis.txt")), str(result.get("text", ""))
            path = self._save_private(content.encode("utf-8"), name)
            preview = content[:700] + ("\n…" if len(content) > 700 else "")
            text = self.t("file_created").format(name) + "\n\n" + preview + "\n[[file:" + path + "]]"
            say = self.t("file_created").format(name)
        except Exception as exc:
            save_crash("File creation failed:\n" + traceback.format_exc())
            text, say = self.t("edit_failed").format(self.friendly_error(exc)), ""
        self._bg_notify()
        Clock.schedule_once(lambda dt: self._media_done(chat_id, text, say), 0)

    def _attachment_edit_job(self, chat_id, name, mime, raw, prompt, mode, path=None):
        saved = None
        try:
            if mode == "image_remix":
                body, ctype = self._multipart({"prompt": prompt[:600], "language": self._lang_code()}, (name, mime, raw))
                headers, data = self._server_call("/image/remix", body, ctype, timeout=200)
                saved = self._save_private(data, "sai_new" + headers.get("x-edit-ext", ".jpg"))
                plan = ""
                try:
                    import base64
                    plan = base64.b64decode(headers.get("x-edit-summary-b64", "")).decode("utf-8").strip()
                except Exception:
                    pass
                say = plan or self.t("remix_ready")
                text = say + "\n[[img:" + saved + "]]"
            elif mode == "image_edit":
                body, ctype = self._multipart({"prompt": prompt[:1000], "language": self._lang_code()}, (name, mime, raw))
                headers, data = self._server_call("/image/edit", body, ctype, timeout=150)
                import base64
                summary = ""
                try:
                    summary = base64.b64decode(headers.get("x-edit-summary-b64", "")).decode("utf-8")
                except Exception:
                    pass
                ext = headers.get("x-edit-ext", ".jpg")
                saved = self._save_private(data, "jarvis_edited" + ext)
                text = self.t("edit_ready").format(summary or "") + "\n[[img:" + saved + "]]"
                say = summary
            else:
                fname = name if name.lower().endswith(TEXT_FILE_EXTS) else name + ".txt"
                body, ctype = self._multipart({"prompt": prompt[:3000], "language": self._lang_code()}, (fname, "text/plain", raw))
                _headers, data = self._server_call("/edit-text", body, ctype, timeout=150)
                result = json.loads(data.decode("utf-8"))
                content = str(result.get("text", ""))
                base, ext = os.path.splitext(fname)
                out_name = base + "_edited" + ext
                saved = self._save_private(content.encode("utf-8"), out_name)
                preview = content[:700] + ("\n…" if len(content) > 700 else "")
                text = self.t("file_edited").format(out_name) + "\n\n" + preview + "\n[[file:" + saved + "]]"
                say = self.t("file_edited").format(out_name)
            Clock.schedule_once(lambda dt: self._set_delivery(path, "sent"), 0)
        except Exception as exc:
            save_crash("Attachment edit failed:\n" + traceback.format_exc())
            text, say = self.t("edit_failed").format(self.friendly_error(exc)), ""
            if isinstance(exc, urllib.error.HTTPError):
                Clock.schedule_once(lambda dt: self._set_delivery(path, "sent"), 0)
            else:
                self._attachment_net_failed(chat_id, path, text)
                return
        self._bg_notify()
        Clock.schedule_once(lambda dt: self._media_done(chat_id, text, say), 0)

    def open_block(self, kind, payload, lang=""):
        try:
            BlockViewer(self, kind, payload, lang).open()
        except Exception:
            detail = traceback.format_exc()
            save_crash("Open block failed:\n" + detail)
            self.show_error_popup("Open block failed:\n" + detail)

    def save_as(self, path):
        self._external()
        """The system 'save as' screen: the user chooses the folder and the file name."""
        import mimetypes
        try:
            from jnius import autoclass
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Intent = autoclass("android.content.Intent")
            name = os.path.basename(path)
            intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType(mimetypes.guess_type(name)[0] or "application/octet-stream")
            intent.putExtra(Intent.EXTRA_TITLE, name)
            self._save_as_path = path
            activity.startActivityForResult(intent, 7414)
        except Exception:
            save_crash("Save as failed:\n" + traceback.format_exc())
            self._media_notice(self.t("block_save_failed"))

    def open_media(self, path):
        try:
            MediaViewer(self, path).open()
        except Exception:
            detail = traceback.format_exc()
            save_crash("Open media failed:\n" + detail)
            self.show_error_popup("Open media failed:\n" + detail)

    def _media_notice(self, text):
        for widget in Window.children:
            if isinstance(widget, MediaViewer) and not widget.closing:
                widget.toast(text)
                return
        self.show_response(text)

    def copy_media(self, path):
        """Text files: the text goes to the clipboard. Pictures/other files: a content link that other apps can paste."""
        import mimetypes
        name = os.path.basename(path).split("__", 1)[-1]
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        try:
            if is_text_file(name, mime):
                from kivy.core.clipboard import Clipboard
                with open(path, "rb") as handle:
                    Clipboard.copy(handle.read(200000).decode("utf-8", "replace"))
            else:
                from jnius import autoclass
                cache = getattr(self, "_clip_uris", None)
                if cache is None:
                    cache = self._clip_uris = {}
                activity = autoclass("org.kivy.android.PythonActivity").mActivity
                resolver = activity.getContentResolver()
                uri = cache.get(path)
                if uri is None:
                    ContentValues = autoclass("android.content.ContentValues")
                    values = ContentValues()
                    values.put("_display_name", name)
                    values.put("mime_type", mime)
                    is_image = mime.startswith("image/")
                    values.put("relative_path", "Pictures/SAI" if is_image else "Download/SAI")
                    collection = (autoclass("android.provider.MediaStore$Images$Media") if is_image
                                  else autoclass("android.provider.MediaStore$Downloads")).EXTERNAL_CONTENT_URI
                    uri = resolver.insert(collection, values)
                    if uri is None:
                        raise RuntimeError("MediaStore refused the file")
                    out = resolver.openOutputStream(uri)
                    inp = autoclass("java.io.FileInputStream")(path)
                    copy_java_stream(inp, out)
                    inp.close()
                    out.close()
                    cache[path] = uri
                clip = autoclass("android.content.ClipData").newUri(resolver, name, uri)
                service = activity.getSystemService("clipboard")
                service.setPrimaryClip(clip)
            self._media_notice(self.t("view_copied"))
        except Exception as exc:
            save_crash("Copy media failed:\n" + traceback.format_exc())
            self._media_notice(self.t("copy_failed"))

    def _media_uri(self, path, name, mime):
        """A content:// address for a file of the app (gallery / downloads), made once and kept."""
        from jnius import autoclass
        cache = getattr(self, "_clip_uris", None)
        if cache is None:
            cache = self._clip_uris = {}
        uri = cache.get(path)
        if uri is not None:
            return uri
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        resolver = activity.getContentResolver()
        ContentValues = autoclass("android.content.ContentValues")
        values = ContentValues()
        values.put("_display_name", name)
        values.put("mime_type", mime)
        is_image = mime.startswith("image/")
        values.put("relative_path", "Pictures/SAI" if is_image else "Download/SAI")
        collection = (autoclass("android.provider.MediaStore$Images$Media") if is_image
                      else autoclass("android.provider.MediaStore$Downloads")).EXTERNAL_CONTENT_URI
        uri = resolver.insert(collection, values)
        if uri is None:
            raise RuntimeError("MediaStore refused the file")
        out = resolver.openOutputStream(uri)
        inp = autoclass("java.io.FileInputStream")(path)
        copy_java_stream(inp, out)
        inp.close()
        out.close()
        cache[path] = uri
        return uri

    def share_media(self, path):
        self._external()
        """The system 'send' list (messengers, mail, Bluetooth ...) like in any normal app."""
        import mimetypes
        name = os.path.basename(path).split("__", 1)[-1]
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        try:
            from jnius import autoclass, cast
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            Intent = autoclass("android.content.Intent")
            send = Intent(Intent.ACTION_SEND)
            if is_text_file(name, mime) and os.path.getsize(path) <= 120000:
                with open(path, "rb") as handle:
                    send.setType("text/plain")
                    send.putExtra(Intent.EXTRA_TEXT, handle.read().decode("utf-8", "replace"))
            else:
                uri = self._media_uri(path, name, mime)
                send.setType(mime)
                send.putExtra(Intent.EXTRA_STREAM, cast("android.os.Parcelable", uri))
                send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            activity.startActivity(Intent.createChooser(send, self.t("share_title")))
        except Exception:
            save_crash("Share failed:\n" + traceback.format_exc())
            self._media_notice(self.t("share_failed"))

    def save_media(self, path):
        """Copy a generated picture/file to the phone's gallery (Pictures/SAI) or Downloads (Download/SAI)."""
        import mimetypes
        name = os.path.basename(path).split("__", 1)[-1]
        mime = mimetypes.guess_type(name)[0] or "application/octet-stream"
        is_image = mime.startswith("image/")
        try:
            from jnius import autoclass
            sdk = autoclass("android.os.Build$VERSION").SDK_INT
            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            if sdk < 29:
                raise RuntimeError("Android 10+ is required")
            ContentValues = autoclass("android.content.ContentValues")
            values = ContentValues()
            values.put("_display_name", name)
            values.put("mime_type", mime)
            rel = "Pictures/SAI" if is_image else "Download/SAI"
            values.put("relative_path", rel)
            collection = (autoclass("android.provider.MediaStore$Images$Media") if is_image
                          else autoclass("android.provider.MediaStore$Downloads")).EXTERNAL_CONTENT_URI
            resolver = activity.getContentResolver()
            uri = resolver.insert(collection, values)
            if uri is None:
                raise RuntimeError("MediaStore refused the file")
            out = resolver.openOutputStream(uri)
            inp = autoclass("java.io.FileInputStream")(path)
            copy_java_stream(inp, out)
            inp.close()
            out.close()
            self._media_notice(self.t("saved_to").format(rel + "/" + name))
        except Exception as exc:
            save_crash("Saving media failed:\n" + traceback.format_exc())
            try:
                import shutil
                target = os.path.join(os.path.expanduser("~"), "Downloads")
                if not os.path.isdir(target):
                    raise RuntimeError(str(exc))
                shutil.copy(path, os.path.join(target, name))
                self._media_notice(self.t("saved_to").format(os.path.join(target, name)))
            except Exception:
                self._media_notice(self.t("save_failed").format(self.friendly_error(exc)))

    def copy_message(self, text, button=None):
        try:
            from kivy.core.clipboard import Clipboard
            Clipboard.copy(str(text))
        except Exception:
            save_crash("Copy failed:\n" + traceback.format_exc())
            self.show_response(self.t("copy_failed"))
            return
        if button is not None:
            button.set_kind("check")
            Clock.schedule_once(lambda dt: button.set_kind("copy"), 1.2)

    def open_emoji_panel(self, *_):
        """Emoji picker drawn by the app itself: taps insert the emoji into the command field."""
        theme = THEMES[self.theme_index]
        tint = hex_color(theme["accent"])[:3]
        box = BoxLayout(orientation="vertical", padding=dp(8), spacing=dp(6))
        tabs = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(44))
        scroll = ScrollView(do_scroll_x=False)
        grid = GridLayout(cols=7, spacing=dp(4), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        scroll.add_widget(grid)
        popup = self.make_popup(box, size_hint=(1, 0.5), pos_hint={"x": 0, "y": 0})

        def put(ch, *_):
            try:
                self.command_input.insert_text(ch)
            except Exception:
                self.command_input.text += ch

        def fill(index, *_):
            grid.clear_widgets()
            for ch in EMOJI_GROUPS[index][1]:
                cell = emoji_cell(ch, {"size_hint_y": None, "height": dp(44)}, lambda inst, c=ch: put(c))
                if cell is not None:           # only full-colour emoji are offered
                    grid.add_widget(cell)
            scroll.scroll_y = 1

        for i, (label, _chars) in enumerate(EMOJI_GROUPS):
            t = emoji_cell(label, {}, lambda inst, k=i: fill(k))
            if t is None:
                continue
            tabs.add_widget(t)
        back = GlassButton(text="\u232b", tint=tint, active=False, radius=12, font_size=dp(22),
                           color=hex_color(theme["text"]), size_hint_x=None, width=dp(52))
        back.bind(on_release=lambda *_: self.command_input.do_backspace())
        close = IconButton(kind="cross", tint=tint, alpha=0.12, radius=12, icon_rgba=hex_color(theme["text"]),
                           size_hint_x=None, width=dp(52))
        close.bind(on_release=lambda *_: popup.dismiss())
        tabs.add_widget(back)
        tabs.add_widget(close)
        box.add_widget(tabs)
        box.add_widget(scroll)
        fill(0)
        popup.open()

    def open_artifact(self, html):
        """Runs a one-file web app in a full-screen Android WebView: JavaScript on, no file access, no bridge to the app."""
        try:
            from jnius import autoclass, PythonJavaClass, java_method
            from android.runnable import run_on_ui_thread
        except Exception:
            self.toast_msg(self.t("art_fail"))
            return
        if getattr(self, "_art_root", None) is not None:
            return
        page = str(html)
        close_text = self.t("art_close")
        app = self

        class _Click(PythonJavaClass):
            __javainterfaces__ = ["android/view/View$OnClickListener"]
            __javacontext__ = "app"

            @java_method("(Landroid/view/View;)V")
            def onClick(self, view):
                app.close_artifact()

        @run_on_ui_thread
        def build():
            try:
                activity = autoclass("org.kivy.android.PythonActivity").mActivity
                WebView = autoclass("android.webkit.WebView")
                WebViewClient = autoclass("android.webkit.WebViewClient")
                LinearLayout = autoclass("android.widget.LinearLayout")
                LP = autoclass("android.widget.LinearLayout$LayoutParams")
                VLP = autoclass("android.view.ViewGroup$LayoutParams")
                Button = autoclass("android.widget.Button")
                Color = autoclass("android.graphics.Color")
                root = LinearLayout(activity)
                root.setOrientation(1)
                root.setBackgroundColor(Color.parseColor(THEMES[_ACTIVE_THEME[0]]["background"]))
                btn = Button(activity)
                btn.setText(close_text)
                click = _Click()
                app._art_click = click
                btn.setOnClickListener(click)
                web = WebView(activity)
                st = web.getSettings()
                st.setJavaScriptEnabled(True)
                st.setDomStorageEnabled(True)
                st.setAllowFileAccess(False)
                st.setAllowContentAccess(False)
                st.setAllowFileAccessFromFileURLs(False)
                st.setAllowUniversalAccessFromFileURLs(False)
                web.setWebViewClient(WebViewClient())
                web.setBackgroundColor(Color.WHITE)
                root.addView(btn, LP(-1, -2))
                root.addView(web, LP(-1, 0, 1.0))
                activity.addContentView(root, VLP(-1, -1))
                web.loadDataWithBaseURL("https://artifact.local/", page, "text/html", "utf-8", None)
                app._art_root, app._art_web = root, web
            except Exception:
                save_crash("Artifact open failed:\n" + traceback.format_exc())
        self._external()
        build()

    def close_artifact(self):
        root, web = getattr(self, "_art_root", None), getattr(self, "_art_web", None)
        self._art_root = self._art_web = None
        if root is None:
            return
        try:
            from android.runnable import run_on_ui_thread

            @run_on_ui_thread
            def kill():
                try:
                    parent = root.getParent()
                    if parent is not None:
                        parent.removeView(root)
                    web.destroy()
                except Exception:
                    save_crash("Artifact close failed:\n" + traceback.format_exc())
            kill()
        except Exception:
            pass

    # ---------------------------------------------------------------- Incoming messages (needs the message-reader build)
    def _files_dir(self):
        from jnius import autoclass
        return str(autoclass("org.kivy.android.PythonActivity").mActivity.getFilesDir().getAbsolutePath())

    # ---------------------------------------------------------------- Library
    def library_add(self, kind, payload, lang=""):
        self.library.add(kind, payload, "", lang)
        self._library_push()

    def _library_push(self):
        def job():
            try:
                self._json_call("POST", "/library", {"data": self.library.dump()}, timeout=40)
            except Exception:
                pass                                  # offline: it goes at the next change or start
        threading.Thread(target=job, daemon=True).start()

    def show_library(self, *_):
        theme = THEMES[self.theme_index]
        tint = hex_color(theme["accent"])[:3]
        body = BoxLayout(orientation="vertical", spacing=dp(8))
        scroll = ScrollView(do_scroll_x=False)
        grid = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        sheet_ref = {}
        filt = getattr(self, "_lib_filter", "all")
        items = [i for i in self.library.alive() if filt == "all" or i.get("kind") == filt]
        kind_name = {"text": "lib_text", "code": "lib_code", "table": "lib_table", "image": "lib_image", "file": "lib_file"}
        chips = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint=(None, 1))
        chips.bind(minimum_width=chips.setter("width"))
        for code, key in (("all", "lib_all"), ("image", "lib_image"), ("code", "lib_code"), ("table", "lib_table"),
                          ("text", "lib_text"), ("file", "lib_file")):
            on = filt == code
            chip = FrostButton(tint=tint, alpha=0.30 if on else 0.08, radius=16, text=mk(self.t(key)), font_size=dp(13), halign="center",
                               size_hint=(None, 1), width=dp(84), color=hex_color(theme["text"]))
            chip.bind(on_release=lambda inst, c=code: self._lib_set_filter(c, sheet_ref))
            chips.add_widget(chip)
        chip_scroll = ScrollView(do_scroll_y=False, size_hint_y=None, height=dp(40), bar_width=0)
        chip_scroll.add_widget(chips)
        body.add_widget(chip_scroll)
        body.children[0]
        for it in items:
            row = BoxLayout(orientation="horizontal", spacing=dp(6), size_hint_y=None, height=dp(64))
            label = "[b]" + mk(str(it.get("title", "-"))[:48]) + "[/b]\n[size=11sp][color=" + muted() + "]" + \
                    mk(self.t(kind_name.get(it.get("kind"), "lib_text")) + "  \u00b7  " + format_time(time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(it.get("t", 0))))) + "[/color][/size]"
            open_btn = FrostButton(tint=tint, alpha=0.10, text=label, font_size=dp(14), color=hex_color(theme["text"]))
            open_btn.bind(on_release=lambda inst, i=it: (sheet_ref["s"].dismiss(), Clock.schedule_once(lambda dt: self.open_library_item(i), 0.15)))
            del_btn = IconButton(kind="trash", tint=(1.0, 0.42, 0.48), alpha=0.12, radius=16, icon_rgba=hex_color(theme["text"]),
                                 size_hint_x=None, width=dp(56))
            del_btn.bind(on_release=lambda inst, i=it: self._library_delete(i, sheet_ref))
            row.add_widget(open_btn)
            row.add_widget(del_btn)
            grid.add_widget(row)
        if not items:
            grid.add_widget(make_label(self.t("lib_empty"), 13, theme["text"], False, size_hint_y=None, height=dp(90),
                                       text_size=(Window.width * 0.7, None)))
        scroll.add_widget(grid)
        body.add_widget(scroll)
        last = self._last_ai_text()
        if last:
            self.frost_row(body, self.t("lib_save_last"), False, lambda *_: self._library_save_last(sheet_ref), 50, center=True)
        sheet_ref["s"] = GlassSheet(self, self.t("lib_title"), body)
        sheet_ref["s"].open()

    def _library_save_last(self, sheet_ref):
        text = self._last_ai_text()
        if text:
            self.library_add("text", text[:20000])
        sheet_ref["s"].dismiss()
        Clock.schedule_once(lambda dt: self.show_library(), 0.2)

    def _library_delete(self, item, sheet_ref):
        self.library.remove(item["id"])
        self._library_push()
        sheet_ref["s"].dismiss()
        Clock.schedule_once(lambda dt: self.show_library(), 0.2)

    def open_library_item(self, item):
        kind = item.get("kind")
        if kind in ("image", "file"):
            if os.path.exists(str(item.get("payload", ""))):
                self.open_media(item["payload"])
            return
        if kind == "table":
            self.open_block("table", item.get("payload") or [], "")
        else:
            self.open_block("code" if kind == "code" else "text", item.get("payload") or "", item.get("lang", ""))

    def _mv_pick_script(self, pool):
        """Матни тасодуфиро аз рӯйхат мегирад, ки бо матни дафъаи гузашта якхела набошад."""
        choices = [t for t in pool if t != getattr(self, "_mv_last_script", "")] or list(pool)  # матнҳо бе матни охирин
        text = random.choice(choices)  # як матни тасодуфӣ
        self._mv_last_script = text  # онро ба ёд мегирем
        return text  # матнро бармегардонем

    def _mv_new_text(self):
        """Матни нав: аввал аз AI (сервер), агар нашуд аз рӯйхати захиравӣ."""
        ref = self._mv  # ҳолати саҳифаи «Овози ман»
        self._mv_say(self.t("myvoice_newtext_wait"))  # менависем, ки матн омода мешавад

        def job():
            text = ""  # матни AI (аввал холӣ)
            try:
                data = self._json_call("GET", "/voice/script?language=" + self.language, None, timeout=30)  # аз сервер матн мепурсем
                text = str(data.get("text", "")).strip()  # матни ҷавобро мегирем
            except Exception:
                save_crash("Voice script failed:\n" + traceback.format_exc())  # хаторо сабт мекунем
            if not text or text == getattr(self, "_mv_last_script", ""):  # агар матн нест ё ҳамон пештара аст
                text = self._mv_pick_script(MY_VOICE_SCRIPTS.get(self.language, MY_VOICE_SCRIPTS["tg"]))  # аз рӯйхати захиравӣ мегирем

            def show(dt):
                self._mv_last_script = text  # матни нишондодашударо ба ёд мегирем
                try:
                    ref["sample"].text = mk(text)  # матнро дар саҳифа менависем
                except Exception:
                    pass  # агар саҳифа баста шуда бошад, хомӯш мегузарем
                self._mv_say("")  # хати ҳолатро тоза мекунем
            Clock.schedule_once(show, 0)  # дар риштаи асосии экран нишон медиҳем
        threading.Thread(target=job, daemon=True).start()  # корро дар риштаи алоҳида иҷро мекунем

    def _mv_pick_file(self):
        """Файли овозиро аз телефон интихоб мекунад (mp3, m4a, wav ва ғайра)."""
        try:
            from jnius import autoclass  # китобхонаи пайвастшавӣ ба Android
            PythonActivity = autoclass("org.kivy.android.PythonActivity")  # дарчаи асосии барнома
            Intent = autoclass("android.content.Intent")  # ниятҳои Android
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)  # интихоби ҳуҷҷат
            intent.addCategory(Intent.CATEGORY_OPENABLE)  # танҳо файлҳои кушодашаванда
            intent.setType("audio/*")  # танҳо файлҳои овозӣ
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)  # иҷозати хондан
            self._external()  # ба барнома мегӯем, ки ҳозир ба барномаи беруна мераванд (қулфи PIN халал нарасонад)
            self._mv_file_pending = True  # ишора: интизори натиҷаи интихоб ҳастем
            PythonActivity.mActivity.startActivityForResult(intent, 7416)  # интихобкунаки файлро мекушоем
        except Exception:
            save_crash("Voice file picker failed:\n" + traceback.format_exc())  # хаторо сабт мекунем
            self._mv_say(self.t("file_picker_failed"))  # ба корбар хабар медиҳем

    def _mv_file_picked(self, result_code, data):
        """Файли интихобшударо ба папкаи барнома мекопия мекунад ва барои фиристодан омода мекунад."""
        try:
            from jnius import autoclass  # китобхонаи пайвастшавӣ ба Android
            Activity = autoclass("android.app.Activity")  # барои RESULT_OK
            if result_code != Activity.RESULT_OK or data is None or data.getData() is None:  # агар корбар бекор кард
                return  # ҳеҷ кор намекунем
            uri = data.getData()  # суроғаи файли интихобшуда
            resolver = autoclass("org.kivy.android.PythonActivity").mActivity.getContentResolver()  # хонандаи ҳуҷҷатҳо
            mime = str(resolver.getType(uri) or "audio/mp4")  # навъи файл
            ext = {"audio/mpeg": "mp3", "audio/mp3": "mp3", "audio/wav": "wav", "audio/x-wav": "wav", "audio/wave": "wav",
                   "audio/ogg": "ogg", "audio/aac": "aac", "audio/flac": "flac"}.get(mime, "m4a")  # пасванд аз рӯи навъ
            raw = self._read_uri_bytes(resolver, uri, 10 * 1024 * 1024)  # файлро то 10 МБ мехонем
            if not raw or len(raw) > 10 * 1024 * 1024:  # агар холӣ ё хеле калон аст
                Clock.schedule_once(lambda dt: self._mv_say(self.t("myvoice_file_big")), 0)  # огоҳӣ медиҳем
                return  # қатъ мекунем
            path = os.path.join(self.user_data_dir, "my_voice_file_" + uuid.uuid4().hex[:8] + "." + ext)  # ҷои нигоҳдорӣ
            with open(path, "wb") as handle:  # файлро барои навиштан мекушоем
                handle.write(raw)  # маълумотро менависем

            def ready(dt):
                ref = self._mv  # ҳолати саҳифа
                ref["path"] = path  # роҳи файли нав
                ref["fname"] = "my_voice." + ext  # номи файл барои фиристодан
                ref["ctype"] = mime if mime.startswith("audio/") else "audio/mp4"  # навъи файл барои фиристодан
                self._mv_say(self.t("myvoice_file_ready"))  # менависем, ки файл тайёр аст
            Clock.schedule_once(ready, 0)  # дар риштаи асосии экран иҷро мекунем
        except Exception:
            save_crash("Voice file read failed:\n" + traceback.format_exc())  # хаторо сабт мекунем
            Clock.schedule_once(lambda dt: self._mv_say(self.t("myvoice_fail_rec")), 0)  # ба корбар хабар медиҳем

    def _mv_toggle(self, rec_btn, send_btn):
        ref = self._mv
        if ref.get("rec") is None:
            def go(ok):
                if not ok:
                    self._mv_say(self.t("myvoice_noperm"))
                    return
                self._mv_start(rec_btn)
            request_microphone(lambda ok: Clock.schedule_once(lambda dt: go(ok), 0))
        else:
            self._mv_stop(rec_btn)

    def _mv_start(self, rec_btn):
        ref = self._mv
        try:
            from jnius import autoclass
            MediaRecorder = autoclass("android.media.MediaRecorder")
            path = os.path.join(self.user_data_dir, "my_voice_" + uuid.uuid4().hex[:8] + ".m4a")
            recorder = MediaRecorder()
            recorder.setAudioSource(1)
            recorder.setOutputFormat(2)
            recorder.setAudioEncoder(3)
            recorder.setAudioSamplingRate(44100)
            recorder.setAudioEncodingBitRate(128000)
            recorder.setMaxDuration(45000)
            recorder.setOutputFile(path)
            recorder.prepare()
            recorder.start()
            ref.update({"rec": recorder, "path": path, "t0": time.time(), "fname": "my_voice.m4a", "ctype": "audio/mp4"})
            rec_btn.text = mk(self.t("myvoice_stop"))
            ref["tick"] = Clock.schedule_interval(lambda dt: self._mv_say(self.t("myvoice_recording").format(int(time.time() - ref["t0"]))), 0.5)
        except Exception:
            save_crash("My voice record failed:\n" + traceback.format_exc())
            self._mv_say(self.t("myvoice_fail_rec"))

    def _mv_stop(self, rec_btn=None):
        ref = self._mv
        recorder = ref.get("rec")
        ref["rec"] = None
        try:
            if ref.get("tick") is not None:
                ref["tick"].cancel()
        except Exception:
            pass
        if recorder is not None:
            for fn in (recorder.stop, recorder.release):
                try:
                    fn()
                except Exception:
                    pass
        seconds = time.time() - ref.get("t0", time.time())
        if rec_btn is not None:
            rec_btn.text = mk(self.t("myvoice_rec"))
        if seconds < 8:
            ref["path"] = ""
            self._mv_say(self.t("myvoice_short"))
        else:
            self._mv_say(self.t("myvoice_ready").format(int(seconds)))

    def _mv_cancel(self):
        ref = getattr(self, "_mv", None)
        if ref and ref.get("rec") is not None:
            self._mv_stop()

    def _mv_send(self, ref):
        if ref.get("rec") is not None:
            self._mv_say(self.t("myvoice_stop_first"))
            return
        if not ref.get("consent"):
            self._mv_say(self.t("myvoice_need_consent"))
            return
        path = ref.get("path", "")
        if not path or not os.path.exists(path):
            self._mv_say(self.t("myvoice_need_rec"))
            return
        self._mv_say(self.t("myvoice_sending"))

        def job():
            try:
                import ssl
                with open(path, "rb") as handle:
                    audio = handle.read()
                boundary = "----SAIVoice" + uuid.uuid4().hex
                body = (("--" + boundary + '\r\nContent-Disposition: form-data; name="file"; filename="' + ref.get("fname", "my_voice.m4a") + '"\r\nContent-Type: ' + ref.get("ctype", "audio/mp4") + '\r\n\r\n').encode("utf-8")
                        + audio + ("\r\n--" + boundary + "--\r\n").encode("utf-8"))
                request = urllib.request.Request(SERVER_BASE + "/voice/clone?consent=1", data=body, method="POST", headers={
                    "Content-Type": "multipart/form-data; boundary=" + boundary, "Authorization": "Bearer " + self.server_token,
                    "Accept": "application/json"})
                try:
                    import certifi
                    ctx = ssl.create_default_context(cafile=certifi.where())
                except Exception:
                    ctx = None
                with urllib.request.urlopen(request, timeout=120, context=ctx) as response:
                    result = json.loads(response.read().decode("utf-8"))
                voice_id = str(result.get("voice_id", ""))
                if not voice_id:
                    raise RuntimeError("no voice id")

                def done(dt):
                    self.my_voice_id = voice_id
                    self.fish_voice = voice_id
                    self.fish_voice_name = self.t("myvoice_title")
                    self.fish_voice_desc = ""
                    self.voice_engine = "fish"
                    self.save_settings()
                    try:
                        os.remove(path)
                    except Exception:
                        pass
                    self._mv_say(self.t("myvoice_done"))
                Clock.schedule_once(done, 0)
            except Exception as exc:
                detail = ""
                try:
                    detail = exc.read(300).decode("utf-8", "ignore") if hasattr(exc, "read") else ""
                except Exception:
                    pass
                save_crash("My voice upload failed: " + type(exc).__name__ + " " + detail + "\n" + traceback.format_exc())
                reason = ""  # сабаби хато аз ҷониби сервер (аввал холӣ)
                try:  # кӯшиш мекунем, ки матни хатои серверро хонем
                    reason = str(json.loads(detail).get("detail", ""))[:160]  # майдони «detail»-и ҷавоби JSON
                except Exception:  # агар ҷавоб JSON набошад
                    reason = ""  # сабаб холӣ мемонад
                code = (" " + str(getattr(exc, "code", ""))) if hasattr(exc, "code") else ""  # рамзи HTTP (масалан 502)
                msg = self.t("myvoice_fail_send") + "\n(" + (reason or (type(exc).__name__ + code)) + ")"  # хабар бо сабаб дар қавс
                if "CLONE_UNAVAILABLE" in reason:  # Fish сохтани овозро аз API иҷозат намедиҳад
                    msg = self.t("myvoice_unavail")
                Clock.schedule_once(lambda dt: self._mv_say(msg), 0)
        threading.Thread(target=job, daemon=True).start()

    def _mv_use(self):
        self.fish_voice = self.my_voice_id
        self.fish_voice_name = self.t("myvoice_title")
        self.voice_engine = "fish"
        self.save_settings()
        self._mv_say(self.t("myvoice_done"))

    def _mv_delete(self):
        def job():
            try:
                self._json_call("DELETE", "/voice/mine", None, timeout=40)
                def done(dt):
                    if self.fish_voice == self.my_voice_id:
                        self.fish_voice = ""
                        self.fish_voice_name = ""
                    self.my_voice_id = ""
                    self.save_settings()
                    try:
                        self._mv["sheet"].dismiss()
                    except Exception:
                        pass
                    Clock.schedule_once(lambda d: self.show_my_voice(), 0.2)
                Clock.schedule_once(done, 0)
            except Exception:
                save_crash("My voice delete failed:\n" + traceback.format_exc())
                Clock.schedule_once(lambda dt: self._mv_say(self.t("myvoice_fail_send")), 0)
        threading.Thread(target=job, daemon=True).start()
