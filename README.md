# Arijit Chakraborty – research website

Live at https://research.arijitc.org (also https://arijit22iitdelhi.github.io)

- `index.html` – the whole page (text, publications, styling).
- `cover.jpg`, `profile.jpg`, `project-bg.jpg` – images.
- `data/scholar.json` – Google Scholar numbers (citations, h-index, i10-index, per-paper counts).
- `.github/workflows/scholar.yml` + `scripts/update_scholar.py` – every Monday, refresh `data/scholar.json`.
  Add a repository secret named `SERPAPI_KEY` (free key from serpapi.com) for reliable updates;
  without it the job tries the public Scholar page, and keeps the old numbers if that fails.
