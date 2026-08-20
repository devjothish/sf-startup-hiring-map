"""Pull every posting from the live boards and normalize the three ATS shapes into one record."""
import json, re, sys, urllib.request, urllib.error
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).parent / "data"

BAY_AREA = re.compile(
    r"San Francisco|SF Bay|Bay Area|Palo Alto|Mountain View|Oakland|Berkeley|"
    r"San Mateo|Menlo Park|Sunnyvale|Redwood City|Santa Clara|San Jose|Cupertino|"
    r"Foster City|South San Francisco|Emeryville|Burlingame|Belmont, CA|Alameda",
    re.I,
)


def get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "sf-hiring-map/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def iso(value):
    """Each ATS stamps dates differently: epoch ms, or some ISO variant."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat()
    return str(value)


def normalize(board, raw):
    ats = board["ats"]
    if ats == "greenhouse":
        loc = (raw.get("location") or {}).get("name") or ""
        return dict(title=raw.get("title"), location=loc, url=raw.get("absolute_url"),
                    posted=iso(raw.get("first_published") or raw.get("updated_at")), remote=None)
    if ats == "lever":
        loc = (raw.get("categories") or {}).get("location") or ""
        extra = (raw.get("categories") or {}).get("allLocations") or []
        return dict(title=raw.get("text"), location=", ".join([loc, *extra]).strip(", "),
                    url=raw.get("hostedUrl"), posted=iso(raw.get("createdAt")),
                    remote=(raw.get("workplaceType") == "remote" or None))
    loc = raw.get("location") or ""
    extra = [s.get("location", "") for s in (raw.get("secondaryLocations") or []) if isinstance(s, dict)]
    return dict(title=raw.get("title"), location=", ".join([loc, *filter(None, extra)]).strip(", "),
                url=raw.get("jobUrl"), posted=iso(raw.get("publishedAt")), remote=raw.get("isRemote"))


def pull(board):
    try:
        payload = get(board["url"])
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as e:
        print(f"  skip {board['slug']}: {e}", file=sys.stderr)
        return []
    raws = payload if isinstance(payload, list) else payload.get("jobs", [])
    out = []
    for raw in raws:
        job = normalize(board, raw)
        if not job["title"] or not job["url"]:
            continue
        job.update(company=board["name"], slug=board["slug"], ats=board["ats"],
                   batch=board.get("batch"), team_size=board.get("team_size"),
                   one_liner=board.get("one_liner"))
        out.append(job)
    return out


def main():
    boards = json.loads((DATA / "boards.json").read_text())
    print(f"pulling {len(boards)} boards...", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=12) as pool:
        jobs = [j for batch in pool.map(pull, boards) for j in batch]

    (DATA / "jobs-all.json").write_text(json.dumps(jobs, indent=1))
    bay = [j for j in jobs if BAY_AREA.search(j["location"])]
    (DATA / "jobs-bay.json").write_text(json.dumps(bay, indent=1))

    print(f"{len(jobs)} postings total, {len(bay)} in the Bay Area", file=sys.stderr)
    print(f"across {len({j['slug'] for j in bay})} companies", file=sys.stderr)


if __name__ == "__main__":
    main()
