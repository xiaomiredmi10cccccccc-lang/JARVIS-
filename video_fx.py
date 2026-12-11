#!/usr/bin/env python3
"""
Advanced Video FX Editor Tool using Python & FFmpeg
Илова кардани эффектҳо (Zoom, Fade, Рангҳо, Суръат) ба акс ё видео.
"""

import os
import sys

def print_banner():
    print("=" * 60)
    print("       🎬 ADVANCED VIDEO FX EDITOR (FFmpeg + Python) 🎬")
    print("=" * 60)

def apply_effect():
    print_banner()
    print("Файлҳои мавҷуд дар ҷузвдон:")
    files = [f for f in os.listdir('.') if f.endswith(('.jpg', '.png', '.mp4', '.avi', '.mov'))]
    for idx, f in enumerate(files, 1):
        print(f"{idx}. {f}")
        
    if not files:
        print("[-] Ягон акс ё видео дар ин ҷузвдон ёфт нашуд!")
        return
        
    choice = input("\nРақами файлро интихоб кунед: ").strip()
    try:
        file_idx = int(choice) - 1
        input_file = files[file_idx]
    except Exception:
        print("[-] Интихоби нодуруст.")
        return
        
    print("\nИнтихоби эффект:")
    print("1. Zoom In (Эффекти наздикшавии оҳиста)")
    print("2. Black & White (Сиёҳу сафед)")
    print("3. Fade In / Out (Пайдошавӣ ва нестшавии ҳамвор)")
    print("4. Slow Motion (Суръати паст / Оҳиста)")
    
    fx_choice = input("Рақами эффектро интихоб кунед (1-4): ").strip()
    output_file = f"fx_{input_file.rsplit('.', 1)[0]}.mp4"
    
    is_image = input_file.endswith(('.jpg', '.png'))
    
    cmd = ""
    if fx_choice == "1":
        if is_image:
            cmd = f"ffmpeg -y -loop 1 -i {input_file} -t 5 -c:v libx264 -vf 'zoompan=z=\'min(zoom+0.0015,1.5)\':d=125:s=1280x720' -pix_fmt yuv420p {output_file}"
        else:
            cmd = f"ffmpeg -y -i {input_file} -c:v libx264 -vf 'zoompan=z=\'min(zoom+0.0015,1.5)\':d=125' -pix_fmt yuv420p {output_file}"
    elif fx_choice == "2":
        cmd = f"ffmpeg -y -i {input_file} -c:v libx264 -vf 'hue=s=0' -c:a copy {output_file}"
    elif fx_choice == "3":
        cmd = f"ffmpeg -y -i {input_file} -c:v libx264 -vf 'fade=in:0:25,fade=out:75:25' -c:a copy {output_file}"
    elif fx_choice == "4":
        if is_image:
            print("[-] Slow motion танҳо барои видео кор мекунад.")
            return
        cmd = f"ffmpeg -y -i {input_file} -filter:v 'setpts=2.0*PTS' -filter:a 'atempo=0.5' {output_file}"
    else:
        print("[-] Эффекти нодуруст.")
        return
        
    print(f"\n[*] Иҷрои фармон бо FFmpeg...")
    print(f"Фармон: {cmd}")
    exit_code = os.system(cmd)
    
    if exit_code == 0:
        print(f"\n[+] ЭФФЕКТ БО МУВАФФҚИЯТ ИҶРО ШУД: {output_file} 🎉")
    else:
        print("[-] Хатогӣ ҳангоми иҷрои эффект.")

if __name__ == "__main__":
    apply_effect()
