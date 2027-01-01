python3 -B - <<'PY'
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from scripts import observation_pilot as pilot, verify_external as external

fields = {"absent": (), "identity": ("Identity",), "repeated": ("identity", "gzip"),
          "reverse": ("gzip", "identity"), "same": ("identity", "identity"),
          "combined": ("identity, gzip",), "empty": ("",)}
class Wire(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_GET(self):
        self.send_response(200)
        for i, value in enumerate(fields[self.path[1:]]):
            self.send_header("Content-Encoding" if not i else "content-encoding", value)
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(b"{}")
mismatches = 0
with ThreadingHTTPServer(("127.0.0.1", 0), Wire) as server:
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        for label in fields:
            url = f"http://127.0.0.1:{server.server_port}/{label}"
            for name, read, exception in (
                ("pilot", lambda: pilot._fetch(url, 2).body, pilot.TransportError),
                ("external", lambda: external.fetch_json(url, "fixture")[0], external.VerificationError),
            ):
                try:
                    assert read() == b"{}"
                except exception as exc:
                    assert "content encoding" in str(exc)
                    print(label, name, "rejected", str(exc))
                    accepted = False
                else:
                    print(label, name, "accepted")
                    accepted = True
                mismatches += accepted != (label in ("absent", "identity"))
    finally:
        server.shutdown()
        worker.join()
print("unexpected outcomes:", mismatches)
raise SystemExit(int(mismatches != 0))
PY
