#!/usr/bin/env python3
"""
S.A.I Fish Speech Voiceover Utility (sai_termux_ovoz.py)
Usage: python sai_termux_ovoz.py "Текст для озвучки" [output.mp3]
"""

import os
import sys
import json
import urllib.request

CONFIG_FILE = "fish_key.json"
FISH_TTS_URL = "https://api.fish.audio/v1/tts"

def get_api_key():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                data = json.load(f)
                if data.get("api_key"):
                    return data["api_key"].strip()
                if data.get("key"):
                    return data["key"].strip()
        except Exception:
            pass
    api_key = os.environ.get("FISH_API_KEY", "").strip()
    if not api_key:
        print("[-] Ошибка: API ключ Fish Speech не найден в fish_key.json или окружении.")
        sys.exit(1)
    return api_key

def main():
    if len(sys.argv) < 2:
        print("Использование: python sai_termux_ovoz.py \"Текст\" [выходной_файл.mp3]")
        sys.exit(1)
        
    text = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else "sai_voice_output.mp3"
    
    api_key = get_api_key()
    
    body = {
        "text": text,
        "format": "mp3",
        "mp3_bitrate": 192,
        "latency": "balanced",
        "normalize": True
    }
    
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "model": os.environ.get("FISH_MODEL", "s2.1-pro-free").strip() or "s2.1-pro-free"
    }
    
    print(f"[*] Синтез речи через Fish Speech для: \"{text}\"...muj")
    req_data = json.dumps(body, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(FISH_TTS_URL, data=req_data, headers=headers, method="POST")
    
    try:
        with urllib.request.urlopen(req, timeout=60) as response:
            audio_data = response.read()
            with open(output_file, "wb") as f:
                f.write(audio_data)
            print(f"[+] Озвучка успешно создана и сохранена в '{output_file}'!")
    except Exception as e:
        print(f"[-] Ошибка при запросе к Fish Audio API: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
