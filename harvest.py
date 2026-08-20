"""Find every seed company that has a live public ATS job board.

Hub-independent on purpose: a board is probed once and then any hub can filter
its postings. YC's `hiring` flag is self-reported and stale, so a board that
answers with open postings is the ground truth.
"""
import json, sys, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from hubs import HUBS, extra_seeds

DATA = Path(__file__).parent / "data"
YC_HIRING = "https://yc-oss.github.io/api/companies/hiring.json"

ATS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{t}/jobs",
    "lever": "https://api.lever.co/v0/postings/{t}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{t}",
}

NET_ERRORS = (urllib.error.HTTPError, urllib.error.URLError, TimeoutError,
              json.JSONDecodeError, OSError)


def get(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "sf-hiring-map/0.2"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def jobs_of(ats, payload):
    if ats == "lever":
        return payload if isinstance(payload, list) else []
    return payload.get("jobs", []) if isinstance(payload, dict) else []


def display_name(ats, jobs, token):
    """Seed lists carry a token, not a name. The board usually knows its own."""
    for j in jobs[:5]:
        for key in ("company_name", "companyName", "organizationName"):
            if isinstance(j, dict) and j.get(key):
                return j[key]
    return token.replace("-", " ").title()


def probe(company):
    slug = company["slug"]
    for token in dict.fromkeys([slug, slug.replace("-", "")]):
        for ats, tmpl in ATS.items():
            try:
                payload = get(tmpl.format(t=token))
            except NET_ERRORS:
                continue
            jobs = jobs_of(ats, payload)
            if not jobs:
                continue
            return {
                "slug": slug,
                "name": company.get("name") or display_name(ats, jobs, token),
                "ats": ats, "token": token, "url": tmpl.format(t=token),
                "open_jobs": len(jobs),
                "source": company.get("source", "yc"),
                "yc_locations": company.get("all_locations"),
                "team_size": company.get("team_size"),
                "batch": company.get("batch"),
                "one_liner": company.get("one_liner"),
            }
    return None


def seed_companies():
    """YC's whole hiring list, plus each hub's hand-kept local seeds."""
    cache = DATA / "yc-hiring.json"
    if not cache.exists():
        print("fetching YC hiring list...", file=sys.stderr)
        DATA.mkdir(exist_ok=True)
        cache.write_text(json.dumps(get(YC_HIRING, timeout=120)))
    seeds = {c["slug"]: c for c in json.loads(cache.read_text())}
    for hub in HUBS:
        for seed in extra_seeds(hub):
            seeds.setdefault(seed["slug"], {**seed, "source": f"{hub}-seed"})
    return list(seeds.values())


def main():
    DATA.mkdir(exist_ok=True)
    seeds = seed_companies()
    print(f"probing {len(seeds)} companies across {len(ATS)} ATS...", file=sys.stderr)

    with ThreadPoolExecutor(max_workers=16) as pool:
        boards = [b for b in pool.map(probe, seeds) if b]

    boards.sort(key=lambda b: -b["open_jobs"])
    (DATA / "boards.json").write_text(json.dumps(boards, indent=1))

    print(f"{len(boards)}/{len(seeds)} live boards ({len(boards)/len(seeds):.0%}), "
          f"{sum(b['open_jobs'] for b in boards)} open postings", file=sys.stderr)
    for ats in ATS:
        print(f"  {ats}: {sum(1 for b in boards if b['ats'] == ats)}", file=sys.stderr)
    for src in sorted({b["source"] for b in boards}):
        print(f"  source {src}: {sum(1 for b in boards if b['source'] == src)}", file=sys.stderr)


if __name__ == "__main__":
    main()
