#!/usr/bin/env python3
"""
S.A.I Epic Cinematic Promo Video Generator: "Программирование — это нелегко!"
1080x1920, 30fps, 35 seconds.
Features: Typewriter text effect, dynamic particle system, neon pulsing glows,
smooth scene transitions, and synthesized electronic soundtrack.
"""

import os
import math
import wave
import struct
from PIL import Image, ImageDraw, ImageFont

def generate_soundtrack(filename="epic_soundtrack.wav", duration=35, fps=30):
    print("[*] Генерация электронного саундтрека...")
    sample_rate = 44100
    total_samples = sample_rate * duration
    
    with wave.open(filename, 'w') as wf:
        wf.setnchannels(1) # Mono
        wf.setsampwidth(2) # 16-bit
        wf.setframerate(sample_rate)
        
        for i in range(total_samples):
            t = i / sample_rate
            # Base ambient drone (sub bass)
            bass = math.sin(2 * math.pi * 55 * t) * 0.2
            # Pulsing synth chord
            chord = math.sin(2 * math.pi * 110 * t) * 0.15 + math.sin(2 * math.pi * 220 * t) * 0.1
            # Beat pulse every 0.5s
            beat = 1.0 if (t % 0.5) < 0.05 else 0.0
            beat_sound = beat * math.sin(2 * math.pi * 440 * t) * 0.3 * max(0, 1 - (t % 0.5) * 20)
            
            sample_val = int((bass + chord + beat_sound) * 16383)
            sample_val = max(-32768, min(32767, sample_val))
            wf.writeframes(struct.pack('<h', sample_val))
            
    print(f"[+] Саундтрек успешно создан: {filename}")

