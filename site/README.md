# Tidy website

The landing page for tidy. Plain HTML, CSS, and a small script for the
copy buttons. No build step: serve this folder and you are done.

## Preview locally

From the repository root:

```bash
python3 -m http.server 8000 --directory site
```

Open http://localhost:8000. (The folder name is `site` with no trailing
dot. A trailing dot points at a folder that does not exist and every
page comes back as a 404.)

## Deploy

GitHub Pages: repository Settings, then Pages, then deploy from a
branch with the folder set to `/site`. The `.nojekyll` file in this
folder stops GitHub Pages from running the page through Jekyll.

Cloudflare Pages: set the build output directory to `site` and leave
the build command empty. Every path in `index.html` is relative, so
the same files work unchanged.

## What's in here

- `index.html`, the whole page. It works with JavaScript disabled;
  the script only powers the copy buttons.
- `assets/`, styles, script, fonts, favicon, and the demo video.
- `assets/tidy-demo.mp4` is a copy of `demo/tidy-demo.mp4` in the
  repository root. Edit the demo there, then copy it over.
- `assets/fonts/` holds IBM Plex Sans and IBM Plex Mono from
  `demo/media/` (SIL Open Font License, see `demo/OFL.txt`).
