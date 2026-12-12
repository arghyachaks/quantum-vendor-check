"""Weekly freshness check for Quantum Vendor Atlas.

Visits every source and product link in atlas/data.py, records which are reachable,
stamps the time of the check and the next scheduled check, then rebuilds the site.
Run by .github/workflows/atlas-check.yml on the 1st of every month; can also be run by hand:

    python atlas/check.py
"""
import json, sys, socket, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from data import TOOLS, MARKET, TIMELINE, RESOURCES, REGULATIONS  # noqa: E402

UA = "Mozilla/5.0 (compatible; QuantumVendorAtlas-linkcheck/1.0; +https://github.com/arghyachaks/quantum-vendor-check)"
SCHEDULE_DAY, SCHEDULE_HOUR, SCHEDULE_MINUTE = 1, 3, 30   # 1st of the month 03:30 UTC = 09:00 IST, matches the workflow cron


def probe(url):
    """Return (state, code). state is ok, blocked (site refuses robots but exists) or broken."""
    last = None
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, "Accept": "text/html,*/*"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return "ok", r.status
        except urllib.error.HTTPError as e:
            last = e.code
            if e.code in (405, 501) and method == "HEAD":
                continue
            if e.code in (401, 403, 406, 429, 999) or 500 <= e.code < 600:   # robot-shy or temporarily unavailable, not confirmed broken
                return "blocked", e.code
            if method == "HEAD":
                continue
            return "broken", e.code
        except (socket.timeout, TimeoutError) as e:
            last = type(e).__name__
            if method == "HEAD":
                continue
            return "blocked", "timeout"   # slow or robot-shy site: not confirmed broken
        except (urllib.error.URLError, ConnectionError, OSError) as e:
            last = type(e).__name__
            if isinstance(getattr(e, "reason", None), (socket.timeout, TimeoutError)):
                if method == "HEAD":
                    continue
                return "blocked", "timeout"
            if method == "HEAD":
                continue
            return "broken", str(last)
    return "broken", last


def next_run(now):
    cand = now.replace(day=SCHEDULE_DAY, hour=SCHEDULE_HOUR, minute=SCHEDULE_MINUTE, second=0, microsecond=0)
    if cand <= now + timedelta(minutes=5):
        y, m = (now.year + 1, 1) if now.month == 12 else (now.year, now.month + 1)
        cand = cand.replace(year=y, month=m)
    return cand


def main():
    urls = {}
    for t in TOOLS:
        for u in t["sources"] + ([t["website"]] if t["website"] else []):
            urls.setdefault(u, set()).add(t["id"])
    for u in [m[3] for m in MARKET] + [x[2] for x in TIMELINE] + [r[2] for r in RESOURCES] + [g[5] for g in REGULATIONS]:
        urls.setdefault(u, set())
    with ThreadPoolExecutor(8) as pool:
        results = dict(zip(urls, pool.map(probe, urls)))

    now = datetime.now(timezone.utc).replace(microsecond=0)
    broken = {u: r for u, r in results.items() if r[0] == "broken"}
    per_tool = {}
    for u, (state, code) in results.items():
        for tid in urls[u]:
            per_tool.setdefault(tid, []).append({"url": u, "state": state, "code": code})
    status = {
        "last_checked": now.isoformat(),
        "next_check": next_run(now).isoformat(),
        "schedule": "1st of every month, 09:00 IST (03:30 UTC)",
        "links_total": len(results),
        "links_ok": sum(r[0] == "ok" for r in results.values()),
        "links_blocked": sum(r[0] == "blocked" for r in results.values()),
        "links_broken": len(broken),
        "broken": [{"url": u, "code": c, "tools": sorted(urls[u])} for u, (_, c) in sorted(broken.items())],
        "tools_with_broken_links": sorted({tid for u in broken for tid in urls[u]}),
    }
    (HERE / "status.json").write_text(json.dumps(status, indent=1), encoding="utf-8")
    print(f"{status['links_ok']} ok, {status['links_blocked']} not checkable by robots (blocked or slow), {status['links_broken']} broken")
    for b in status["broken"]:
        print("  BROKEN", b["code"], b["url"], b["tools"])

    import build  # noqa: F401  (rebuilds the page and README with the new status)
    import report  # noqa: F401  (rebuilds the PDF report)


if __name__ == "__main__":
    main()
