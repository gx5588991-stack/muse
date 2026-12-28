import os, time, json, threading, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from collections import deque

START = time.time()
COUNT = 0
LAST_REQ = None
HISTORY = deque(maxlen=1440)  # ~24h at 1/min
LATEST = {"price": None, "ts": None, "error": None}

def poll():
    while True:
        try:
            req = urllib.request.Request(
                "https://api.gateio.ws/api/v4/spot/tickers?currency_pair=BTC_USDT",
                headers={"User-Agent": "wally-probe/1.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read())
            price = float(data[0]["last"])
            ts = int(time.time())
            LATEST.update(price=price, ts=ts, error=None)
            HISTORY.append({"ts": ts, "price": price})
        except Exception as e:
            LATEST.update(error=str(e)[:200])
        time.sleep(60)

threading.Thread(target=poll, daemon=True).start()

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        global COUNT, LAST_REQ
        now = time.time()
        gap = None if LAST_REQ is None else round(now - LAST_REQ, 1)
        LAST_REQ = now
        COUNT += 1
        if self.path.startswith("/history"):
            payload = {"points": list(HISTORY)[-120:]}
        else:
            payload = {
                "service": "wally-probe",
                "started_at_epoch": int(START),
                "uptime_seconds": int(now - START),
                "requests": COUNT,
                "gap_since_last_request_seconds": gap,
                "btc_usdt": LATEST,
                "history_points": len(HISTORY),
                "now_epoch": int(now),
            }
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

port = int(os.environ.get("PORT", "8080"))
HTTPServer(("0.0.0.0", port), H).serve_forever()
