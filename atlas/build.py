import json, sys, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from data import TOOLS, AISLES, SURFACES, MARKET, TIMELINE, RESOURCES, REGULATIONS, AI_NOTICE, VERIFIED
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ids = [t["id"] for t in TOOLS]; assert len(ids) == len(set(ids)), "duplicate id"
for t in TOOLS:
    assert t["aisle"] in AISLES, t["id"]
    assert set(t["surfaces"]) <= {k for k, _ in SURFACES}, t["id"]
products = [t for t in TOOLS if t["kind"] != "service"]
stats = {
 "total": len(TOOLS), "products": len(products),
 "open_source": sum(t["kind"] == "open-source" for t in TOOLS),
 "commercial": sum(t["kind"] == "commercial" for t in TOOLS),
 "services": sum(t["kind"] == "service" for t in TOOLS),
 "cbom_yes": sum(t["cbom"] in ("yes", "import") for t in products),
 "vendors": len({t["vendor"].split(" (")[0] for t in TOOLS}),
 "by_aisle": {k: sum(t["aisle"] == k for t in TOOLS) for k in AISLES},
 "by_surface": {k: sum(t["surfaces"].get(k) == "yes" for t in products) for k, _ in SURFACES},
 "multi_surface": sum(sum(v == "yes" for v in t["surfaces"].values()) >= 4 for t in products),
}
status_file = HERE / "status.json"
status = json.loads(status_file.read_text(encoding="utf-8")) if status_file.exists() else None
out = {"verified": VERIFIED, "status": status, "aisles": {k: {"name": a, "desc": d} for k, (a, d) in AISLES.items()},
       "surfaces": [{"id": k, "name": n} for k, n in SURFACES], "tools": TOOLS, "stats": stats,
       "market": [dict(value=a, text=b, source=c, url=d) for a, b, c, d in MARKET],
       "timeline": [dict(when=a, text=b, url=c) for a, b, c in TIMELINE],
       "resources": [dict(name=a, text=b, url=c) for a, b, c in RESOURCES],
       "regulations": [dict(region=a, body=b, title=c, what=d, dates=e, url=f) for a, b, c, d, e, f in REGULATIONS],
       "ai_notice": AI_NOTICE}
