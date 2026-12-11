#!/usr/bin/env python3
"""
S.A.I Cinematic Promo Video Generator: "Программирование — это нелегко!"
1080x1920, 30fps, 35 seconds vertical video.
Style: Dark blue background #0A0F2E with grid & particles, Cyan #00D4FF, Green #00FF88, Yellow #FFD43B, Red #FF4444.
"""

import os
import math
from PIL import Image, ImageDraw, ImageFont

def generate_video():
    width, height = 1080, 1920
    fps = 30
    duration_sec = 35
    total_frames = fps * duration_sec
    
    frames_dir = "programming_frames"
    os.makedirs(frames_dir, exist_ok=True)
    
    font_path = "/system/fonts/DroidSans-Bold.ttf"
    if not os.path.exists(font_path):
        font_path = "/system/fonts/DroidSans.ttf"
        
    try:
        font_title = ImageFont.truetype(font_path, 54)
        font_sub = ImageFont.truetype(font_path, 34)
        font_code = ImageFont.truetype(font_path, 22)
        font_badge = ImageFont.truetype(font_path, 26)
    except Exception:
        font_title = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_code = ImageFont.load_default()
        font_badge = ImageFont.load_default()
        
    scenes = [
        (0, 7, "ВЫЗОВ", "ПРОГРАММИРОВАНИЕ —", "ЭТО НЕПРОСТО! 💻", "Милионы строк кода и бесконечный поиск ошибок"),
        (7, 14, "ДЕБАГ", "БЕССОННЫЕ НОЧИ", "И БАГИ В 3 ЧАСА НОЧИ 🐛", "Segmentation Fault, NullPointerException..."),
        (14, 22, "УСПЕХ", "НО КАЖДЫЙ КОММИТ", "ВЕДЬ К ПОБЕДЕ! ✨", "git commit -m 'Fix final bug & deploy'"),
        (22, 30, "БУДУЩЕЕ", "СОЗДАВАЙТЕ ТЕХНОЛОГИИ", "С СЕХНИКОЙ И S.A.I 🚀", "Инновации, скорость и искусственный интеллект"),
        (30, 35, "ФИНАЛ", "КОД МЕНЯЕТ МИР", "БУДЬТЕ ПЕРВЫМИ! 🇹🇯", "S.A.I • Digital Assistant 2026")
    ]
    
    print(f"[*] Огози рендери {total_frames} кадров (35 секунд)...")
    
    for i in range(total_frames):
        t = i / fps
        
        active = scenes[0]
        for start, end, badge, line1, line2, sub in scenes:
            if start <= t < end:
                active = (start, end, badge, line1, line2, sub)
                break
        _, _, badge_text, l1, l2, sub_text = active
        
        # Background #0A0F2E with animated grid and particles
        image = Image.new("RGB", (width, height), color="#0A0F2E")
        draw = ImageDraw.Draw(image, "RGBA")
        
        # Grid lines
        grid_spacing = 60
        grid_offset = int((i * 1.5) % grid_spacing)
        for gx in range(0, width, grid_spacing):
            draw.line([(gx, 0), (gx, height)], fill=(0, 212, 255, 15), width=1)
        for gy in range(grid_offset, height, grid_spacing):
            draw.line([(0, gy), (width, gy)], fill=(0, 212, 255, 15), width=1)
            
        # Floating particles
        for p in range(15):
            px = (p * 73 + i * (p % 3 + 1)) % width
            py = (p * 127 + i * 2) % height
            pr = (p % 4) + 2
            pcol = (0, 255, 136, 60) if p % 2 == 0 else (0, 212, 255, 60)
            draw.ellipse([px-pr, py-pr, px+pr, py+pr], fill=pcol)
            
        # Central Glassmorphism Card
        card_w, card_h = 920, 750
        card_x1 = (width - card_w) / 2
        card_y1 = (height - card_h) / 2 - 50
        card_x2 = card_x1 + card_w
        card_y2 = card_y1 + card_h
        
        # Glow border
        glow_offset = math.sin(i * 0.1) * 8
        draw.rounded_rectangle(
            [card_x1 - 6, card_y1 - 6, card_x2 + 6, card_y2 + 6],
            radius=40,
            fill=(0, 212, 255, 25)
        )
        
        # Main card body
        draw.rounded_rectangle(
            [card_x1, card_y1, card_x2, card_y2],
            radius=32,
            fill=(10, 15, 46, 240),
            outline=(0, 212, 255),
            width=3
        )
        
        # Badge
        bw, bh = 220, 46
        bx = width / 2 - bw / 2
        by = card_y1 + 45
        draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=23, fill=(0, 255, 136, 40), outline=(0, 255, 136), width=2)
        draw.text((width / 2, by + bh / 2), badge_text, fill="#00FF88", font=font_badge, anchor="mm")
        
        # Titles inside card
        cx = width / 2
        ty = by + 90
        draw.text((cx, ty), l1, fill="#00D4FF", font=font_title, anchor="mt")
        draw.text((cx, ty + 75), l2, fill="#FFD43B", font=font_title, anchor="mt")
        
        # Subtitle description
        draw.text((cx, ty + 160), sub_text, fill="#A0AEC0", font=font_sub, anchor="mt")
        
        # Simulated Code Terminal Box inside card
        term_x1 = card_x1 + 60
        term_y1 = ty + 230
        term_x2 = card_x2 - 60
        term_y2 = card_y2 - 60
        
        draw.rounded_rectangle([term_x1, term_y1, term_x2, term_y2], radius=16, fill=(2, 6, 23, 250), outline=(0, 212, 255, 100), width=1)
        
        # Terminal header dots
        draw.ellipse([term_x1 + 20, term_y1 + 16, term_x1 + 32, term_y1 + 28], fill="#FF4444")
        draw.ellipse([term_x1 + 40, term_y1 + 16, term_x1 + 52, term_y1 + 28], fill="#FFD43B")
        draw.ellipse([term_x1 + 60, term_y1 + 16, term_x1 + 72, term_y1 + 28], fill="#00FF88")
        draw.text((term_x1 + 95, term_y1 + 22), "terminal ~ s.ai --bash", fill="#64748B", font=font_code, anchor="lm")
        
        # Terminal lines changing based on scene
        code_lines = [
            "> Initializing S.A.I neural core...",
            "> Compiling syntax trees & algorithms...",
            "> Debugging memory leaks & exceptions...",
            f"> Frame rendered successfully at {t:.1f}s",
            "> Status: Production ready [OK] 🚀"
        ]
        
        for idx, cline in enumerate(code_lines):
            c_color = "#00FF88" if idx == len(code_lines) - 1 else "#00D4FF" if idx % 2 == 0 else "#FFD43B"
            draw.text((term_x1 + 25, term_y1 + 65 + (idx * 30)), cline, fill=c_color, font=font_code)
            
        # Progress bar at bottom of screen
        pw = width * 0.85
        px = (width - pw) / 2
        py = height - 80
        draw.rounded_rectangle([px, py, px + pw, py + 10], radius=5, fill=(20, 30, 70))
        cur_pw = pw * (i / total_frames)
        draw.rounded_rectangle([px, py, px + cur_pw, py + 10], radius=5, fill="#00FF88")
        
        # Save frame
        frame_path = os.path.join(frames_dir, f"frame_{i:04d}.jpg")
        image.save(frame_path, quality=92)
        
        if i % 150 == 0:
            print(f"[*] Рендер: {int(t)}с / 35с ({i}/{total_frames})")
            
    print("[+] Все кадры успешно созданы. Компиляция видео через FFmpeg...")
    video_output = "programming_promo.mp4"
    
    cmd = f"ffmpeg -y -framerate {fps} -i {frames_dir}/frame_%04d.jpg -c:v libx264 -pix_fmt yuv420p -b:v 4M {video_output}"
    exit_code = os.system(cmd)
    
    if exit_code == 0:
        print(f"\n[+] ВИДЕО УСПЕШНО СОЗДАНО: {video_output} 🎉")
        os.system("mkdir -p /storage/emulated/0/DCIM/Camera/ /sdcard/Download/")
        os.system(f"cp {video_output} /storage/emulated/0/DCIM/Camera/sai_programming.mp4")
        os.system(f"cp {video_output} /sdcard/Download/sai_programming.mp4")
        os.system("am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///storage/emulated/0/DCIM/Camera/sai_programming.mp4")
        print("[+] Видео сохранено в Галерею (/storage/emulated/0/DCIM/Camera/) и Загрузки (/sdcard/Download/)!")
    else:
        print("[-] Ошибка при компиляции видео через FFmpeg.")

if __name__ == "__main__":
    generate_video()
