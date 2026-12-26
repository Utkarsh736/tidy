# Tidy landing page

Static site. No build step. Serve this folder as the site root.

## Run locally

```bash
python3 -m http.server 8000 --directory site
```

Then open http://localhost:8000.

## Deploy

GitHub Pages: Settings, then Pages, then deploy from a branch with the
folder set to `/site`. The `.nojekyll` file in this folder stops GitHub
Pages from running the HTML through Jekyll.

Cloudflare Pages: set the build output directory to `site` and leave the
build command empty. Every asset path in `index.html` is relative, so the
same files work under a subpath.

## Files

- `index.html` — the whole page. Works with JavaScript disabled.
- `assets/site.css` — all styles.
- `assets/site.js` — copy buttons only. The page works without it.
- `assets/tidy-demo.mp4` — the 47 second demo (copy of `demo/tidy-demo.mp4`).
- `assets/poster.jpg` — video poster frame.
- `assets/fonts/` — IBM Plex Sans and IBM Plex Mono, copied from
  `demo/media/` (SIL Open Font License, see `demo/OFL.txt`).

## Content rules

Every command and claim on the page matches the CLI in `src/tidy/` at
0.1.0: heuristics only, extension map, size plus hash duplicates,
quarantine under `.tidy/trash/`, journal at `.tidy/journal.jsonl`. No
PyPI package exists for tidy yet, so the install section shows the
source build only.
