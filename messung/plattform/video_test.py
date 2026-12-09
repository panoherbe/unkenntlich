"""Messlauf „Video als Kontext“ gegen Open WebUI v0.13.5 auf 127.0.0.1:3300 (nur Test, Testkonto)."""
import json, secrets, subprocess, sys, time, urllib.request
from pathlib import Path

B = "http://127.0.0.1:3300"
HIER = Path(__file__).parent
ZUGANG = HIER / "testkonto.json"  # Testkonto nur für diese Instanz, nicht im Repo

def req(method, pfad, daten=None, token=None, roh=None, ctype="application/json"):
    h = {"Content-Type": ctype} if ctype else {}
    if token: h["Authorization"] = f"Bearer {token}"
    body = roh if roh is not None else (json.dumps(daten).encode() if daten is not None else None)
    r = urllib.request.Request(B + pfad, data=body, method=method, headers=h)
    with urllib.request.urlopen(r, timeout=900) as a:
        return json.loads(a.read() or b"null")

if ZUGANG.exists():
    z = json.loads(ZUGANG.read_text())
else:
    z = {"email": "test@plattform.localhost", "password": secrets.token_urlsafe(16), "name": "Test"}
    ZUGANG.write_text(json.dumps(z)); ZUGANG.chmod(0o600)
    req("POST", "/api/v1/auths/signup", z)
tok = req("POST", "/api/v1/auths/signin", {"email": z["email"], "password": z["password"]})["token"]

code = (HIER.parent.parent / "plattform" / "openwebui_video_kontext.py").read_text()
try:
    req("POST", "/api/v1/functions/create", {"id": "video_kontext", "name": "Video als Kontext", "content": code,
                                             "meta": {"description": "Unkenntlich: Video als Kontext"}}, tok)
except Exception as e:
    req("POST", "/api/v1/functions/id/video_kontext/update", {"id": "video_kontext", "name": "Video als Kontext",
        "content": code, "meta": {"description": "Unkenntlich: Video als Kontext"}}, tok)
f = req("GET", "/api/v1/functions/id/video_kontext", token=tok)
if not f.get("is_active"): req("POST", "/api/v1/functions/id/video_kontext/toggle", token=tok)
f = req("GET", "/api/v1/functions/id/video_kontext", token=tok)
if not f.get("is_global"): req("POST", "/api/v1/functions/id/video_kontext/toggle/global", token=tok)

video = HIER / "testvideo.mp4"
if not video.exists():
    folien = [("Haushalt 2027", "0x0b5866"), ("Bauantrag Nr. 4711", "0x8a3b12"), ("Sitzung am 14. Januar", "0x2e6b2e")]
    teile = []
    for i, (text, farbe) in enumerate(folien):
        teile.append(f"color=c={farbe}:s=1280x720:d=10,drawtext=text='{text}':fontcolor=white:fontsize=64:x=(w-text_w)/2:y=(h-text_h)/2[v{i}]")
    filt = ";".join(teile) + ";" + "".join(f"[v{i}]" for i in range(3)) + "concat=n=3:v=1:a=0[out]"
    subprocess.run(["docker", "exec", "owui-test", "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "nullsrc",
                    "-filter_complex", filt, "-map", "[out]", "-r", "25", "-pix_fmt", "yuv420p", "/tmp/testvideo.mp4"], check=True)
    subprocess.run(["docker", "cp", "owui-test:/tmp/testvideo.mp4", str(video)], check=True)

grenze = "----unkenntlich" + secrets.token_hex(8)
roh = (f"--{grenze}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"testvideo.mp4\"\r\n"
       f"Content-Type: video/mp4\r\n\r\n").encode() + video.read_bytes() + f"\r\n--{grenze}--\r\n".encode()
datei = req("POST", "/api/v1/files/?process=false", token=tok, roh=roh, ctype=f"multipart/form-data; boundary={grenze}")
print("Datei", datei["id"], datei.get("meta", {}).get("content_type"))

modell = sys.argv[1] if len(sys.argv) > 1 else "gemma4:12b"
t0 = time.time()
antwort = req("POST", "/api/chat/completions", {"model": modell, "stream": False,
    "messages": [{"role": "user", "content": "Welche Texte stehen nacheinander im Video? Antworte kurz mit Zeitangabe."}],
    "files": [{"type": "file", "id": datei["id"], "name": "testvideo.mp4"}]}, tok)
inhalt = antwort["choices"][0]["message"]["content"]
print(f"Modell {modell}, {time.time()-t0:.1f} s:\n{inhalt}")
(HIER / f"video-antwort-{modell.replace(':','_')}.json").write_text(
    json.dumps({"modell": modell, "dauer_s": round(time.time()-t0, 1), "antwort": inhalt}, ensure_ascii=False, indent=1))