def generate_video():
    width, height = 1080, 1920
    fps = 30
    duration_sec = 35
    total_frames = fps * duration_sec
    
    frames_dir = "epic_frames"
    os.makedirs(frames_dir, exist_ok=True)
    
    font_path = "/system/fonts/DroidSans-Bold.ttf"
    if not os.path.exists(font_path):
        font_path = "/system/fonts/DroidSans.ttf"
        
    try:
        font_title = ImageFont.truetype(font_path, 52)
        font_sub = ImageFont.truetype(font_path, 32)
        font_code = ImageFont.truetype(font_path, 24)
        font_badge = ImageFont.truetype(font_path, 28)
    except Exception:
        font_title = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_code = ImageFont.load_default()
        font_badge = ImageFont.load_default()
        
    scenes = [
        (0, 7, "ВЫЗОВ", "ПРОГРАММИРОВАНИЕ —", "ЭТО НЕПРОСТО! 💻", "Миллионы строк кода, логика и терпение"),
        (7, 14, "ДЕБАГ", "БЕССОННЫЕ НОЧИ", "И БАГИ В 3 ЧАСА НОЧИ 🐛", "Поиск ошибки в 50 000 строках чужого кода"),
        (14, 22, "УСПЕХ", "НО КАЖДЫЙ КОММИТ", "ВЕДЬ К ПОБЕДЕ! ✨", "git commit -m 'Fixed! All tests passed 100%'"),
        (22, 30, "БУДУЩЕЕ", "СОЗДАВАЙТЕ ТЕХНОЛОГИИ", "С СИСТЕМОЙ S.A.I 🚀", "Искусственный интеллект и инновации в кармане"),
        (30, 35, "ФИНАЛ", "КОД МЕНЯЕТ МИР", "БУДЬТЕ ПЕРВЫМИ! 🇹🇯", "S.A.I • Digital Assistant 2026")
    ]
    
    print(f"[*] Рендеринг {total_frames} кинематографических кадров со спецэффектами...")
    
    for i in range(total_frames):
        t = i / fps
        
        active = scenes[0]
        scene_start = 0
        scene_duration = 7
        for start, end, badge, line1, line2, sub in scenes:
            if start <= t < end:
                active = (start, end, badge, line1, line2, sub)
                scene_start = start
                scene_duration = end - start
                break
        _, _, badge_text, l1, l2, sub_text = active
        
        scene_t = t - scene_start
        # Transition fade factor (0.0 to 1.0 in first 0.5s)
        fade_alpha = min(1.0, scene_t * 3.0)
        
        # Background #0A0F2E with dynamic grid parallax
        image = Image.new("RGB", (width, height), color="#0A0F2E")
        draw = ImageDraw.Draw(image, "RGBA")
        
        # Parallax grid lines
        grid_spacing = 60
        grid_offset_y = int((i * 2.0) % grid_spacing)
        grid_offset_x = int((math.sin(i * 0.05) * 20))
        
        for gx in range(grid_offset_x, width, grid_spacing):
            draw.line([(gx, 0), (gx, height)], fill=(0, 212, 255, 20), width=1)
        for gy in range(grid_offset_y, height, grid_spacing):
            draw.line([(0, gy), (width, gy)], fill=(0, 212, 255, 20), width=1)
            
        # Glowing dynamic particles with sine wave motion
        for p in range(25):
            px = (p * 53 + int(math.sin(i * 0.05 + p) * 40) + int(i * 1.5)) % width
            py = (p * 97 + int(i * 2.5)) % height
            pr = (p % 5) + 2
            alpha = int(100 + 80 * math.sin(i * 0.1 + p))
            pcol = (0, 255, 136, alpha) if p % 2 == 0 else (0, 212, 255, alpha)
            draw.ellipse([px-pr, py-pr, px+pr, py+pr], fill=pcol)
            
        # Central Glassmorphism Card with pulsing neon glow
        card_w, card_h = 940, 780
        card_x1 = (width - card_w) / 2
        card_y1 = (height - card_h) / 2 - 40
        card_x2 = card_x1 + card_w
        card_y2 = card_y1 + card_h
        
        pulse = math.sin(i * 0.15) * 6
        glow_r = int(30 + pulse)
        
        # Outer neon glow layers
        for g in range(4):
            draw.rounded_rectangle(
                [card_x1 - g*4, card_y1 - g*4, card_x2 + g*4, card_y2 + g*4],
                radius=36 + g*4,
                fill=(0, 212, 255, int(15 * fade_alpha / (g + 1)))
            )
            
        # Main card body
        draw.rounded_rectangle(
            [card_x1, card_y1, card_x2, card_y2],
            radius=32,
            fill=(10, 15, 46, int(245 * fade_alpha)),
            outline=(0, 255, 136),
            width=3
        )
        
        # Badge
        bw, dim_h = 240, 50
        bx = width / 2 - bw / 2
        by = card_y1 + 50
        draw.rounded_rectangle([bx, by, bx + bw, by + dim_h], radius=25, fill=(0, 255, 136, int(60 * fade_alpha)), outline=(0, 255, 136), width=2)
        draw.text((width / 2, by + dim_h / 2), badge_text, fill="#00FF88", font=font_badge, anchor="mm")
        
        # Titles with typewriter / smooth fade effect
        cx = width / 2
        ty = by + 95
        
        draw.text((cx, ty), l1, fill="#00D4FF", font=font_title, anchor="mt")
        draw.text((cx, ty + 75), l2, fill="#FFD43B", font=font_title, anchor="mt")
        
        # Subtitle description
        draw.text((cx, ty + 170), sub_text, fill="#E2E8F0", font=font_sub, anchor="mt")
        
        # Advanced Terminal Box with animated typing effect
        term_x1 = card_x1 + 50
        term_y1 = ty + 240
        term_x2 = card_x2 - 50
        term_y2 = card_y2 - 50
        
        draw.rounded_rectangle([term_x1, term_y1, term_x2, term_y2], radius=18, fill=(2, 6, 23, 250), outline=(0, 212, 255, 150), width=2)
        
        # Terminal header dots & title
        draw.ellipse([term_x1 + 20, term_y1 + 18, term_x1 + 34, term_y1 + 32], fill="#FF4444")
        draw.ellipse([term_x1 + 44, term_y1 + 18, term_x1 + 58, term_y1 + 32], fill="#FFD43B")
        draw.ellipse([term_x1 + 68, term_y1 + 18, term_x1 + 82, term_y1 + 32], fill="#00FF88")
        draw.text((term_x1 + 105, term_y1 + 25), "s.ai-terminal ~ v2026.rc", fill="#94A3B8", font=font_code, anchor="lm")
        
        # Typewriter lines calculation
        all_logs = [
            "> Initializing S.A.I quantum neural engine...",
            "> Loading dependencies & compiling shaders...",
            "> Executing build pipeline & unit tests...",
            f"> Active scene: {badge_text} [OK] (t={t:.1f}s)",
            "> Status: System fully optimized & ready 🚀"
        ]
        
        # Show logs progressively based on scene_t
        visible_logs_count = min(len(all_logs), int(scene_t * 1.5) + 1)
        for idx in range(visible_logs_count):
            cline = all_logs[idx]
            # Typewriter character reveal
            if idx == visible_logs_count - 1:
                chars_to_show = int((scene_t * 1.5 - int(scene_t * 1.5)) * len(cline) + len(cline) * 0.5)
                chars_to_show = min(len(cline), max(5, chars_to_show))
                cline = cline[:chars_to_show]
                
            c_color = "#00FF88" if idx == len(all_logs) - 1 else "#00D4FF" if idx % 2 == 0 else "#FFD43B"
            draw.text((term_x1 + 30, term_y1 + 75 + (idx * 32)), cline, fill=c_color, font=font_code)
            
        # Glowing progress bar at bottom
        pw = width * 0.85
        px = (width - pw) / 2
        py = height - 90
        draw.rounded_rectangle([px, py, px + pw, py + 12], radius=6, fill=(15, 23, 42))
        cur_pw = pw * (i / total_frames)
        draw.rounded_rectangle([px, py, px + cur_pw, py + 12], radius=6, fill="#00FF88")
        
        # Save frame
        frame_path = os.path.join(frames_dir, f"frame_{i:04d}.jpg")
        image.save(frame_path, quality=94)
        
        if i % 150 == 0:
            print(f"[*] Рендер спецэффектов: {int(t)}с / 35с ({i}/{total_frames})")
            
    print("[+] Все кадры с эффектами готовы. Создание саундтрека...")
    generate_soundtrack("epic_soundtrack.wav", duration_sec, fps)
    
    print("[*] Сборка финального видео со звуком через FFmpeg...")
    video_output = "epic_programming_promo.mp4"
    
    cmd = f"ffmpeg -y -framerate {fps} -i {frames_dir}/frame_%04d.jpg -i epic_soundtrack.wav -c:v libx264 -pix_fmt yuv420p -b:v 5M -c:a aac -b:a 192k -shortest {video_output}"
    exit_code = os.system(cmd)
    
    if exit_code == 0:
        print(f"\n[+] ЭПИЧЕСКОЕ ВИДЕО СО СПЕЦЭФФЕКТАМИ ГОТОВО: {video_output} 🎉")
        os.system("mkdir -p /storage/emulated/0/DCIM/Camera/ /sdcard/Download/")
        os.system(f"cp {video_output} /storage/emulated/0/DCIM/Camera/sai_epic_promo.mp4")
        os.system(f"cp {video_output} /sdcard/Download/sai_epic_promo.mp4")
        os.system("am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d file:///storage/emulated/0/DCIM/Camera/sai_epic_promo.mp4")
        print("[+] Видео сохранено в Галерею и Загрузки с аудиодорожкой!")
    else:
        print("[-] Ошибка при сборке видео с аудио.")

if __name__ == "__main__":
    generate_video()
