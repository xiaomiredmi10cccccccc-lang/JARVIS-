import urllib.request, os, sys

prompt = input("Матни видео чист? ") if len(sys.argv) == 1 else sys.argv[1]
encoded_prompt = prompt.replace(' ', '%20')
url = f"https://image.pollinations.ai/prompt/{encoded_prompt}"

print(f"[*] Дархост ба сомона: {url}")

req = urllib.request.Request(
    url,
    headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
)

try:
    with urllib.request.urlopen(req) as response, open("rasm.jpg", "wb") as f:
        f.write(response.read())
    print("[+] Аксе сохта шуд ва 'rasm.jpg' захира гардид.")
    
    os.system("ffmpeg -y -loop 1 -i rasm.jpg -t 5 -pix_fmt yuv420p video.mp4")
    print("ТАМОМ! video.mp4 бомуваффақият сохта шуд!")
except Exception as e:
    print(f"[-] Хатогӣ: {e}")
