# Hiring Map

Startups hiring in San Francisco and Atlanta, on a map, pulled live from their own job boards.

A job board sorts by relevance, recency, or salary, never by how far the office is from the last one you looked at.
This puts 3,169 open roles across 273 companies on a map you can pan, so you can work a neighborhood instead of a search query.

Roles come from the companies' own applicant tracking systems, so one disappears from the map when it disappears from their careers page.

| Hub | Companies | Open roles | Remote |
|---|---|---|---|
| SF Bay Area | 241 | 2,951 | 1,188 |
| Atlanta | 32 | 218 | 126 |

## How it works

```
seed lists  ->  probe 3 ATS  ->  pull postings  ->  split by hub  ->  geocode  ->  one HTML file
1,534 cos       433 boards       8,176 roles       SF / Atlanta      Places
                (28% hit)                                           + match guards
```

Four scripts, run in order:

| Script | Does | Output |
|---|---|---|
| `harvest.py` | Probes every seed company against Greenhouse, Lever and Ashby, keeps the boards that answer | `data/boards.json` |
| `fetch_jobs.py` | Pulls every posting, flattens three ATS shapes into one record, splits by hub | `data/jobs-<hub>.json` |
| `geocode.py` | Resolves each company to an office coordinate, cached | `data/geocoded.json` |
| `build.py` | Merges postings and coordinates into the page | `site/index.html` |

```bash
export GOOGLE_MAPS_API_KEY=...        # Places API (New) must be enabled
python3 harvest.py && python3 fetch_jobs.py && python3 geocode.py && python3 build.py
python3 -m http.server 8000 --directory site
```

A full refresh takes about four minutes. Only `geocode.py` needs a key, and it only queries companies it has not seen before, so repeat runs cost nothing.

Everything runs on the Python standard library, and the output is one HTML file, so there is nothing to install and nothing to build.

## Three things that turned out to be harder than the map

**Nobody publishes their address.** Every ATS returns city-level locations, and most of them are the literal string "San Francisco". Geocoding that puts a thousand pins on one coordinate, which is a dot, not a map. Offices have to be resolved separately, by company name.

**Name matching is where geocoders quietly lie.** A free geocoder returned a hair salon for Zip, "Frenzy Faire" for Faire, and a street named Apollo for Apollo.io, each with no signal that anything was wrong. Character similarity causes this: `zip` really is a substring of `zipzaphair`.

So `geocode.py` compares identity *words* instead, and rejects a result when the listing names something the company does not:

```
Zip        vs "Zip Zap Hair"           -> extra words {zap, hair}  -> reject
Faire      vs "Frenzy Faire"           -> extra word  {frenzy}     -> reject
Scale AI   vs "Scale AI Headquarters"  -> filler only              -> accept
Stripe     vs "Stripe San Francisco"   -> city words are filler    -> accept
```

Results are also bounds-checked against the hub's box, and coworking addresses get flagged in the popup rather than silently presented as a real office. A missing pin beats a confidently wrong one.

**Atlanta does not post its address at all.** This one only showed up when Atlanta went in. Filtering roles by location string worked in the Bay Area and quietly deleted the Atlanta startup scene: Calendly, Salesloft and Roadie are all Atlanta companies, and every one of their open roles reads "Remote - US".

So hub membership follows the company, not the posting. A remote role counts for the hub when the company is based there, which is what `hubs.hq_in()` decides. That is also why the map encodes it: a filled bullet means the company hires on-site, a hollow ring means it hires remote. Switch to Atlanta and the map is mostly rings.

The tradeoff is that `hq_in()` has to trust `seeds/atlanta-tech.txt`, so a wrong line in that file silently imports another city's remote roles. Ten entries came out for exactly that reason, listed in the file's own header. This is the weakest joint in the project.

## Adding a hub

Add an entry to `HUBS` in `hubs.py` with its cities, a bounding box, and a map center. If the local scene is not on Y Combinator, add a seed file next to `seeds/atlanta-tech.txt` and list it under `seeds`.

That second part is not optional for most cities. YC covers the Bay Area well and almost nowhere else:

```
San Francisco  806        Boston      14
New York       243        Seattle     14
London          61        Atlanta     11
Los Angeles     41        Chicago      5
Austin          21        Denver       5
```

Eleven companies is not a map. The 32 Atlanta companies here exist because 15 of them come from a hand-kept list, and that list is the part that needs maintaining.

## Known limits

- **28% board coverage.** Most misses are companies whose ATS token does not match their slug. Reading the board URL off each company's careers page would push this past 50%.
- **Workday is missing.** Larger Atlanta employers like Equifax, NCR and Global Payments hire through Workday, which is not one of the three boards read here. Atlanta is undercounted more than SF as a result.
- **One pin per company.** Companies with several offices in a hub collapse to whichever city their postings name most.
- **The Atlanta seed list is hand-kept.** It is accurate as of the last edit and has no mechanism to stay that way.

Run the guards' tests with `python3 test_geocode.py`.
