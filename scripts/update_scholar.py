"""Refresh data/scholar.json with Google Scholar numbers for one profile.

Order of attempts:
  1. SerpAPI (reliable), if the SERPAPI_KEY environment variable is set.
  2. The public Google Scholar profile page (free, but Google sometimes blocks it).
If both fail, or the result looks broken, the existing file is left unchanged.
"""
import datetime
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

SCHOLAR_ID = os.environ.get("SCHOLAR_ID", "eSn-On0AAAAJ")
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "scholar.json")
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def to_int(s):
    s = re.sub(r"[^0-9]", "", str(s or ""))
    return int(s) if s else 0


def from_serpapi(key):
    q = urllib.parse.urlencode({"engine": "google_scholar_author", "author_id": SCHOLAR_ID,
                                "hl": "en", "num": 100, "api_key": key})
    d = json.loads(get("https://serpapi.com/search.json?" + q))
    if d.get("error"):
        raise RuntimeError(d["error"])
    table = d["cited_by"]["table"]

    def pick(name):
        row = next(t[name] for t in table if name in t)
        since = next((v for k, v in row.items() if k.startswith("since")), 0)
        return {"all": to_int(row.get("all")), "since": to_int(since)}

    return {
        "metrics": {"citations": pick("citations"), "h_index": pick("h_index"), "i10": pick("i10_index")},
        "perYear": [[int(g["year"]), to_int(g.get("citations"))] for g in d["cited_by"].get("graph", [])],
        "articles": [{"title": a.get("title", ""), "year": to_int(a.get("year")) or None,
                      "citations": to_int((a.get("cited_by") or {}).get("value"))}
                     for a in d.get("articles", [])],
    }


def from_scholar_page():
    page = get(f"https://scholar.google.com/citations?user={SCHOLAR_ID}&hl=en&cstart=0&pagesize=100")
    nums = [to_int(x) for x in re.findall(r'class="gsc_rsb_std">([^<]*)<', page)]
    if len(nums) < 6:
        raise RuntimeError("profile page not readable (probably blocked by Google)")
    years = [int(y) for y in re.findall(r'class="gsc_g_t"[^>]*>(\d{4})<', page)]
    per_year = {y: 0 for y in years}
    bars = re.findall(r'class="gsc_g_a"[^>]*z-index:(\d+)[^>]*>\s*<span class="gsc_g_al">([^<]*)<', page)
    for z, n in bars:  # z-index 1 is the most recent year
        i = len(years) - int(z)
        if 0 <= i < len(years):
            per_year[years[i]] = to_int(n)
    articles = []
    for row in re.findall(r'<tr class="gsc_a_tr">(.*?)</tr>', page, re.S):
        t = re.search(r'class="gsc_a_at"[^>]*>(.*?)</a>', row, re.S)
        c = re.search(r'class="gsc_a_ac[^"]*"[^>]*>([^<]*)<', row)
        y = re.search(r'class="gsc_a_h gsc_a_hc[^"]*"[^>]*>([^<]*)<', row)
        if t:
            articles.append({"title": html.unescape(re.sub(r"<[^>]+>", "", t.group(1))).strip(),
                             "year": to_int(y.group(1)) if y else None,
                             "citations": to_int(c.group(1)) if c else 0})
    return {
        "metrics": {"citations": {"all": nums[0], "since": nums[1]},
                    "h_index": {"all": nums[2], "since": nums[3]},
                    "i10": {"all": nums[4], "since": nums[5]}},
        "perYear": sorted([y, n] for y, n in per_year.items()),
        "articles": articles,
    }


def main():
    try:
        old = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        old = {}
    sources = []
    if os.environ.get("SERPAPI_KEY"):
        sources.append(("SerpAPI", lambda: from_serpapi(os.environ["SERPAPI_KEY"])))
    sources.append(("Google Scholar page", from_scholar_page))
    for name, fetch in sources:
        try:
            new = fetch()
        except Exception as e:
            print(f"{name} failed: {e}")
            continue
        if not new["articles"]:
            print(f"{name} returned no articles; ignoring it")
            continue
        old_total = (old.get("metrics") or {}).get("citations", {}).get("all", 0)
        if new["metrics"]["citations"]["all"] < old_total * 0.5:
            print(f"{name} total citations dropped from {old_total} to "
                  f"{new['metrics']['citations']['all']}; looks wrong, ignoring it")
            continue
        new["updated"] = datetime.date.today().isoformat()
        new["source"] = name
        with open(OUT, "w", encoding="utf-8") as f:
            json.dump(new, f, ensure_ascii=False, indent=1)
            f.write("\n")
        print(f"Updated from {name}: {new['metrics']['citations']['all']} citations, "
              f"{len(new['articles'])} articles")
        return 0
    print("Could not refresh; keeping the previous numbers.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