(ROOT / "docs/atlas/tools.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
# embed the data in the page so it never depends on a second request
page = ROOT / "docs/atlas/index.html"
html = page.read_text(encoding="utf-8")
a, b = '<script id="atlas-data" type="application/json">', '</script>'
i = html.index(a) + len(a); j = html.index(b, i)
html = html[:i] + json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + html[j:]
page.write_text(html, encoding="utf-8")

def fmt(iso):
    from datetime import datetime, timedelta, timezone
    d = datetime.fromisoformat(iso).astimezone(timezone(timedelta(hours=5, minutes=30)))
    return d.strftime("%a %d %b %Y, %H:%M IST")

# ---------------- README
mark = {"yes": "✅", "partial": "◐"}
cb = {"yes": "✅", "import": "Import", "partial": "◐", "no": "—", "unknown": "?"}
L = []
w = L.append
w("# Quantum Vendor Atlas\n")
w("**Every tool that finds where cryptography is used, in one place.** Part of [Quantum Vendor Check](../README.md), the one-stop place for post-quantum vendor readiness. A neutral, sourced map of the products, open-source tools and services for building a cryptographic inventory: the first step of every post-quantum migration.\n")
w(f"🌐 **[Browse the interactive atlas](https://arghyachaks.github.io/quantum-vendor-check/atlas/)** · {stats['total']} entries · {stats['open_source']} open source · {stats['commercial']} commercial · {stats['services']} services · last verified {VERIFIED}\n")
if status:
    w(f"🔄 **Scanned automatically every month.** Last scan: **{fmt(status['last_checked'])}** · next scan: **{fmt(status['next_check'])}** · {status['links_ok'] + status['links_blocked']} of {status['links_total']} source links reachable" + (f" · {status['links_broken']} need review" if status['links_broken'] else "") + "\n")
else:
    w("🔄 **Scanned automatically on the 1st of every month.** The first automatic scan is pending.\n")
w(f"> 🤖 **{AI_NOTICE}**\n")
w("📄 **[Download the PDF report](https://arghyachaks.github.io/quantum-vendor-check/atlas/quantum-vendor-atlas-report.pdf)**\n")
w("⭐ **[Star the repository](https://github.com/arghyachaks/quantum-vendor-check)** to follow updates.\n")
w("> Why it matters: NIST deprecates RSA and ECC after 2030, and every regulator's first step is the same: know where your cryptography is. This atlas helps you pick the right tools for the job.\n")
w("## At a glance\n")
w("| | |\n|---|---|")
w(f"| Entries | **{stats['total']}** ({stats['products']} products, {stats['services']} services) |")
w(f"| Open source | **{stats['open_source']}** |")
w(f"| Products that produce or ingest a CBOM | **{stats['cbom_yes']} of {stats['products']}** |")
w(f"| Products covering 4+ places where crypto lives | **{stats['multi_surface']}** |")
for k,(a,_) in AISLES.items():
    w(f"| {a} | {stats['by_aisle'][k]} |")
w("")
w("### What the market says\n")
for m in MARKET:
    w(f"- **{m[0]}** {m[1]}. *[{m[2]}]({m[3]})*")
w("")
w("## The aisles\n")
hdr = "| Product | Vendor | " + " | ".join(n for _, n in SURFACES) + " | CBOM | Licence |"
sep = "|---|---|" + "---|" * len(SURFACES) + "---|---|"
for k, (a, d) in AISLES.items():
    rows = [t for t in TOOLS if t["aisle"] == k]
    w(f"### {a} ({len(rows)})\n\n{d}\n")
    w(hdr); w(sep)
    for t in sorted(rows, key=lambda x: x["name"].lower()):
        link = t["website"] or t["sources"][0]
        name = f"[{t['name']}]({link})" + (" ⭐" if t["own"] else "")
        cells = " | ".join(mark.get(t["surfaces"].get(s, ""), "") for s, _ in SURFACES)
        w(f"| {name} | {t['vendor']} | {cells} | {cb[t['cbom']]} | {t['licence']} |")
    w("")
w("✅ stated capability · ◐ partial or limited · CBOM: ✅ produces, Import = ingests, ? = not stated · ⭐ built by the maintainer of this repository\n")
w("## Market timeline\n")
for t in TIMELINE:
    w(f"- **{t[0]}**: [{t[1]}]({t[2]})")
w("\n## Regulations and deadlines\n")
w("| Region | Body | Guidance | What it means | Key dates |\n|---|---|---|---|---|")
for g in REGULATIONS:
    w(f"| {g[0]} | {g[1]} | [{g[2]}]({g[5]}) | {g[3]} | {g[4]} |")
w("\n## Standards and guidance\n")
for r in RESOURCES:
    w(f"- [{r[0]}]({r[2]}): {r[1]}")
w("\n## How to choose\n")
w("- **Start where your cryptography lives.** Code scanners see what developers shipped; network tools see what is negotiated; endpoint tools see what runs; certificate and key tools see your PKI and vaults. Most organisations need two or three.")
w("- **Insist on a CBOM.** A CycloneDX CBOM lets you combine tools and avoid lock-in.")
w("- **Try open source first** (CBOMkit, pqcscan, pqaudit) to size the problem before buying a platform.\n")
w("## Freshness\n")
w("A [GitHub Action](../.github/workflows/atlas-check.yml) runs [`atlas/check.py`](check.py) on the 1st of every month at 09:00 IST. It visits every source and product link, records which still work, stamps the date of the check and the next one, and republishes the site. Entries whose links break are flagged for review. New products are added by pull request and reviewed by hand.\n")
w("## Method and disclaimer\n")
w("Every entry is summarised from public sources linked in [`docs/atlas/tools.json`](../docs/atlas/tools.json): vendor pages and press releases, NIST material, and independent overviews. Capabilities are **as claimed**, not tested by the maintainer. Blank cells mean *not stated*, not *absent*. No vendor paid to be listed and no listing is an endorsement. Quantum Vendor Check, from the same repository, is marked ⭐.\n")
w("**Spotted an error or missing tool?** [Open an issue](https://github.com/arghyachaks/quantum-vendor-check/issues/new?title=Atlas:%20) or a pull request; see [CONTRIBUTING.md](CONTRIBUTING.md). Vendors are welcome to correct their own entries with a public source.\n")
w("## Licence\n")
w("Data and text: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Code: [Apache 2.0](../LICENSE). Maintained by [Arghya Chakraborty](https://www.linkedin.com/in/arghya-chakraborty-a8022680/).")
(HERE / "README.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print(json.dumps(stats, indent=1))
