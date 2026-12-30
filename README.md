# Within-trace self-verification check

An independent study of pooled and within-trace probe scores in Zhang et al., [Reasoning Models Know When They're Right](https://arxiv.org/abs/2504.05419). The interactive viewer lets you inspect saved trace cards and export a card.

[Open the interactive study](https://harsh-self-verification-probe-check.dhruv249983.chatgpt.site/) · [GitHub repository](https://github.com/Harsh23Kashyap/self-verification-probe-check)

## Run the viewer

From `website/`, run `npm ci && npm run build && npm run check && npm run preview`. The build uses the checked saved projection. The original full projection checker needs trace-label files excluded from this public release.

## Provenance

The original historical checkpoint byte hash could not be matched. The released PyTorch probe archive was checked against its recorded archive hash, and its four model tensors were compared element-for-element with a separately converted safetensors file. The conversion has a different byte hash. This does not establish byte identity with the historical pinned file. The original study seals and results are unchanged. No new model runs were performed.

The results, limitations and source licenses are in [FINDINGS.md](FINDINGS.md), [DATA_AND_LICENSES.md](DATA_AND_LICENSES.md) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The public build checks saved data and claims and does not certify the original checkpoint pin.

## Verify the published files

From the repository root, run `shasum -a 256 -c RELEASE_FILES.sha256` on macOS or `sha256sum -c RELEASE_FILES.sha256` on Linux. This inventory covers the public release bytes and excludes itself. It does not verify the unavailable historical checkpoint or rerun the study.

## Strict JSON exports

Some archived result files contain non-finite numeric values that strict JSON parsers reject. The [companion exports](interop/manifest.json) replace those values with `null` and record every original value and JSON Pointer. The original files and their evidence hashes remain unchanged. Verify the exports with `python3 tools/export_strict_json.py`.
