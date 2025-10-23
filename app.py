
import os, time, datetime, requests, sys, traceback, json

BOT_TOKEN   = os.getenv("BOT_TOKEN", "").strip()
CHAT_ID     = os.getenv("CHAT_ID", "").strip()
MODE        = os.getenv("MODE", "RELAXED").upper()
POLL_SEC    = int(os.getenv("POLL_INTERVAL", "60"))
DEX_QUERY   = os.getenv("DEX_QUERY", "solana").strip()

RELAX_MIN_VOL   = float(os.getenv("RELAX_MIN_VOL",  "2000"))
RELAX_MIN_BUYS  = int(os.getenv("RELAX_MIN_BUYS",   "10"))
STRICT_MIN_VOL  = float(os.getenv("STRICT_MIN_VOL", "15000"))
STRICT_MIN_BUYS = int(os.getenv("STRICT_MIN_BUYS",  "40"))

CONFIG_PATH = os.getenv("CONFIG_PATH", "config_AI.json")

def load_config():
    global RELAX_MIN_VOL, RELAX_MIN_BUYS, STRICT_MIN_VOL, STRICT_MIN_BUYS
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        RELAX_MIN_VOL   = float(cfg.get("relaxed", {}).get("min_vol",   RELAX_MIN_VOL))
        RELAX_MIN_BUYS  = int(cfg.get("relaxed", {}).get("min_buys",   RELAX_MIN_BUYS))
        STRICT_MIN_VOL  = float(cfg.get("strict",  {}).get("min_vol",  STRICT_MIN_VOL))
        STRICT_MIN_BUYS = int(cfg.get("strict",  {}).get("min_buys",  STRICT_MIN_BUYS))
    except FileNotFoundError:
        pass
    except Exception as e:
        print("[config] error:", e, flush=True)

DEX_URL = None

def utc_now():
    return datetime.datetime.utcnow().strftime("[%H:%M:%S UTC]")

def log(*args):
    print(utc_now(), *args, flush=True)

def send_tg(text: str):
    if not BOT_TOKEN or not CHAT_ID:
        log("WARN: BOT_TOKEN/CHAT_ID missing; skip Telegram.")
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": CHAT_ID, "text": text},
            timeout=10,
        )
    except Exception as e:
        log("Telegram error:", e)

def get_pairs():
    try:
        import requests
        r = requests.get(DEX_URL, timeout=15)
        if r.status_code == 200:
            return r.json().get("pairs", []) or []
        log(f"API status: {r.status_code}")
    except Exception as e:
        log("API connection error:", e)
    return []

def pass_relaxed(p):
    try:
        base = p.get("baseToken", {}).get("symbol", "?")
        vol  = float(p.get("volume", {}).get("h24", 0))
        buys = int(p.get("txns", {}).get("h1", {}).get("buys", 0))
        if vol >= RELAX_MIN_VOL and buys >= RELAX_MIN_BUYS:
            return f"Token {base} | Vol {vol:,.1f}$ | Buys {buys}"
    except:
        pass

def pass_strict(p):
    try:
        base = p.get("baseToken", {}).get("symbol", "?")
        vol  = float(p.get("volume", {}).get("h24", 0))
        buys = int(p.get("txns", {}).get("h1", {}).get("buys", 0))
        if vol >= STRICT_MIN_VOL and buys >= STRICT_MIN_BUYS:
            return f"Token {base} | Vol {vol:,.1f}$ | Buys {buys}"
    except:
        pass

def main():
    global DEX_URL
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass

    load_config()
    DEX_URL = f"https://api.dexscreener.com/latest/dex/search?q={DEX_QUERY}"

    log("==========================================")
    log(f"RikiPulse AI — {MODE}  //  query={DEX_QUERY}")
    log(f"Poll: {POLL_SEC}s  |  Dex URL: {DEX_URL}")
    log("==========================================")

    send_tg(f"📊 RikiPulse AI — {MODE}\nMonitor activ & funcțional (Render).")

    seen = set()
    last_heartbeat = 0

    while True:
        try:
            pairs = get_pairs()
            for p in pairs:
                key = p.get("pairAddress") or p.get("url")
                if not key or key in seen:
                    continue

                msg = pass_strict(p) if MODE == "STRICT" else pass_relaxed(p)
                if msg:
                    log("ALERT:", msg)
                    send_tg("⚡ " + msg)
                    seen.add(key)

            if time.time() - last_heartbeat > 900:
                last_heartbeat = time.time()
                log("Heartbeat OK.")

            time.sleep(POLL_SEC)

        except Exception as e:
            log("CRITICAL:", e)
            log(traceback.format_exc())
            send_tg(f"⚠️ Eroare: {e}")
            time.sleep(10)

if __name__ == "__main__":
    main()
