# UI design contract: within-trace check of a self-verification probe

## Audience and job

Readers: the paper's authors and researchers who work on probing and early exit in reasoning models. Job: show what the paper set out to do and how close the reproduction came, then show the within-trace test and let a reader open any of the 484 scored traces, read its chunks, compare the probe's order with the chunk order, and export a trace card that `tools/check_export.py` accepts. Main action: "Inspect a trace".

## Route

/ui Site mode on the existing Vite + TypeScript starter. Taste engine rules applied to a research site (kind tech, page type software): the kit's `system.css`, `system.js`, motion layer, layout layer and the dealt moment are copied unedited into `public/assets/` and loaded as plain files. No /ui single-file infra, the system cursor, fonts self-hosted through @fontsource.

## The deal and what changed

- Hero: dealt `photo` first (`deal.mjs --type product --kind tech`). Refused: the study has no photograph, and a stand-in picture of hardware or a lab would be a mood shot. Dealt again as page type software with `--has ui`: `centred`, a headline over one window. Kept.
- Palette: dealt `cool-grey-cobalt` (accent #1f2de6), then the same list again. Refused: an electric blue accent falls under the /ui COLOR RULE, and the owner's calm palette wins on a free axis. Replaced through `start.mjs brand` with the tokens below, built from one muted cerulean with `palette.py`.
- Type: dealt `instrument-serif` (Instrument Serif headings, Instrument Sans text). Kept; self-hosted.
- Moment: dealt `word-highlight` (one statement turns to ink word by word as it crosses the screen). Kept, in its own section.
- One-liner deal: nav `nav-mega`, footer `footer-dark`, close `close-type`, rhythm `surface-pairs`, buttons `solid`, mark `wordmark`.

## Token plan (pass 1)

| Name | Light | Dark | Role |
|---|---|---|---|
| Probe paper | #F0F4F6 | #0F1517 | page ground |
| Slate surface | #E1E7EA | #1B2224 | the surface band, the window, table rows |
| Graphite | #1B2224 | #F0F4F6 | text, hairlines at 14%, wrong-chunk rings |
| Muted slate | #535D61 | #9DA6AA | labels and the grey run-on of a heading |
| Cerulean (accent) | #2BA0AD fill, #116D76 as text | #62BAC5 | the primary button, links, focus ring, right-chunk dots |
| Ochre | #9A6C21 | #DFAE67 | wrong-chunk marks in charts only |

Type: Instrument Serif 400 for h1, h2 and the statement (characterful, used only at 28px and up); Instrument Sans 400 and 500 for everything else, tabular figures in tables. Two families, three weights in use (serif 400, sans 400, sans 500).

Layout concept: a stack of screens, each one idea, with the paper's half before ours; every split is text on the left line and the visual from column 7.

```
[nav: wordmark | Paper  Study  Bench  Methods | Inspect a trace]
[hero, centred: notice line / h1 / lead / two buttons ]
[      window: saved trace 0, three chunks, scores   ]
[paper: text 1-5        | method diagram 7-12        ]
[surface band: reproduction rail | statement moment  ]
[study x2: interval rail; trace ladder of 144 traces ]
[bench x2: trace picker, chunk table | compare, export]
[methods: open disclosures                           ]
[footer dark: close, links, disclosure lines         ]
```

Alignment: left on the `.wrap` lines everywhere except the dealt centred hero, which sits on the page axis.

Signature: the trace ladder. Each of the 144 mixed traces is one column, sorted by its mean probe score; each labeled chunk is a mark at its probe score, a filled cerulean dot when right and an ochre ring when wrong. The columns climb from left to right (the probe orders problems), while right and wrong marks interleave inside each column (it does not order steps). Drawn from `results/cohort-run-4/scores.jsonl`, nothing decorative.

## Critique (pass 2) and revision

- Cream ground, high-contrast serif, terracotta accent (AI look 1): the serif was dealt, so the ground moved to a cool slate paper and the accent to cerulean; no warm cream anywhere.
- Near-black page with one acid accent (look 2): the page is light by default; dark follows the system setting and keeps the same roles.
- Broadsheet hairlines and dense columns (look 3): sections part by space and one surface band only, no rules between sections.
- SaaS card kit (look 4): no row of identical cards; the bench is one framed instrument, the study is a chart and a ladder.
- Template chrome (look 5): no tracked capitals, no middle dots, no arrow on every link, labels in sentence case. First draft had a mono face for chunk scores; dropped, tabular Instrument Sans does it.
- Signature check: first idea was a decorative network of nodes for "hidden states"; replaced by the ladder because it is the data and it carries the finding.
- Right and wrong are shape and colour (dot against ring), never colour alone.

## Two directions of the first screen

A (taste deal): the centred hero over one window holding saved trace 0. B (own concept from the paper's object): a split, the words on the left five columns and the trace ladder on the right. Both rendered at 1440x900 and read side by side (`design/directions/`). Kept: A. The window shows one real trace with its three chunks, which a first-time reader understands in seconds; B's ladder of 144 columns needs the explanation that the study section gives it, so it moved there as the signature.

## Spacing

From the kit's scale only: 4, 8, 12, 16, 24, 32, 48, 64, 96 (the /ui scale 8 to 96 plus the kit's 4 and 12 for inline gaps). Heading to content 48 (32 on a phone); grid gap 24 (12 on a phone).

## Typography

| Role | Size 1440 / 390 | Weight | Line height |
|---|---|---|---|
| h1 | 72 / 40 (kit token, scale 1.12) | serif 400 | 1.04 |
| h2 | 48 / 30 | serif 400 | 1.1 |
| Statement | 48 / 30 | serif 400 | 1.2 |
| Card title, lead | 20 / 18 | sans 500 / 400 | 1.3 / 1.5 |
| Body | 16 | sans 400 | 1.55 |
| Small, labels | 14, 13 | sans 400, 500 | 1.5, 1.4 |

Nothing under 13px; reading measure at most 62 characters (`.measure`).

## Color (60/30/10)

Dominant: probe paper. Secondary: slate surface (the band, the window, the bench). Accent reserved for: the primary button, links, the focus ring, the right-chunk dot, the selected trace row and the statement's one word. Ochre only for wrong-chunk marks. Contrast from `design/tokens/contrast.txt` and `palette.json`: every text pair 4.5:1 or more and every UI pair 3:1 or more in both themes.

## Copy

Voice: technical-dry. Exact, not cold; the paper's numbers first, ours second; "we" for the study, "the paper" for the authors' work; no virtue words, no figures of speech. Every number on the page is a `display_values` entry of `claims.json` or a structural number listed in `claims-allow.txt`; per-trace values in the bench come from `data.json`, which `build/check_projection.py` checks against the results files.

| Element | Copy |
|---|---|
| Primary action | Inspect a trace |
| Loading | Loading the saved traces |
| Error | The saved traces could not be loaded. Check the connection and press Retry. |
| Empty filter | No trace matches this filter. Choose All scored traces. |
| Export | Download the trace card |
| Destructive confirmation | none on this site |

## States

- Data: loading (`aria-busy` on the status line, the window and the bench reserve their height), error with Retry, ready.
- Bench: no trace selected (cannot happen: trace 0 is the default), a trace with one class only (the compare panel says why there is no within-trace score), playback idle, playing, paused, done; Previous at the first trace and Next at the last are disabled.
- Preferences: saved under `self-verification-probe-prefs`; denied or corrupt storage falls back to the defaults.
- Motion: the hero enters once; the statement moment rests in ink under reduced motion; playback jumps to the last chunk under reduced motion.

## Controls

Buttons 44px, one filled primary per view, one secondary style; select, radio filter and step buttons with visible labels; focus ring 2px cerulean. Hover is a bonus, never the only way to see a value: every chart value is also in a table or a sentence.

## References used

1. figma.com home (as described in the kit's `layout-v4.md`; not opened in this session): one section per screen, the hero alone on the first screen. Decision: every section sized to one or two screens.
2. x.ai home (as described in the kit's `layout-v4.md` and `heroes.json`; not opened in this session): the centred headline over one product window. Decision: the dealt centred hero holds the saved trace as the product window.
3. Distill.pub articles (distill.pub, from prior knowledge of the site; not opened in this session): figures that the reader can drive beside short text. Decision: the bench pairs each control with the number it changes.
4. Our World in Data grapher (ourworldindata.org, from prior knowledge; not opened in this session): every chart value also in a table and a download with its source. Decision: the trace card export carries its data hash and claim ids.
5. The paper's own Figure 2 (arXiv 2504.05419v1): one bar per dataset at its ROC-AUC. Decision: the reproduction rail puts our interval on the same axis as the paper's two reported values.

## Change log

- 2026-12-11: the first claimed accent (#2f9bbc) later read 13.0 CIEDE2000 from an older registry entry once that entry fell inside the comparison window, so the accent moved to #2ba0ad (claimed again with `prt registry-claim`). In light mode marks and the focus ring use the 600 step #178590 (4.2:1 on the page) and links the 700 step #116d76; the primary button fill stays #2ba0ad with a #178590 edge and a #0f1517 label (5.9:1).
- The hero's saved trace is inlined into the page at build time, so the first screen draws before `data.json` arrives.
- 2026-12-11, third build round: the signature element moved into the hero. The window now stands on the trace ladder of the 144 mixed traces (inline SVG from `build/ladder_ground.py`, no text, colours from the tokens in both themes), so the first screen shows the study's own object, not a flat surface. The hero lead is shown at first paint and only settles (`data-enter-media`), because it is the mobile LCP element; the h1 still enters word by word. `data.json` is fetched 1.5 s after load or at the first scroll, key or pointer press. The bench's chunk table fills its first screen at 1024 and wider; on phones the card preview and the checker line are hidden (both stay in the export and in the methods disclosure). The methods section gained a count ledger from claims.json and seven Lucide icons.

## Fix round 1 (11 Dec): what the contract keeps and what changes

The reviewers' fixes change what the page says, not its look, so the edits patch the existing build (the /ui rule "edits patch, never regenerate") and the round-0 deal, tokens and signature stay. Accent #2ba0ad was checked again with `prt registry-check` (PASS) and `palette.py 2ba0ad --out design/tokens` (contrast report rewritten, every declared pair still passes in both themes).

Token plan, restated for this round: Probe paper #F0F4F6, Slate surface #E1E7EA, Graphite #1B2224, Muted slate #535D61, Cerulean #2BA0AD (600 step #178590 for marks and focus, 700 step #116D76 for links), Ochre #9A6C21 for wrong marks and within-trace bars. Instrument Serif 400 and Instrument Sans 400/500. Layout, wireframe and alignment as above. Signature: the trace ladder.

Copy and content changes, each from the panel's list:

- The study's lead figure is the within-trace AUC 0.587 (0.491 to 0.662), not the gap 0.251, with the sentence that the design cannot tell 0.5 from about 0.66. The name "difficulty-dominated" is gone from the page; rule b stays as a protocol label in the methods disclosure, with the note that D restates the two AUCs.
- The interval chart grows from two rows to four on one axis: pooled on 484 traces, pooled on the 144 mixed traces, within trace weighted per trace (0.620) and per pair (0.587). The empty band under the old two-row rail is filled by data, not padding.
- The controls under the ladder get their 95% intervals and their own h3 naming their setting ("Controls on the 484 cohort traces"), so no claim about the cohort sits under the ladder's heading about the 144 mixed traces.
- Reproduction verdict: "consistent with Table 11's 0.84, not Figure 2's 0.908"; the tolerance row says it cannot tell the two apart; the positive rate is test against test (0.508 against about 0.556 from Table 9); Brier is called not comparable across base rates and the repeated Table 11 to 15 diagonal is flagged in the reproduction disclosure.
- Early exit: the statement now asks our question, and its foot line limits early exit to traces holding both a right and a wrong step.
- Limits: the padded-batch feature rerun is named as running and not reported; the unchecked segmentation, the rule relabel's 650 of 3,425 chunks and the unmet seed bar are stated.
- A factual fix: the page said "fp16" for the re-extracted states; the model runs in bfloat16 (PROTOCOL.md), so the page says bfloat16 weights.

Critique of this round against the defaults: the four-row rail could read as a generic forest plot; it stays because each row is one claim with its interval, the within rows keep the ochre of the within-trace mark and the chance line is drawn, so the chart answers one question (does the within-trace interval clear 0.5) rather than decorating. The five inline control rows could become a stat strip (template look 5 and the taste "no row of big stat numbers" rule); they stay small, muted labels over plain values, under a heading, at body size, not large figures.

## Fix round 1 resume (12 Dec): both feature layouts on the page

The AMENDMENT-7 report finished the padded batch arm on the whole cohort (claims C29 to C35), so the page now carries both feature layouts. The build is patched, not regenerated: deal, tokens (`palette.py 2ba0ad --out design/tokens` rerun, contrast report unchanged, `prt registry-check` PASS), type and signature stay. The taste deal was not dealt again because the look does not change (the /ui edit rule).

Token plan, restated: Probe paper #F0F4F6, Slate surface #E1E7EA, Graphite #1B2224, Muted slate #535D61, Cerulean #2BA0AD (600 step #178590, 700 step #116D76), Ochre #9A6C21. Instrument Serif 400 and Instrument Sans 400/500. Layout and wireframe as above. Signature: the trace ladder.

What changed, each number from claims.json:

- Study, first group: the lead paragraph gives both within-trace values (0.587 at the last real token, 0.573 with 0.5004 to 0.645 at the padded batch layout) and C30's reading (the interval holds values near 0.5 and near 0.65). The six-row fact list became one table with a column per feature layout and four rows (within per pair, within per trace, pooled, pooled minus within), its header naming the 484 cohort traces, and one line for the paired differences (C31). The D on the 144 mixed traces (C22) left this group; the 144-trace pooled AUC stays on the rail.
- Study rail: each measure that has a padded value gets a second, thinner interval with a ring mark under its filled mark, and a legend line (filled: last real token, ring: padded batch layout). The chance label moved under the axis so the lowest padded row stays clear. The phone redraw writes each padded value on its own line.
- Reproduction: a fourth chart row and a fact row for the padded layout's pooled AUC on all 500 traces (0.795, 0.762 to 0.823, with 0.84 and 0.908 outside it, C35); the two verdict rows now name the last real token. The paper and ours test-set rows merged into one, shown at 1280 and wider (the methods ledger carries both counts at every width).
- Methods: seven amendments, the seventh named; the limits panel gives the padded layout's settings, its lower bound against the second stream (0.5012), the paired differences, the 129 of 129 second-implementation checks, the clean rerun as queued and the 12.2-hour re-extraction as not repeated. One ledger row now holds both second implementations.

Critique against the defaults: a two-column comparison table is the obvious form, and the risk is a spec-sheet look beside a forest plot. It stays because the reader's question is literally "does the number change with the layout", which a row-per-measure table answers in one glance; it uses the page's own hairline rows, grey intervals after ink values and no card or stat strip. The second mark per rail row could read as decoration; it is thinner and hollow so the main arm still leads, and every mark is a claim with its interval.

## Fix round 2 (12 Dec): both weightings lead, the trace mean as evidence, two sealed arms

The panel's second round changes what the page claims, not its look, so the build is patched (the /ui rule "edits patch, never regenerate"). `palette.py 2ba0ad --out design/tokens` rerun (contrast report unchanged), `prt registry-check` PASS, gate armed before the first edit. Not dealt again: the deal still fits and the edit rule keeps it.

Token plan, restated: Probe paper #F0F4F6, Slate surface #E1E7EA, Graphite #1B2224, Muted slate #535D61, Cerulean #2BA0AD (600 step #178590, 700 step #116D76), Ochre #9A6C21. Instrument Serif 400, Instrument Sans 400/500. Layout and wireframe as above; the study's first group gains one rail row:

```
[study, group 1: stat 0.587 and 0.620   | rail: trace mean, pooled     (new, top) ]
[  lead: both weightings vs pooled       |       pooled 484 (+ padded ring)        ]
[  lead: trace mean beats chunk scores   |       pooled 144 mixed                  ]
[  table: four measures x two layouts    |       within per trace (+ ring)         ]
[  paired line: three differences        |       within per pair (+ ring)          ]
```

Signature: the trace ladder, unchanged.

Content, each number from claims.json:

- Study lead: the stat shows both within-trace weightings (0.587 per pair, 0.620 per trace) and the sentence sets them against the pooled 0.838 on the same 3,425 chunks (C36). The next sentence is the trace-mean control as the lead evidence (C21: 0.860, paired 0.011 to 0.033): a score that cannot rank chunks inside a trace beats the chunk scores on the pooled metric. The rail gets a top row for it, so the chart answers the question in one look.
- Paired line under the table: the trace-weighted difference across layouts (C38) joins the pair-weighted and pooled ones (C31).
- Controls: the trace-mean rows move up into the lead (each fact once); the question-only minus probe paired interval (C37) takes their place.
- Replay, not reproduction: the section heading, the verdict row, the nav card and the methods disclosure call it a partial replay that does not reproduce Figure 2's 0.908 (C9); the padded figure is "the rebuilt padded layout of the released script" (C29, C35), never "the authors' layout". The chunk gap, 7.15 against 8.26 per trace (C39), replaces the merged test-set row.
- Methods: limits name the chunk gap as the sign that segmentation differs and the padded lower bound as touching 0.5 (C30); H1 gets the trace-weighted bound (C13); a new disclosure lists the two arms sealed with no result yet, the second-judge arm (C40) and the five-seed retraining arm (C27).

Critique against the defaults: a fifth rail row risks a generic forest plot. It stays because it is the one row that makes the argument visible: the highest mark on the axis belongs to a score with no within-trace ranking, which is the point the text makes. Two big numbers in one stat line could read as a stat strip; it is one figure pair naming one measure at two weightings, in the page's existing `t-stat` size, not a row of tiles. The new disclosure is one more `details` in the existing list, with a Lucide hourglass, not a status card or a progress widget, because nothing about the arms is measured yet.

## Fix round 2 resume (13 Dec): both arms and the early-exit replay on the page

The second judge (AMENDMENT-9), the five retrained probes (AMENDMENT-10) and the early-exit replay (AMENDMENT-8) now have results (claims C41 to C49), so the page gains their content and two sections. The build is patched, not dealt again (the /ui edit rule); gate armed before the first edit; `prt registry-check` PASS on the unchanged accent.

Token plan, restated (unchanged): Probe paper #F0F4F6, Slate surface #E1E7EA, Graphite #1B2224, Muted slate #535D61, Cerulean #2BA0AD (600 step #178590, 700 step #116D76), Ochre #9A6C21. Instrument Serif 400, Instrument Sans 400/500. Alignment: left on the `.wrap` lines; every split puts text on columns 1 to 5 and the chart frame from column 7.

Layout concept: the study story now runs as four screens in a fixed order, each with its setting in its heading: six probes under the first judge, then the same released probe under a second judge, then the early-exit rule on the stored scores, then the bench.

```
[study g2, group 1: stat 0.283 (five retrained)   | rail: released dot, padded ring,      ]
[  trace-mean line; table released vs retrained   |       five retrained ticks per row    ]
[  lower-bound line (stability by the sealed rule)|                                       ]
[study g2, group 2: trace ladder; controls (unchanged)                                    ]
[judge: stat 101 of 144; table judge 1 vs judge 2 | bars 144 / 217 with the shared 101;   ]
[  paired line                                    |  within-trace AUC under each judge    ]
[early-exit: stat 0.152 saved; four fact rows     | token bar with the saved share;       ]
[  favouring note                                 |  two accuracy differences around 0    ]
```

Signature: the trace ladder, unchanged. The three charts are drawn by `build/study_charts.py` from the result files (positions) with every printed number taken from claims.json (the script fails on any other number except the axis ticks 0.4, 0.7 and 1.0), each with a 300-wide phone version.

Content, each number from claims.json: the study lead is the retraining result (C41, C42: gap 0.283, seed range 0.271 to 0.300, every seed's interval excludes 0; per-pair stability fails, per-trace holds), the released probe beside it in one table (C36) and the trace-mean control kept (C21). The two-layout table moved into a Methods disclosure "Two feature layouts" with its paired line and the padded paragraph (REDESIGN RULE: depth kept, moved behind a click). The judge section states 101 of 144 plainly (C45), both within-trace AUCs under judge 2 beside judge 1 (C46) and D under both (C47). The early-exit section gives the saving and accuracy (C48), the two blind-rule differences (C48, C49), the favouring note and the validation counts (C49). The Methods disclosure "Two arms sealed, no result yet" became "Retrained probes and the second judge" (C27, C43, C44, C40, with the relaunch record named as kept aside), and Methods and limits now names the second judge's effect on the segmentation and says the early-exit rule was replayed on this model's stored scores only.

Critique against the defaults:
- Three stat-plus-table-plus-chart sections in a row risk one template three times. They differ in their picture (an interval rail, a set-overlap bar over paired marks, a token bar over a difference axis) and in their left block (a table of two probes, a table of two judges, fact rows), so no section repeats another's structure; the ladder group between study and judge keeps the rhythm from reading as a stack of identical tiles.
- A big number in each section can read as a stat strip. Each is the one count its section is about (the retrained gap, the traces that stay mixed, the saving), set in the existing `t-stat` size, never a row of tiles.
- The ochre on the accuracy differences reuses the page's colour for within-trace measures, because those differences come only from the mixed traces; cerulean stays for pooled and second-judge marks. Right and wrong are still shape and colour, never colour alone.
- Retrained probes are ticks, not a third interval: five point values with no shared interval, so the chart does not draw one.
- sensitive_finding stays true: the first screen is unchanged (the question and what the paper showed); every differing result sits in the study sections, each framed by its setup in its heading.


## Fix round 3 (13 Dec): two judges for every probe, the trained question-only probe, the diagnostics

New results: AMENDMENT-11 (the five retrained probes scored under both judges, C50 to C52), AMENDMENT-12 (a question-only probe trained with the same recipe, C53, C54), the post hoc ruling 1 diagnostics (C55 to C58) and their validations (C59). The build is patched, not dealt again (the /ui edit rule). The gate was armed before the first edit with the same arguments as before. Accent unchanged, so the registry claim stands (`prt gate site` runs the registry check: PASS).

Token plan, unchanged: Probe paper #F0F4F6, Slate surface #E1E7EA, Graphite #1B2224, Muted slate #535D61, Cerulean #2BA0AD, Ochre #9A6C21; Instrument Serif 400, Instrument Sans 400/500; left alignment on the `.wrap` lines, text on columns 1 to 5, chart frame from column 7.

Layout concept: one more check section, so the study story reads six probes under the first judge, six probes under two judges, the trained question-only probe, the early-exit replay, then the bench. Each heading names its setting.

```
[study g2: unchanged structure; heading now says "First judge"; lower-bound line reworded   ]
[judge: stat 0.194 to 0.300 (gap, ten probe x judge cells) | bars 144 / 217, then per row:  ]
[  table released j1 / released j2 / retrained both        |  ring j1, dot+interval j2,     ]
[  paired line, shared-prompt caveat                       |  ten ticks for the retrained   ]
[question-probe: stat 0.033; two lines; two post hoc rows  | five ticks per probe on an AUC ]
[                                                          |  axis; difference axis with the]
[                                                          |  +/-0.02 margin band shaded    ]
[early-exit: stat 0.152 saved; to the end of generation    | two token bars (last labeled   ]
[  0.201; three fact rows; endpoint reconciliation line    |  chunk, end of generation)     ]
```

Signature: the trace ladder, unchanged. The new chart's margin band is the sealed rule itself drawn on the axis, so a reader sees why 0.008 to 0.061 is "higher, neither equivalent nor better by more than the margin".

Other fixes in this round: LaTeX in the hero window and the bench is shown as plain text (`src/math.ts`; the data and the trace card keep the original strings, and the redaction panel says so); the chance line in every interval chart is drawn only beside the marks, so it no longer crosses row labels; tablet chart frames of the three check sections take their chart height.

Critique against the defaults:
- Four stat-plus-chart sections in a row could read as one template. Their pictures differ (interval rail, set-overlap bars over paired marks, seed ticks over a margin band, token bars over a difference axis) and their left blocks differ (two tables, a fact list, fact rows with a reconciliation line).
- A range as the big number ("0.194 to 0.300") is longer than a single figure; it is kept because AMENDMENT-11's result is a range across judges by design, and a single mean would hide the judge effect the section is about.
- The margin band uses the surface token, not a new colour; no sixth hex is added.
- sensitive_finding stays true: the first screen is unchanged; the end-of-generation drop against the paper's about 24% sits in the early-exit section and names both models.
