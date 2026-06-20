"""Live demo: a real lost-update over real HTTP, forced out by the Lapse scheduler.

Run: python examples/http_lost_update.py
"""
from __future__ import annotations

import asyncio
import json
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from lapse.provoke.scheduler import Controller


class _State:
    def __init__(self):
        self.value = 100


def _make_server(state):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            body = json.dumps({"value": state.value}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            state.value = json.loads(self.rfile.read(n))["value"]
            self.send_response(204)
            self.end_headers()
    return HTTPServer(("127.0.0.1", 0), H)


def _branch(base, controller, amount):
    async def branch():
        await controller.yield_point()
        with urllib.request.urlopen(f"{base}/counter") as r:
            cur = json.loads(r.read())["value"]
        await controller.yield_point()
        req = urllib.request.Request(
            f"{base}/counter", data=json.dumps({"value": cur + amount}).encode(), method="POST"
        )
        urllib.request.urlopen(req).read()
    return branch


async def _run(schedule):
    state = _State()
    server = _make_server(state)
    base = f"http://127.0.0.1:{server.server_address[1]}"
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        c = Controller(seed=0, n_branches=2, schedule=schedule)
        await c.run([_branch(base, c, 10), _branch(base, c, 10)])
        with urllib.request.urlopen(f"{base}/counter") as r:
            return json.loads(r.read())["value"]
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=2)


def main() -> None:
    print(f"interleaved [0,1,0,1] -> {asyncio.run(_run([0, 1, 0, 1]))} (LOST UPDATE over real HTTP)")
    print(f"serial      [0,0,1,1] -> {asyncio.run(_run([0, 0, 1, 1]))} (correct)")


if __name__ == "__main__":
    main()
