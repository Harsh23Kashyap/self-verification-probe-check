# Within-trace check: website

Static Vite and TypeScript site for the re-test of the released self-verification probe.

- `npm ci && npm run build` type-checks and builds `dist/` from the committed site data and figures. It works without the original trace inputs.
- `npm run check` verifies the saved data checksums, claim text and display values, and the 484-trace count.
- `npm run data` regenerates the website data and figures when the original inputs are available. The projection script checks the cohort validation records and input hashes before using `results/cohort-run-4`.
- `python3 tools/check_export.py <trace card>` checks a card downloaded from the trace bench.
- For a production build, set `SITE_URL=https://harsh-self-verification-probe-check.dhruv249983.chatgpt.site/` and `SITE_BASE=/`. Use the public URL of the target host when serving it elsewhere.
- `public/kit/` holds unedited files of the tasteskill kit (MIT); see `../THIRD_PARTY_NOTICES.md`.
