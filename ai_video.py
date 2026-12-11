#!/usr/bin/env python3
"""
AI Video Generator CLI Tool
Пайвастшавӣ ба API-ҳои зеҳни сунъӣ барои тавлиди видео тавассути хатти фармон (CLI).
"""

import os
import sys
import time
import json
import urllib.request

def print_banner():
    print("=" * 60)
    print("       🎬 AI VIDEO GENERATOR CLI (Tajikistan Edition) 🎬")
    print("=" * 60)

def generate_video_replicate(prompt, api_token):
    """
    Тавлиди видео бо истифода аз Replicate API (Масалан, Stable Video Diffusion ё Luma).
    """
    print(f"\n[+] Ирсоли дархост ба AI бо матни: '{prompt}'...")
    
    # Replicate API endpoint for Stable Video Diffusion or similar models
    # Here we use Stable Video Diffusion as an example model reference
    url = "https://api.replicate.com/v1/predictions"
    
    # Model: stability-ai/stable-video-diffusion
    payload = {
        "version": "3f0457e4619daac51203dedb472816fd4ef51f3149ba9a929bc4dc9b1fc80f37",
        "input": {
            "prompt": prompt,
            "video_length": "14_frames_with_svd"
        }
    }
    
    headers = {
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
        "Prefer": "wait"
    }
    
    req_data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=req_data, headers=headers, method="POST")
    
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode('utf-8'))
            prediction_id = result.get("id")
            print(f"[+] Дархост қабул шуд. Рақами пайгирӣ: {prediction_id}")
            
            # Polling for completion
            get_url = f"https://api.replicate.com/v1/predictions/{prediction_id}"
            while True:
                time.sleep(3)
                poll_req = urllib.request.Request(get_url, headers={"Authorization": f"Bearer {api_token}"})
                with urllib.request.urlopen(poll_req) as poll_resp:
                    poll_result = json.loads(poll_resp.read().decode('utf-8'))
                    status = poll_result.get("status")
                    print(f"[*] Ҳолат: {status}...")
                    
                    if status == "succeeded":
                        output_url = poll_result.get("output")
                        print(f"\n[+] Видео бо муваффақият сохта шуд! Эскиз / Истинод: {output_url}")
                        return output_url
                    elif status == "failed":
                        print("[-] Хатогӣ: Тавлиди видео ноком шуд.")
                        return None
    except Exception as e:
        print(f"[-] Хатогӣ ҳангоми муошират бо API: {e}")
        return None

def main():
    print_banner()
    
    api_token = os.environ.get("REPLICATE_API_TOKEN")
    if not api_token:
        print("\n[!] Диққат: Калиди REPLICATE_API_TOKEN дар муҳити система (environment) ёфт нашуд.")
        api_token = input("Калиди API-и Replicate-и худро ворид кунед (ё Enter кунед баромадан): ").strip()
        if not api_token:
            print("Барои кор бо ин скрипт шумо бояд калиди API дошта бошед.")
            sys.exit(1)
            
    prompt = input("\nМатни тавсифи видеоро ворид кунед (Масалан: 'A cinematic drone shot of Dushanbe city at sunset'): ").strip()
    if not prompt:
        prompt = "A cinematic drone shot of Dushanbe city at sunset"
        
    generate_video_replicate(prompt, api_token)

if __name__ == "__main__":
    main()
