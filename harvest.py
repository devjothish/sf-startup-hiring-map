"""Find which Bay Area YC companies have a live public ATS job board.

YC's `hiring` flag is self-reported and stale. An ATS board that returns
open postings is the ground truth. This probes Greenhouse/Lever/Ashby for
each company slug and keeps what actually answers.
"""
import json, re, sys, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).parent / "data"
YC_HIRING = "https://yc-oss.github.io/api/companies/hiring.json"

BAY_AREA = re.compile(
    r"San Francisco|Palo Alto|Mountain View|Oakland|Berkeley|San Mateo|"
    r"Menlo Park|Sunnyvale|Redwood City|Santa Clara|San Jose|Bay Area",
    re.I,
)

ATS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{t}/jobs",
    "lever": "https://api.lever.co/v0/postings/{t}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{t}",
}


def get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "sf-hiring-map/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def count_jobs(ats, payload):
    """Each ATS shapes its response differently; all we want is a count."""
    if ats == "lever":
        return len(payload) if isinstance(payload, list) else 0
    return len(payload.get("jobs", []))


def probe(company):
    """Try every ATS x token-variant for one company. First live board wins."""
    slug = company["slug"]
    tokens = dict.fromkeys([slug, slug.replace("-", "")])  # yc slugs dash, ats tokens often don't
    for token in tokens:
        for ats, tmpl in ATS.items():
            try:
                payload = get(tmpl.format(t=token))
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
                continue
            n = count_jobs(ats, payload)
            if n:
                return {
                    "slug": slug,
                    "name": company["name"],
                    "ats": ats,
                    "token": token,
                    "url": tmpl.format(t=token),
                    "open_jobs": n,
                    "yc_locations": company.get("all_locations"),
                    "team_size": company.get("team_size"),
                    "batch": company.get("batch"),
                    "one_liner": company.get("one_liner"),
                }
    return None


def main():
    DATA.mkdir(exist_ok=True)
    cache = DATA / "yc-hiring.json"
    if not cache.exists():
        print("fetching YC hiring list...", file=sys.stderr)
        cache.write_text(json.dumps(get(YC_HIRING, timeout=120)))
    companies = json.loads(cache.read_text())

    bay = [c for c in companies if BAY_AREA.search(c.get("all_locations") or "")]
    print(f"probing {len(bay)} Bay Area companies across {len(ATS)} ATS...", file=sys.stderr)

    with ThreadPoolExecutor(max_workers=16) as pool:
        boards = [b for b in pool.map(probe, bay) if b]

    boards.sort(key=lambda b: -b["open_jobs"])
    (DATA / "boards.json").write_text(json.dumps(boards, indent=1))

    jobs = sum(b["open_jobs"] for b in boards)
    print(f"{len(boards)}/{len(bay)} live boards ({len(boards)/len(bay):.0%}), {jobs} open postings", file=sys.stderr)
    for ats in ATS:
        print(f"  {ats}: {sum(1 for b in boards if b['ats'] == ats)}", file=sys.stderr)


if __name__ == "__main__":
    main()
