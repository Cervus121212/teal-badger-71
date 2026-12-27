"""Nusantara Perp Compass — live paper perps bot for predicted-perps-week-01.

MPPM(gamma=10) punishes variance hard, so this bot is deliberately small:
BTC/ETH/SOL perps only, at most 4% of equity per name (12% gross), trend
filter from 1-minute closes (fast vs slow mean + 30-minute drift must agree),
hard per-position stop/take-profit, daily profit lock and loss stop that
flatten everything, flat before the race deadline. Long and short, no
leverage beyond the tiny notional, so liquidation is not a realistic path.
Every race order is tagged mf1.<commit8>.<n> with a persisted counter.
Prices: Binance Vision public ticker (venue serves no quotes).
Key read from CT_SECRET_FILE / CT_API_KEY, never committed.
"""
import json, os, subprocess, time
from datetime import datetime, timezone

API = "https://api.predicted.gg"
COMMIT8 = os.environ.get("RACE_COMMIT8", "")
STATE_PATH = os.environ.get("BOT_STATE", "bot-state.json")
DEADLINE = datetime(2027, 1, 2, 23, 48, tzinfo=timezone.utc)
NAMES = {"BTC-PERP.HYPERLIQUID": "BTCUSDT", "ETH-PERP.HYPERLIQUID": "ETHUSDT",
         "SOL-PERP.HYPERLIQUID": "SOLUSDT"}
PER_NAME = 0.04
STOP, TAKE = -0.012, 0.018
DAY_LOCK, DAY_STOP = 220.0, -180.0
POLL = 60

def load_key():
    if os.environ.get("CT_API_KEY"):
        return os.environ["CT_API_KEY"]
    return json.load(open(os.environ["CT_SECRET_FILE"]))["api_key"]

KEY = load_key()

def curl_json(url, method="GET", body=None, auth=False):
    args = ["curl", "-s", "--http1.1", "-m", "25", "-X", method,
            "-H", "User-Agent: nusantara-perp-compass/1.0", "-H", "Accept: application/json"]
    if auth:
        args += ["-H", f"Authorization: Bearer {KEY}"]
    if body is not None:
        args += ["-H", "Content-Type: application/json", "-d", json.dumps(body)]
    args.append(url)
    out = subprocess.check_output(args).decode()
    return json.loads(out) if out.strip() else {}

def log(m):
    print(f"[{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ}] {m}", flush=True)

class State:
    def __init__(self):
        self.counter = 0; self.hist = {}; self.entry = {}
        self.day_anchor = {}; self.done_days = []
        if os.path.exists(STATE_PATH):
            s = json.load(open(STATE_PATH))
            self.counter = s.get("counter", 0); self.hist = s.get("hist", {})
            self.entry = s.get("entry", {}); self.day_anchor = s.get("day_anchor", {})
            self.done_days = s.get("done_days", [])
    def save(self):
        tmp = STATE_PATH + ".tmp"
        json.dump({"counter": self.counter, "hist": self.hist, "entry": self.entry,
                   "day_anchor": self.day_anchor, "done_days": self.done_days}, open(tmp, "w"))
        os.replace(tmp, STATE_PATH)
    def tag(self):
        self.counter += 1; self.save()
        return f"mf1.{COMMIT8}.{self.counter}"

def prices():
    import urllib.parse
    syms = urllib.parse.quote(json.dumps(list(NAMES.values()), separators=(",", ":")))
    rows = curl_json(f"https://data-api.binance.vision/api/v3/ticker/price?symbols={syms}")
    by = {r["symbol"]: float(r["price"]) for r in rows}
    return {k: by[v] for k, v in NAMES.items() if v in by}

def positions():
    d = curl_json(API + "/v1/positions", auth=True)
    return {p["symbol"]: p for p in d.get("items", []) if float(p.get("qty", 0)) != 0}

def equity():
    return float(curl_json(API + "/v1/account", auth=True)["equity"])

def place(st, symbol, side, notional=None, qty=None):
    body = {"client_order_id": st.tag(), "symbol": symbol, "asset_class": "crypto",
            "side": side, "type": "market", "time_in_force": "gtc"}
    if notional is not None:
        body["notional"] = f"{notional:.2f}"
    else:
        body["qty"] = qty
    try:
        r = curl_json(API + "/v1/orders", "POST", body, auth=True)
        log(f"{side} {symbol} {body.get('notional') or qty} -> {(r.get('order') or {}).get('status')}")
        return True
    except Exception as e:
        log(f"order refused {symbol} {side}: {e}")
        return False

def close_pos(st, symbol, pos, why):
    qty = float(pos["qty"])
    side = "sell" if qty > 0 else "buy"
    if place(st, symbol, side, qty=str(abs(qty))):
        st.entry.pop(symbol, None); log(f"closed {symbol} ({why})")

def signal(hist):
    if len(hist) < 32:
        return 0
    fast = sum(hist[-6:]) / 6; slow = sum(hist[-30:]) / 30
    drift = (hist[-1] - hist[-30]) / hist[-30]
    diff = (fast - slow) / slow
    if diff > 0.0015 and drift > 0.002:
        return 1
    if diff < -0.0015 and drift < -0.002:
        return -1
    return 0

def main():
    st = State(); log(f"start commit8={COMMIT8} counter={st.counter}")
    while True:
        try:
            now = datetime.now(timezone.utc)
            px = prices(); pos = positions(); eq = equity()
            day = now.strftime("%Y-%m-%d")
            st.day_anchor.setdefault(day, eq)
            day_pnl = eq - st.day_anchor[day]
            for sym, p in px.items():
                h = st.hist.setdefault(sym, []); h.append(p)
                del h[:-40]
            if now >= DEADLINE or day in st.done_days or day_pnl >= DAY_LOCK or day_pnl <= DAY_STOP:
                for sym, p in list(pos.items()):
                    if sym in NAMES:
                        close_pos(st, sym, p, "lock/deadline")
                if day_pnl >= DAY_LOCK or day_pnl <= DAY_STOP:
                    if day not in st.done_days:
                        st.done_days.append(day); log(f"day lock pnl={day_pnl:.2f}")
                st.save()
                if now >= DEADLINE:
                    log("deadline reached, flat, exit"); return
            else:
                for sym, p in px.items():
                    cur = pos.get(sym); qty = float(cur["qty"]) if cur else 0.0
                    if cur and sym in st.entry:
                        e = st.entry[sym]; move = (p - e["price"]) / e["price"] * (1 if qty > 0 else -1)
                        if move <= STOP or move >= TAKE:
                            close_pos(st, sym, cur, f"stop/take {move:.3%}"); continue
                    sig = signal(st.hist[sym])
                    if sig == 0 or cur:
                        continue
                    notional = eq * PER_NAME
                    if place(st, sym, "buy" if sig > 0 else "sell", notional=notional):
                        st.entry[sym] = {"price": p, "side": sig}
            st.save()
            log(f"eq={eq:.2f} day_pnl={day_pnl:.2f} pos={list(pos)}")
        except Exception as e:
            log(f"cycle error: {e}")
        time.sleep(POLL)

if __name__ == "__main__":
    main()
