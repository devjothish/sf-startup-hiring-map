# SF Startup Hiring Map

Every Y Combinator company with an open Bay Area role, on one map.

A job board sorts by relevance, recency, or salary, never by how far the office is from the last one you looked at.
This puts 1,660 open roles across 174 SF-area startups on a map you can pan, so you can work a neighborhood instead of a search query.

Data comes from the companies' own applicant tracking systems, so a role disappears from the map when it disappears from their careers page.

## How it works

```
YC public directory  ->  probe 3 ATS  ->  pull postings  ->  geocode offices  ->  static map
   806 Bay Area           227 boards       1,660 Bay roles     Google Places      one HTML file
   companies              (28% hit)                            + match guards
```

Four scripts, run in order:

| Script | Does | Output |
|---|---|---|
| `harvest.py` | Probes each YC company slug against Greenhouse, Lever and Ashby, keeps the boards that answer | `data/boards.json` |
| `fetch_jobs.py` | Pulls every posting and flattens three different ATS shapes into one record | `data/jobs-bay.json` |
| `geocode.py` | Resolves each company to an office coordinate, cached | `data/geocoded.json` |
| `build.py` | Merges postings and coordinates into the page | `site/index.html` |

```bash
export GOOGLE_MAPS_API_KEY=...        # Places API (New) must be enabled
python3 harvest.py && python3 fetch_jobs.py && python3 geocode.py && python3 build.py
python3 -m http.server 8000 --directory site
```

A full refresh takes about two minutes. Only `geocode.py` needs a key, and it only queries companies it has not seen before, so repeat runs cost nothing.

Everything runs on the Python standard library, and the output is one HTML file, so there is nothing to install and nothing to build.

## Two things that turned out to be harder than the map

**Nobody publishes their address.** Every ATS returns city-level locations, and 80% of them are the literal string "San Francisco". Geocoding that puts 1,300 pins on one coordinate, which is a dot, not a map. Offices have to be resolved separately, by company name.

**Name matching is where geocoders quietly lie.** A free geocoder returned a hair salon for Zip, "Frenzy Faire" for Faire, and a street named Apollo for Apollo.io, each with no signal that anything was wrong. Character similarity causes this: `zip` really is a substring of `zipzaphair`.

So `geocode.py` compares identity *words* instead, and rejects a result when the listing names something the company does not:

```
Zip        vs "Zip Zap Hair"           -> extra words {zap, hair}  -> reject
Faire      vs "Frenzy Faire"           -> extra word  {frenzy}     -> reject
Scale AI   vs "Scale AI Headquarters"  -> filler only              -> accept
Stripe     vs "Stripe San Francisco"   -> city words are filler    -> accept
```

Results are also bounds-checked against a Bay Area box, and coworking addresses get flagged in the popup rather than silently presented as a real office. A missing pin beats a confidently wrong one.

Those guards are the only thing separating this from a map of hair salons, so they are what `test_geocode.py` tests:

```bash
python3 test_geocode.py
```

## Known limits

- **28% board coverage.** Most misses are companies whose ATS token does not match their YC slug. Reading the board URL off each YC company page would push this past 50%.
- **YC only.** The seed list is the YC directory, so a non-YC SF startup will not appear no matter how loudly it is hiring.
- **One pin per company.** Companies with several Bay Area offices collapse to whichever city their postings name most.
