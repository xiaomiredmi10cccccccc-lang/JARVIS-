import os, json, urllib.request

KEY = os.environ.get("OPENROUTER_API_KEY")
MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
history = [{"role":"system","content":"Ту ёрдамчии Сафархон ҳастӣ. Ҳамеша ба тоҷикӣ ҷавоб деҳ. Агар код хост, кӯтоҳ ва аниқ навишт. Дӯстона бош."}]

print("🤖 Чат оғоз шуд! Барои баромадан: exit навишт")
while True:
    q = input("\nТу: ")
    if q.lower() in ["exit","quit","баромад"]:
        print("Хайр! 👋")
        break
    history.append({"role":"user","content":q})
    data = json.dumps({"model":MODEL,"messages":history}).encode()
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=data, headers={"Authorization":f"Bearer {KEY}","Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            ans = json.load(r)["choices"][0]["message"]["content"]
            print("\nAI:", ans)
            history.append({"role":"assistant","content":ans})
    except Exception as e:
        print("Хато:", e)
