# Third-party notices

## Website

- tasteskill 2.5.1 (github.com/Leonxlnx/taste-skill, `skills/taste-skill/`), MIT License, Copyright (c) 2026 Leonxlnx. Unedited copies of its page system, motion layer, layout layer and the word-highlight moment are in `website/public/kit/` (listed in `deployment/THIRD_PARTY_FILES.txt`); its licence text is `website/public/kit/LICENSE.txt`. Files: website/public/kit/system.css, website/public/kit/system.js, website/public/kit/ui/ui.js, website/public/kit/motion/motion.css, website/public/kit/motion/motion.js, website/public/kit/layout/layout.css, website/public/kit/layout/layout.js, website/public/kit/moments/moments.js, website/public/kit/moments/lib.js, website/public/kit/moments/word-highlight/moment.css, website/public/kit/moments/word-highlight/moment.js.
- Instrument Serif and Instrument Sans (github.com/Instrument/instrument-serif, github.com/Instrument/instrument-sans), SIL Open Font License 1.1, installed from npm as `@fontsource/instrument-serif` 5.3.1 and `@fontsource-variable/instrument-sans` 5.3.1 and bundled into `website/dist/assets/` at build time. Licence checked with the /ui `fonts.py license` command on 2026-12-11 (verdict ACCEPT, OFL-1.1).
- unslop by Damir Sokolovsky (@heydamir), github.com/heydamir/unslop, CC BY 4.0. Its method, signs and token references were used for the design review in `website/UNSLOP_REVIEW.md`; no unslop file is copied into the site.
- Lucide icons (lucide-static 1.68.0, lucide.dev), ISC License, copied as inline SVG into `website/index.html` with the /ui `icon.py svg` command: file-text, flask-conical, app-window, triangle-exclamation-point, repeat, layers, list-checks, book-open, eye-off (the hourglass of an earlier build was replaced by repeat on 13 Dec).
- Vite and TypeScript (MIT, Apache-2.0) are build tools only and are not shipped.

## Data shown on the website

- MATH-500 questions and reference answers: a subset of the MATH test set (Hendrycks et al. 2021), MIT License.
- Per-chunk labels, scores and judge-extracted intermediate answers: produced in this study (`results/cohort-run-4/`). The traces they come from were released by the paper's authors without a licence; no trace text is shown, only the short intermediate answers the local judge extracted, after the redaction pass in `website/build/project_data.py`.

## Study code

- No third-party code is copied into `src/`, `scripts/`, `validate/` or `tests/`. The paper's repository (github.com/AngelaZZZ-611/reasoning_models_probing) has no licence, so its chunking rule, prompt format and probe architecture were reimplemented from the paper and a private reading of the code.
- Python dependencies are installed from `environment/uv.lock` and keep their own licences; none is vendored. Licences of the model, data and released artifacts are in `DATA_AND_LICENSES.md`.
