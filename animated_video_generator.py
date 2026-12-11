#!/usr/bin/env python3
"""
Dynamic Animated Video Generator using Pillow and FFmpeg
Сохтани кадрҳои сершумор бо ҳаракати матн ва рангубор ва табдил ба видеои динамикӣ.
"""

import os
import sys
from PIL import Image, ImageDraw

def generate_animated_video(text="Душанбе 2026 🇹🇯"):
    print("[*] Оғози сохтани кадрҳои аниматсионӣ...")
    
    width, height = 1280, 720
    fps = 25
    duration_sec = 4
    total_frames = fps * duration_sec
    
    frames_dir = "frames"
    os.makedirs(frames_dir, exist_ok=True)
    
    for i in range(total_frames):
        # Create gradient background that shifts with frame index
        image = Image.new("RGB", (width, height), color="#0f172a")
        draw = ImageDraw.Draw(image)
        
        shift = (i / total_frames) * 50
        for y in range(height):
            r = int(15 + ((y + shift) / height) * 40) % 255
            g = int(23 + (y / height) * 50)
            b = int(42 + ((y - shift) / height) * 90) % 255
            draw.line([(0, y), (width, y)], fill=(r, g, b))
            
        # Draw decorative card
        card_margin = 100
        draw.rounded_rectangle(
            [card_margin, card_margin, width - card_margin, height - card_margin],
            radius=25,
            fill=(15, 23, 42, 220),
            outline=(245, 158, 11),
            width=4
        )
        
        # Moving text position (X coordinate moves across screen)
        # Smooth movement calculation
        text_x = int((width / 2) + ((i - total_frames / 2) * 3))
        text_y = height / 2 - 30
        
        # Draw title text
        draw.text((width / 2, text_y), text, fill="#f59e0b", anchor="mm")
        draw.text((width / 2, text_y + 70), f"Кадри {i+1} / {total_frames}", fill="#38bdf8", anchor="mm")
        
        # Save frame
        frame_path = os.path.join(frames_dir, f"frame_{i:04d}.jpg")
        image.save(frame_path, quality=90)
        
    print(f"[+] Ҳамаи {total_frames} кадр сохта шуданд.")
    
    print("[*] Муттаҳид кардани кадрҳо ба видео бо FFmpeg...")
    video_output = "animated_video.mp4"
    
    # FFmpeg command to compile image sequence into MP4 video
    cmd = f"ffmpeg -y -framerate {fps} -i {frames_dir}/frame_%04d.jpg -c:v libx264 -pix_fmt yuv420p {video_output}"
    exit_code = os.system(cmd)
    
    if exit_code == 0:
        print(f"\n[+] ВИДЕОИ ДИНАМИКӢ БО МУВАФФҚИЯТ СОХТА ШУД: {video_output} 🎉")
    else:
        print("[-] Хатогӣ ҳангоми сохтани видео бо FFmpeg.")

if __name__ == "__main__":
    user_text = input("Матни ҳаракаткунандаро ворид кунед: ").strip()
    if not user_text:
        user_text = "Душанбе - Маркази Саъду Офариниш 🇹🇯"
    generate_animated_video(user_text)
