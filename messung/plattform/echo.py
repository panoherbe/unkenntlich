# Minimaler OpenAI-kompatibler Endpunkt: gibt zurück, was beim Modell ankommt (nur für den Test).
import cgi, json
from http.server import BaseHTTPRequestHandler, HTTPServer

class H(BaseHTTPRequestHandler):
    def _antwort(self, daten):
        out = json.dumps(daten).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)

    def do_POST(self):
        if self.path.endswith("/images/edits"):
            form = cgi.FieldStorage(fp=self.rfile, headers=self.headers, environ={"REQUEST_METHOD": "POST"})
            return self._antwort({"created": 0, "data": [{"b64_json": "AA==", "revised_prompt": "ANGEKOMMEN: " + form.getvalue("prompt", "")}]})
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path.endswith("/images/generations"):
            return self._antwort({"created": 0, "data": [{"b64_json": "AA==", "revised_prompt": "ANGEKOMMEN: " + body.get("prompt", "")}]})
        teile = []
        for m in body.get("messages", []):
            c = m.get("content")
            teile.append(c if isinstance(c, str) else json.dumps(c, ensure_ascii=False))
        self._antwort({"id": "x", "object": "chat.completion", "created": 0, "model": body.get("model"),
                       "choices": [{"index": 0, "finish_reason": "stop",
                                    "message": {"role": "assistant", "content": "ANGEKOMMEN: " + " | ".join(teile)}}],
                       "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}})

HTTPServer(("0.0.0.0", 9000), H).serve_forever()
