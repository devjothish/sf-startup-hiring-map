"""Merge postings + coordinates into a single self-contained site/index.html."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).parent
DATA, SITE = ROOT / "data", ROOT / "site"


def main():
    jobs = json.loads((DATA / "jobs-bay.json").read_text())
    geo_path = DATA / "geocoded.json"
    geo = json.loads(geo_path.read_text()) if geo_path.exists() else {}

    by_company = {}
    for j in jobs:
        by_company.setdefault(j["company"], []).append(j)

    companies, unplaced = [], []
    for name, roles in sorted(by_company.items(), key=lambda kv: -len(kv[1])):
        g = geo.get(name) or {}
        first = roles[0]
        entry = {
            "n": name,
            "d": first.get("one_liner") or "",
            "b": first.get("batch") or "",
            "t": first.get("team_size"),
            "j": [{"t": r["title"], "u": r["url"], "l": r["location"], "p": (r.get("posted") or "")[:10]}
                  for r in sorted(roles, key=lambda r: r.get("posted") or "", reverse=True)],
        }
        if g.get("status") == "ok":
            entry.update(lat=g["lat"], lng=g["lng"], a=g.get("address", ""),
                         gen=bool(g.get("generic_office")))
            companies.append(entry)
        else:
            unplaced.append(entry)

    payload = {
        "companies": companies,
        "unplaced": unplaced,
        "built": datetime.now(timezone.utc).strftime("%b %d, %Y"),
        "totals": {"roles": len(jobs), "companies": len(by_company), "placed": len(companies)},
    }

    SITE.mkdir(exist_ok=True)
    html = (ROOT / "template.html").read_text().replace("__DATA__", json.dumps(payload, separators=(",", ":")))
    (SITE / "index.html").write_text(html)

    kb = (SITE / "index.html").stat().st_size / 1024
    print(f"site/index.html  {kb:.0f}KB", file=sys.stderr)
    print(f"{len(companies)} companies mapped, {len(unplaced)} without coordinates", file=sys.stderr)
    if unplaced:
        print(f"  unplaced roles: {sum(len(c['j']) for c in unplaced)}", file=sys.stderr)


if __name__ == "__main__":
    main()
