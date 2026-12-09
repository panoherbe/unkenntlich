# Minimaler OpenAI-kompatibler Endpunkt: gibt zurück, was beim Modell ankommt (nur für den Test).
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        teile = []
        for m in body.get("messages", []):
            c = m.get("content")
            teile.append(c if isinstance(c, str) else json.dumps(c, ensure_ascii=False))
        antwort = {"id": "x", "object": "chat.completion", "created": 0, "model": body.get("model"),
                   "choices": [{"index": 0, "finish_reason": "stop",
                                "message": {"role": "assistant", "content": "ANGEKOMMEN: " + " | ".join(teile)}}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
        out = json.dumps(antwort).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)

HTTPServer(("0.0.0.0", 9000), H).serve_forever()
