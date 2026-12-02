"""S.A.I Android Assistant
Kivy + Buildozer compatible. Uses built-in urllib for network tasks."""

import base  # runs the platform set-up (fonts, window, permissions) before anything else
from kivy.app import App

from app import CoreMixin
from chat import ChatMixin
from device import DeviceMixin
from files import FilesMixin
from voice import VoiceMixin


class JarvisApp(CoreMixin, ChatMixin, VoiceMixin, FilesMixin, DeviceMixin, App):
    NOTIFY_ID = 4107


if __name__ == "__main__":
    JarvisApp().run()
