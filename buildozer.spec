[app]

title = S.A.I
package.name = jarvis
package.domain = org.jarvis

source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf,dat
# Папкаҳои сервер ва workflow ба APK намераванд (барнома аз онҳо ҳеҷ чиз import намекунад)
source.exclude_dirs = server,.github

# Версия бояд бо APP_VERSION дар main.py яксон бошад (дар он ҷо: "2026.11.17")
version = 2026.11.17
# Рамзи версия барои Android (Google Play): ҳар нашри нав бояд аз пештара калонтар бошад
android.numeric_version = 20261117

requirements = python3==3.11.5,hostpython3==3.11.5,kivy==2.3.0,pyjnius,requests,certifi,urllib3,idna,chardet

icon.filename = %(source.dir)s/assets/icon.png
icon.adaptive_foreground.filename = %(source.dir)s/assets/adaptive_fg.png
icon.adaptive_background.filename = %(source.dir)s/assets/adaptive_bg.png
presplash.filename = %(source.dir)s/assets/presplash.png
android.presplash_color = #000000

orientation = portrait

# Java-коди худамон: хондани огоҳиҳо (NotifyListener.java) ва wake word (WakeCore.java).
# БЕ ИН САТР Java-файлҳо дар APK таркиб намешаванд ва ин ду хусусият кор намекунанд!
android.add_src = java

# Диққат: QUERY_ALL_PACKAGES, READ_SMS, READ_CONTACTS барои Google Play
# эъломати махсус мехоҳанд (эҳтимоли рад). Агар танҳо беруни Play нашр кунед, мушкил нест.
android.permissions = INTERNET,RECORD_AUDIO,ACCESS_NETWORK_STATE,com.android.alarm.permission.SET_ALARM,QUERY_ALL_PACKAGES,POST_NOTIFICATIONS,WAKE_LOCK,READ_SMS,READ_CONTACTS,READ_MEDIA_IMAGES,READ_MEDIA_VIDEO,READ_EXTERNAL_STORAGE

p4a.branch = v2024.01.21
android.api = 33
android.minapi = 24
android.ndk = 25b

# Телефонҳои 32-бит (кӯҳна/арзон): агар мехоҳед дастгирӣ кунед, нависед
# android.archs = arm64-v8a,armeabi-v7a
# (ҳаҷми APK ва вақти сохтан ду баробар мешавад)
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]

log_level = 2
warn_on_root = 1
