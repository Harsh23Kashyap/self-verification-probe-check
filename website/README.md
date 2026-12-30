# Within-trace check: website

Static Vite and TypeScript site for the re-test of the released self-verification probe.

- `npm ci && npm run build` writes `dist/` (`index.html`, `404.html`, `data.json`). `build/project_data.py` builds `public/data.json` from `results/cohort-run-4` and stops if either cohort validation record failed or an input hash changed.
- `npm run check` compares every projected field back to `claims.json` and the results files.
- `python3 tools/check_export.py <trace card>` checks a card downloaded from the trace bench.
- `SITE_URL` sets the production address for og:image, canonical and the sitemap (default is a proposed name, not a reserved one); `SITE_BASE` sets the base path. The page stays `noindex` until it is published.
- `public/kit/` holds unedited files of the tasteskill kit (MIT); see `../THIRD_PARTY_NOTICES.md`.
