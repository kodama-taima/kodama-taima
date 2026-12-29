"""One-command demo server, standard library only.

Professional mode by default; Ugliest Sweater toggle is presentation
only and never touches state, incidents or the ledger (RF-13).
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .app import DemoApp
from .simulator import INJECTIONS

APP = DemoApp()

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>KodamaTaima</title><style>
body{font-family:system-ui;margin:2rem;background:#0e1512;color:#e8f2ec}
button{margin:.25rem;padding:.5rem 1rem;border-radius:.5rem;cursor:pointer}
pre{background:#16211b;padding:1rem;border-radius:.5rem;overflow:auto}
body.sweater{background:repeating-linear-gradient(45deg,#7a0c2e 0 40px,
#0c5a2e 40px 80px,#c9a227 80px 120px);color:#fff8e1}
body.sweater pre{background:rgba(0,0,0,.55)}
</style></head><body>
<h1>KodamaTaima</h1>
<p><em>The guardian spirit of the grow.</em> Demo data is 100% synthetic.</p>
<p id="member"></p>
<div id="inject"></div>
<button onclick="toggleMode()">Toggle Ugliest Sweater</button>
<button onclick="killSwitch()">Kill switch</button>
<pre id="out">Inject a deviation to run the full cycle.</pre>
<script>
let mode='professional';
async function call(path, body){
  const r=await fetch(path,{method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify(body||{})});
  const data=await r.json();
  document.getElementById('out').textContent=JSON.stringify(data,null,2);
  refreshMember(); return data;
}
async function refreshMember(){
  const r=await fetch('/api/member'); const d=await r.json();
  document.getElementById('member').textContent=d.status;
}
async function toggleMode(){
  mode = mode==='professional' ? 'sweater' : 'professional';
  document.body.className = mode==='sweater' ? 'sweater' : '';
  await call('/api/mode',{mode});
}
async function killSwitch(){ await call('/api/kill',{}); }
const box=document.getElementById('inject');
DEVIATIONS.forEach(code=>{
  const b=document.createElement('button'); b.textContent='Inject '+code;
  b.onclick=async()=>{
    const d=await call('/api/inject',{code});
    if(d.incident && d.incident.action){
      const a=document.createElement('button');
      a.textContent='Approve & verify incident '+d.incident.id;
      a.onclick=()=>call('/api/approve',{incident:d.incident.id});
      box.appendChild(a);
    }
  };
  box.appendChild(b);
});
refreshMember();
</script></body></html>""".replace("DEVIATIONS", json.dumps(list(INJECTIONS)))


class Handler(BaseHTTPRequestHandler):
    def _json(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/member":
            self._json({"status": APP.member_status("member-a")})
        elif self.path == "/api/board":
            self._json(APP.operator_board())
        elif self.path == "/healthz":
            self._json({"ok": True, "synthetic": True})
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        data = json.loads(self.rfile.read(length) or b"{}")
        try:
            if self.path == "/api/inject":
                self._json(APP.inject_deviation(data["code"]))
            elif self.path == "/api/approve":
                self._json(APP.approve_and_verify(int(data["incident"])))
            elif self.path == "/api/mode":
                self._json({"mode": APP.set_mode(data["mode"])})
            elif self.path == "/api/kill":
                APP.supervisor.activate_kill_switch(
                    "2026-12-28T18:00:00", "operator")
                self._json({"kill_switch": True})
            else:
                self._json({"error": "not found"}, 404)
        except Exception as exc:  # clear error, no execution on failure
            self._json({"error": str(exc)}, 400)

    def log_message(self, *args):  # keep demo logs clean, no secrets
        pass


def main() -> None:
    port = int(os.environ.get("PORT", "8080"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
