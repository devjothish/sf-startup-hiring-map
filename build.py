"""Merge postings and coordinates for every hub into one self-contained page."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path

from hubs import HUBS

ROOT = Path(__file__).parent
DATA, SITE = ROOT / "data", ROOT / "site"


def pack(hub, geo):
    jobs = json.loads((DATA / f"jobs-{hub}.json").read_text())
    by_company = {}
    for j in jobs:
        by_company.setdefault(j["company"], []).append(j)

    placed, unplaced = [], []
    for name, roles in sorted(by_company.items(), key=lambda kv: -len(kv[1])):
        first = roles[0]
        entry = {
            "n": name,
            "d": first.get("one_liner") or "",
            "b": first.get("batch") or "",
            "t": first.get("team_size"),
            "src": first.get("source", "yc"),
            "j": [{"t": r["title"], "u": r["url"], "l": r["location"],
                   "p": (r.get("posted") or "")[:10], "r": bool(r.get("remote"))}
                  for r in sorted(roles, key=lambda r: r.get("posted") or "", reverse=True)],
        }
        g = geo.get(f"{hub}:{name}") or {}
        if g.get("status") == "ok":
            entry.update(lat=g["lat"], lng=g["lng"], a=g.get("address", ""),
                         gen=bool(g.get("generic_office")))
            placed.append(entry)
        else:
            unplaced.append(entry)

    cfg = HUBS[hub]
    return {
        "key": hub, "name": cfg["name"], "short": cfg["short"], "blurb": cfg["blurb"],
        "center": list(cfg["center"]),
        "companies": placed, "unplaced": unplaced,
        "totals": {"roles": len(jobs), "companies": len(by_company), "placed": len(placed),
                   "remote": sum(1 for j in jobs if j.get("remote"))},
    }


def main():
    geo_path = DATA / "geocoded.json"
    geo = json.loads(geo_path.read_text()) if geo_path.exists() else {}

    payload = {
        "hubs": [pack(h, geo) for h in HUBS],
        "built": datetime.now(timezone.utc).strftime("%b %d, %Y"),
    }

    SITE.mkdir(exist_ok=True)
    html = (ROOT / "template.html").read_text().replace("__DATA__", json.dumps(payload, separators=(",", ":")))
    (SITE / "index.html").write_text(html)

    print(f"site/index.html  {(SITE / 'index.html').stat().st_size / 1024:.0f}KB", file=sys.stderr)
    for h in payload["hubs"]:
        t = h["totals"]
        print(f"  {h['key']}: {t['roles']} roles, {t['companies']} companies, "
              f"{t['placed']} mapped, {t['remote']} remote", file=sys.stderr)


if __name__ == "__main__":
    main()
