"""Load test of the DEPLOYED site's live-chain route (run only after deployment, ideally during NSE hours 09:15-15:30 IST Mon-Fri).
    python3 scripts/exp_load_test.py https://<site-url> [clients=30] [rounds=3]
Fires `clients` simultaneous GET /api/price?chain=NIFTY&r=0.0532 requests, `rounds` times 10 s apart, and reports status codes, latency (median, p95, max), whether every client got the same chain
(edge cache shared by all visitors), and the age of the data.  Writes results/load_test/<timestamp>.json.  Read-only: it only reads the public route.  PASS = every request 200 with a non-empty chain and p95 < 5 s."""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

base = sys.argv[1].rstrip("/"); clients = int(sys.argv[2]) if len(sys.argv) > 2 else 30; rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 3
url = f"{base}/api/price?chain=NIFTY&r=0.0532"

def hit(_):
    t = time.time()
    try:
        with urlopen(Request(url, headers={"User-Agent": "dh-load-test"}), timeout=20) as r:
            body = r.read(); code = r.status
        d = json.loads(body); n = len(d.get("chain", d.get("rows", []))) if isinstance(d, dict) else 0
        return {"code": code, "s": time.time() - t, "n": n, "sig": hash(body[:2000]), "asof": d.get("asof") or d.get("time") if isinstance(d, dict) else None}
    except Exception as e:
        return {"code": getattr(e, "code", 0), "s": time.time() - t, "n": 0, "sig": None, "err": str(e)[:100]}

out = []
for k in range(rounds):
    with ThreadPoolExecutor(clients) as ex:
        res = list(ex.map(hit, range(clients)))
    lat = sorted(r["s"] for r in res)
    row = {"round": k + 1, "ok": sum(r["code"] == 200 and r["n"] > 0 for r in res), "clients": clients, "codes": sorted({r["code"] for r in res}),
           "median_s": lat[len(lat) // 2], "p95_s": lat[int(0.95 * (len(lat) - 1))], "max_s": lat[-1], "same_chain_for_all": len({r["sig"] for r in res if r["sig"]}) == 1,
           "errors": [r.get("err") for r in res if r.get("err")][:3]}
    out.append(row); print(row, flush=True)
    if k < rounds - 1: time.sleep(10)
passed = all(r["ok"] == r["clients"] and r["p95_s"] < 5 for r in out)
p = Path(__file__).resolve().parents[1] / "results" / "load_test" / (time.strftime("%Y%m%d-%H%M%S") + ".json")
p.write_text(json.dumps({"url": url, "clients": clients, "rounds": out, "pass": passed}, indent=1)); print("PASS" if passed else "FAIL", p)
