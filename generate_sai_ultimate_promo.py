#!/usr/bin/env python3
"""
S.A.I Ultimate Cinematic Promo Video Generator
1080x1920, 30fps, 35 seconds, 9:16 Vertical Video.
Style: Dark blue background #0A0F2E with grid & particles, Cyan #00D4FF, Green #00FF88, Yellow #FFD43B.
"""

import os
import math
import subprocess
from PIL import Image, ImageDraw, ImageFont

def generate_video():
    width, height = 1080, 1920
    fps = 30
    duration_sec = 35
    total_frames = fps * duration_sec
    
    frames_dir = "sai_ultimate_frames"
    os.makedirs(frames_dir, exist_ok=True)
    
    font_path = "/system/fonts/DroidSans-Bold.ttf"
    if not os.path.exists(font_path):
        font_path = "/system/fonts/DroidSans.ttf"
        
    try:
        font_title = ImageFont.truetype(font_path, 56)
        font_sub = ImageFont.truetype(font_path, 34)
        font_desc = ImageFont.truetype(font_path, 26)
        font_badge = ImageFont.truetype(font_path, 30)
    except Exception:
        font_title = ImageFont.load_default()
        font_sub = ImageFont.load_default()
        font_desc = ImageFont.load_default()
        font_badge = ImageFont.load_default()
        
    scenes = [
        (0, 7, "S.A.I • 2026", "ЗЕҲНИ СУНЪӢ ВА ИНҚИЛОБ", "Ояндаи рақамии Тоҷикистон 🇹🇯", "Технологияҳои пешрафта дар ҳар як соҳа"),
        (7, 14, "АВТОМАТИКА", "PYTHON & AI ENGINE", "Суръат, дақиқӣ ва қудрати ҳисоббарорӣ 🚀", "Миллионҳо амалиёт дар як сония"),
        (14, 22, "ИННОВАЦИЯ", "ИНТЕЛЛЕКТУАЛӢ ВА ХУДСОЗ", "Код ва зеҳн ояндаро месозанд 💻", "Аз ғоя то татбиқи амалӣ"),
        (22, 30, "АБЗОРҲО", "АЙТИИ МИЛЛӢ", "Барои мутахассисони пешсаф ✨", "Инновацияҳо бидуни маҳдудият"),
        (30, 35, "ФИНАЛ", "КОД МЕНЯЕТ МИР", "БУДЬТЕ ПЕРВЫМИ! 🇹🇯", "S.A.I • Digital Assistant 2026")
    ]
    
    print(f"[*] Рендери {total_frames} кадрҳои видеоии S.A.I (35 сония)...")
    
    for i in range(total_frames):
        t = i / fps
        
        active = scenes[0]
        scene_start = 0
        scene_duration = 7
        for start, end, badge, line1, line2, desc in scenes:
            if start <= t < end:
                active = (start, end, badge, line1, line2, desc)
                scene_start = start
                scene_duration = end - start
                break
        _, _, badge_text, l1, l2, desc_text = active
        scene_t = t - scene_start
        
        # Background #0A0F2E
        image = Image.new("RGB", (width, height), color="#0A0F2E")
        draw = ImageDraw.Draw(image, "RGBA")
        
        # Animated grid
        grid_spacing = 60
        grid_offset = int((i * 1.5) % grid_spacing)
        for gx in range(0, width, grid_spacing):
            draw.line([(gx, 0), (gx, height)], fill=(0, 212, 255, 18), width=1)
        for gy in range(grid_offset, height, grid_spacing):
            draw.line([(0, gy), (width, gy)], fill=(0, 212, 255, 18), width=1)
            
        # Glowing particles
        for p in range(20):
            px = (p * 71 + i * (p % 3 + 2)) % width
            py = (p * 113 + i * 3) % height
            pr = (p % 5) + 2
            pcol = (0, 255, 136, 80) if p % 2 == 0 else (0, 212, 255, 80)
            draw.ellipse([px-pr, py-pr, px+pr, py+pr], fill=pcol)
            
        # Central Glassmorphism Card with pulse
        card_w, card_h = 920, 800
        card_x1 = (width - card_w) / 2
        card_y1 = (height - card_h) / 2 - 40
        card_x2 = card_x1 + card_w
        card_y2 = card_y1 + card_h
        
        pulse = math.sin(i * 0.1) * 6
        draw.rounded_rectangle(
            [card_x1 - 8, card_y1 - 8, card_x2 + 8, card_y2 + 8],
            radius=44,
            fill=(0, 212, 255, 30 + int(pulse * 2))
        )
        
        draw.rounded_rectangle(
            [card_x1, card_y1, card_x2, card_y2],
            radius=36,
            fill=(10, 15, 46, 245),
            outline=(0, 212, 255),
            width=3
        )
        
        # Badge
        badge_w, badge_h = 320, 60
        badge_x1 = (width - badge_w) / 2
        badge_y1 = card_y1 + 50
        draw.rounded_rectangle(
            [badge_x1, badge_y1, badge_x1 + badge_w, badge_y1 + badge_h],
            radius=30,
            fill=(0, 255, 136, 40),
            outline=(0, 255, 136),
            width=2
        )
        
        # Draw Badge Text
        try:
            bbox = font_badge.getbbox(badge_text)
            bw = bbox[2] - bbox[0]
            bh = bbox[3] - bbox[1]
            draw.text((badge_x1 + (badge_w - bw)/2, badge_y1 + (badge_h - bh)/2 - 4), badge_text, fill="#00FF88", font=font_badge)
        except Exception:
            draw.text((badge_x1 + 40, badge_y1 + 15), badge_text, fill="#00FF88", font=font_badge)
            
        # Title lines
        try:
            # Line 1 (Cyan)
            bbox1 = font_title.getbbox(l1)
            w1 = bbox1[2] - bbox1[0]
            draw.text(((width - w1)/2, card_y1 + 160), l1, fill="#00D4FF", font=font_title)
            
            # Line 2 (Yellow)
            bbox2 = font_title.getbbox(l2)
            w2 = bbox2[2] - bbox2[0]
            draw.text(((width - w2)/2, card_y1 + 245), l2, fill="#FFD43B", font=font_title)
            
            # Description (Green / White)
            bbox3 = font_desc.getbbox(desc_text)
            w3 = bbox3[2] - bbox3[0]
            draw.text(((width - w3)/2, card_y1 + 380), desc_text, fill="#FFFFFF", font=font_desc)
        except Exception:
            draw.text((card_x1 + 60, card_y1 + 160), l1, fill="#00D4FF", font=font_title)
            draw.text((card_x1 + 60, card_y1 + 245), l2, fill="#FFD43B", font=font_title)
            draw.text((card_x1 + 60, card_y1 + 380), desc_text, fill="#FFFFFF", font=font_desc)
            
        # Terminal code block simulation inside card
        code_box_x1 = card_x1 + 60
        code_box_y1 = card_y1 + 480
        code_box_x2 = card_x2 - 60
        code_box_y2 = card_y2 - 60
        
        draw.rounded_rectangle(
            [code_box_x1, code_box_y1, code_box_x2, code_box_y2],
            radius=16,
            fill=(5, 8, 25, 250),
            outline=(0, 212, 255, 100),
            width=2
        )
        
        code_lines = [
            f"> S.A.I AI Engine v2.6.4 initialized...",
            f"> Loading neural network weights... [OK]",
            f"> Target: Tajikistan Digital Future 2026",
            f"> Status: Active (t={t:.1f}s, frame={i}/{total_frames})"
        ]
        
        cy = code_box_y1 + 25
        for cline in code_lines:
            draw.text((code_box_x1 + 25, cy), cline, fill="#00FF88", font=font_desc)
            cy += 40
            
        # Progress bar at bottom of video
        prog_w = width - 120
        prog_h = 8
        prog_x1 = 60
        prog_y1 = height - 100
        progress = i / total_frames
        
        draw.rounded_rectangle(
            [prog_x1, prog_y1, prog_x1 + prog_w, prog_y1 + prog_h],
            radius=4,
            fill=(255, 255, 255, 30)
        )
        draw.rounded_rectangle(
            [prog_x1, prog_y1, prog_x1 + int(prog_w * progress), prog_y1 + prog_h],
            radius=4,
            fill="#00D4FF"
        )
        
        frame_path = os.path.join(frames_dir, f"frame_{i:04d}.png")
        image.save(frame_path)
        if i % 100 == 0:
            print(f"[+] Кадр {i}/{total_frames} рендери شد...")
            
    print("[+] Рендери кадрҳо ба охир расид.")

if __name__ == "__main__":
    generate_video()
