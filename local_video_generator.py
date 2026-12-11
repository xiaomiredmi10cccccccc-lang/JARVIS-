#!/usr/bin/env python3
"""
Local Offline Video & Banner Generator using Pillow and FFmpeg
100% ройгон, бидуни интернет ва серверҳои беруна кор мекунад.
"""

import os
import sys
from PIL import Image, ImageDraw, ImageFont

def generate_local_video(text="Душанбе - Шаҳри Зебо 🇹🇯"):
    print("[*] Сохтани тасвири зебо бо матн...")
    
    width, height = 1280, 720
    image = Image.new("RGB", (width, height), color="#0f172a")
    draw = ImageDraw.Draw(image)
    
    # Draw gradient background
    for y in range(height):
        r = int(15 + (y / height) * 30)
        g = int(23 + (y / height) * 40)
        b = int(42 + (y / height) * 80)
        draw.line([(0, y), (width, y)], fill=(r, g, b))
        
    # Draw decorative rectangle card in center
    card_margin = 100
    draw.rounded_rectangle(
        [card_margin, card_margin, width - card_margin, height - card_margin],
        radius=25,
        fill=(15, 23, 42, 220),
        outline=(245, 158, 11),
        width=4
    )
    
    # Draw text
    try:
        # Try to use a system font if available, otherwise default
        font = ImageFont.load_default()
    except Exception:
        font = None
        
    # Draw title text
    draw.text((width / 2, height / 2 - 40), text, fill="#f59e0b", anchor="mm")
    draw.text((width / 2, height / 2 + 30), "Скрипти локалии офлайн - 100% ройгон", fill="#38bdf8", anchor="mm")
    
    image_path = "local_frame.jpg"
    image.save(image_path)
    print(f"[+] Тасвир бо муваффақият захира шуд: {image_path}")
    
    print("[*] Табдил додани тасвир ба видео бо FFmpeg...")
    video_output = "local_video.mp4"
    
    # FFmpeg command to loop image into 5-second video with smooth fade/zoom
    cmd = f"ffmpeg -y -loop 1 -i {image_path} -t 5 -c:v libx264 -pix_fmt yuv420p -vf 'scale=1280:720' {video_output}"
    exit_code = os.system(cmd)
    
    if exit_code == 0:
        print(f"\n[+] ВИДЕО БО МУВАФФҚИЯТ СОХТА ШУД: {video_output} 🎉")
    else:
        print("[-] Хатогӣ ҳангоми сохтани видео бо FFmpeg.")

if __name__ == "__main__":
    user_text = input("Матни видеоро ворид кунед (Масалан: 'Душанбе 2026'): ").strip()
    if not user_text:
        user_text = "Душанбе - Шаҳри Оташин 🇹🇯"
    generate_local_video(user_text)
