"""Draws the study's three interval charts as inline SVG and writes them into index.html between markers.

Charts: the study rail (released probe, rebuilt padded layout, five retrained probes), the second-judge
chart (mixed traces under each judge, within-trace AUC under each) and the early-exit chart (token saving,
accuracy differences at the same saving). Each comes in a wide version and a 300-wide phone version.

Positions come from the results files; every printed number is a display value of claims.json (the
check at the end fails the build when a label is not one). Colours are the light tokens written as hex,
which site.css maps to the theme in both modes (SVG attributes cannot read CSS variables).
"""
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
PKG = SITE.parent
INK, MUTED, ACCENT, OCHRE, SURFACE = "#1b2224", "#535d61", "#2ba0ad", "#9a6c21", "#e1e7ea"
FONT = 'font-family="Instrument Sans, sans-serif"'


def load(rel):
    return json.loads((PKG / rel).read_text())


A10 = load("results/a10-retrain-1/amendment-10.json")
A9 = load("results/a9-judge2-1/amendment-9.json")
A8 = load("results/a8-early-exit-1/amendment-8.json")
A11 = load("results/a11-judges-1/amendment-11.json")
A12 = load("results/a12-question-probe-1/amendment-12.json")
R1 = load("results/r1-diagnostics-1/ruling1-diagnostics.json")
SEEDS = [A10["seeds"][s]["point"] for s in sorted(A10["seeds"])]
LABELS = []  # every number printed in a chart, checked against claims.json


def t(x, y, s, size=15, fill=INK, anchor=None, cls=None):
    for tok in re.findall(r"-?\d[\d,]*(?:\.\d+)?", s):
        LABELS.append(tok)
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" {FONT} font-size="{size}" fill="{fill}"{a}>{s}</text>'


def interval(x, y, lo, hi, pt, colour, filled, heavy=True):
    w = 6 if heavy else 3
    out = f'<path d="M{x(lo):.1f} {y}H{x(hi):.1f}" stroke="{colour}" stroke-width="{w}" stroke-linecap="round"/>'
    if filled:
        out += f'<circle cx="{x(pt):.1f}" cy="{y}" r="8" fill="{colour}"/>'
    else:
        out += f'<circle cx="{x(pt):.1f}" cy="{y}" r="7" fill="{SURFACE}" stroke="{colour}" stroke-width="2.5"/>'
    return out


def ring(x, y, pt, colour, r=7):
    return f'<circle cx="{x(pt):.1f}" cy="{y}" r="{r}" fill="{SURFACE}" stroke="{colour}" stroke-width="2.5"/>'


def chance(xc, ys, half=12):
    """The chance line drawn only beside the marks, so it never crosses a row label."""
    return "".join(f'<path d="M{xc:.1f} {y - half}V{y + half}" stroke="{INK}" stroke-opacity="0.5" stroke-dasharray="4 5"/>' for y in ys)


def ticks(x, y, values, colour, h=7):
    lo, hi = min(values), max(values)
    out = f'<path d="M{x(lo):.1f} {y}H{x(hi):.1f}" stroke="{colour}" stroke-width="2" stroke-opacity="0.6"/>'
    out += "".join(f'<path d="M{x(v):.1f} {y - h}V{y + h}" stroke="{colour}" stroke-width="2.5" stroke-linecap="round"/>' for v in values)
    return out


# The rail: (row label, [(kind, colour, point, lo, hi, wide label, phone label)])
RAIL = [
    ("Trace-mean score, pooled", "Trace mean, pooled", [("rel", ACCENT, 0.860, 0.828, 0.887, "0.860", "0.860, 0.828 to 0.887")]),
    ("Pooled, 484 traces", "Pooled, 484 traces", [
        ("rel", ACCENT, 0.838, 0.810, 0.862, "0.838", "0.838, 0.810 to 0.862"),
        ("pad", ACCENT, 0.796, 0.763, 0.825, "0.796", "0.796, 0.763 to 0.825"),
        ("seed", ACCENT, [s["pooled_auc"] for s in SEEDS], None, None, "0.861 mean", "0.861 mean, sd 0.003")]),
    ("Pooled, 144 mixed traces", "Pooled, 144 mixed", [("rel", ACCENT, 0.741, 0.699, 0.781, "0.741", "0.741, 0.699 to 0.781")]),
    ("Within trace, per trace", "Within, per trace", [
        ("rel", OCHRE, 0.620, 0.562, 0.678, "0.620", "0.620, 0.562 to 0.678"),
        ("pad", OCHRE, 0.624, 0.568, 0.680, "0.624", "0.624, 0.568 to 0.680"),
        ("seed", OCHRE, [s["within_auc_traces"] for s in SEEDS], None, None, "0.625 mean", "0.625, seeds 0.620 to 0.634")]),
    ("Within trace, per pair", "Within, per pair", [
        ("rel", OCHRE, 0.587, 0.491, 0.662, "0.587", "0.587, 0.491 to 0.662"),
        ("pad", OCHRE, 0.573, 0.5004, 0.645, "0.573", "0.573, 0.5004 to 0.645"),
        ("seed", OCHRE, [s["within_auc_pairs"] for s in SEEDS], None, None, "0.578 mean", "0.578, seeds 0.563 to 0.590")]),
]
RAIL_ARIA = ("Intervals on one axis from 0.4 to 1.0; filled marks are the released probe at the last real token, rings the rebuilt "
             "padded layout, ticks the five retrained probes: trace-mean score, pooled, 0.860 from 0.828 to 0.887, a score that cannot "
             "rank chunks inside a trace; pooled ROC-AUC on 484 traces 0.838 from 0.810 to 0.862, padded 0.796 from 0.763 to 0.825, "
             "retrained 0.861 on average; pooled on the 144 mixed traces 0.741 from 0.699 to 0.781; within-trace AUC with each trace "
             "weighted once 0.620 from 0.562 to 0.678, padded 0.624 from 0.568 to 0.680, retrained 0.620 to 0.634; within-trace AUC "
             "per pair 0.587 from 0.491 to 0.662, which includes chance 0.5, padded 0.573 from 0.5004 to 0.645, retrained 0.563 to 0.590")


def legend(items, y, size, spacing):
    out, x = "", items[0][0]
    for x0, kind, words in items:
        if kind == "dot":
            out += f'<circle cx="{x0 + 5}" cy="{y - 5}" r="{spacing}" fill="{INK}"/>'
        elif kind == "ring":
            out += f'<circle cx="{x0 + 5}" cy="{y - 5}" r="{spacing}" fill="{SURFACE}" stroke="{INK}" stroke-width="2"/>'
        else:
            out += f'<path d="M{x0 + 5} {y - 12}V{y + 2}" stroke="{INK}" stroke-width="2.5" stroke-linecap="round"/>'
        out += t(x0 + 16, y, words, size, MUTED)
    return out


def rail_wide():
    W = 640
    x = lambda v: 48 + (v - 0.4) / 0.6 * 568
    body, labels, y, ys = [], [], 96, []
    for label, _, marks in RAIL:
        labels.append(t(40, y, label))
        for k, (kind, col, pt, lo, hi, text, _) in enumerate(marks):
            my = y + 18 + 20 * k
            ys.append(my)
            if kind == "seed":
                body.append(ticks(x, my, pt, col))
                body.append(t(x(max(pt)) + 14, my + 5, text))
            else:
                body.append(interval(x, my, lo, hi, pt, col, kind == "rel", kind == "rel"))
                body.append(t(x(hi) + 16, my + 5, text))
        y += 18 + 20 * len(marks) + 16
    axis = y - 6
    H = axis + 30
    head = (t(40, 32, "ROC-AUC with 95% problem-cluster intervals", 15, MUTED)
            + legend([(44, "dot", "released probe"), (194, "ring", "rebuilt padded layout"), (390, "tick", "five retrained probes")], 62, 15, 6))
    ax = (f'<path d="M48 {axis}H616" stroke="{INK}" stroke-opacity="0.35"/>'
          + chance(x(0.5), ys + [axis - 12], 10)
          + t(40, axis + 24, "0.4", 15, MUTED) + t(x(0.5), axis + 24, "chance 0.5", 15, MUTED, "middle")
          + t(x(0.7) - 12, axis + 24, "0.7", 15, MUTED) + t(604, axis + 24, "1.0", 15, MUTED))
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{RAIL_ARIA}">{head}{ax}'
            f'<g class="lbl">{"".join(labels)}</g>{"".join(body)}</svg>')


def rail_phone():
    W = 300
    x = lambda v: 12 + (v - 0.4) * 460
    body, labels, y, ys = [], [], 70, []
    for _, label, marks in RAIL:
        for k, (kind, col, pt, lo, hi, _, text) in enumerate(marks):
            ty = y + 32 * k
            ys.append(ty + 12)
            if k == 0:
                labels.append(t(0, ty, label, 14))
            else:
                labels.append(t(0, ty, "padded" if kind == "pad" else "retrained", 14, MUTED))
            labels.append(t(W, ty, text, 14, INK, "end"))
            my = ty + 12
            if kind == "seed":
                body.append(ticks(x, my, pt, col, 6))
            elif kind == "rel":
                body.append(f'<path d="M{x(lo):.1f} {my}H{x(hi):.1f}" stroke="{col}" stroke-width="6" stroke-linecap="round"/><circle cx="{x(pt):.1f}" cy="{my}" r="7" fill="{col}"/>')
            else:
                body.append(f'<path d="M{x(lo):.1f} {my}H{x(hi):.1f}" stroke="{col}" stroke-width="3" stroke-linecap="round"/><circle cx="{x(pt):.1f}" cy="{my}" r="6" fill="{SURFACE}" stroke="{col}" stroke-width="2"/>')
        y += 42 + 32 * (len(marks) - 1)
    axis = y - 14
    H = axis + 40
    head = (t(0, 16, "ROC-AUC, 95% problem-cluster intervals", 14, MUTED)
            + legend([(0, "dot", "released"), (102, "ring", "padded"), (196, "tick", "retrained")], 42, 14, 5))
    ax = (f'<path d="M12 {axis}H288" stroke="{INK}" stroke-opacity="0.35"/>'
          + chance(x(0.5), ys + [axis - 10], 9)
          + t(0, axis + 18, "0.4", 14, MUTED) + t(x(0.5), axis + 18, "0.5", 14, MUTED, "middle")
          + t(x(0.7), axis + 18, "0.7", 14, MUTED, "middle") + t(W, axis + 18, "1.0", 14, MUTED, "end")
          + t(x(0.5), axis + 36, "chance", 14, MUTED, "middle"))
    return (f'<svg class="chart-phone" viewBox="0 0 {W} {H}" role="img" aria-label="{RAIL_ARIA}">{head}{ax}'
            f'<g class="lbl">{"".join(labels)}</g>{"".join(body)}</svg>')


# The second judge: mixed traces under each judge, then within-trace AUC of the released probe under each
MIX = A9["mixed"]
J1, J2 = A9["point"]["judge1"], A9["point"]["judge2"]
B2 = A9["bootstrap"]["0"]["judge2"]
assert (MIX["judge1"], MIX["judge2"], MIX["judge1_mixed_still_mixed"], MIX["judge2_only"]) == (144, 217, 101, 116)
RNG = A11["across_judges_range"]
CELLS = {k: [A11["point"][f"seed{i}_j{j}"][k] for i in range(5) for j in (1, 2)] for k in ("within_auc_pairs", "within_auc_traces", "pooled_auc")}
for k, v in CELLS.items():
    assert abs(min(v) - RNG[k]["retrained_min"]) < 1e-12 and abs(max(v) - RNG[k]["retrained_max"]) < 1e-12
JUDGE_ROWS = [("Within trace, per pair", "within_auc_pairs", "0.587", "0.679", "0.626 to 0.729", "0.563 to 0.672"),
              ("Within trace, per trace", "within_auc_traces", "0.620", "0.683", "0.644 to 0.722", "0.620 to 0.721"),
              ("Pooled", "pooled_auc", "0.838", "0.837", None, "0.857 to 0.867")]
JUDGE_ARIA = ("Two bars to scale: under the first judge 144 traces hold a right and a wrong chunk, under the second judge 217; "
              "101 of them are mixed under both and 116 only under the second. Below, AUC under each judge on one axis from 0.4 "
              "to 1.0. Released probe: within trace per pair 0.587 under the first judge and 0.679 from 0.626 to 0.729 under the "
              "second; per trace 0.620 and 0.683 from 0.644 to 0.722; pooled 0.838 and 0.837. Five retrained probes under both "
              "judges, ten cells: per pair 0.563 to 0.672, per trace 0.620 to 0.721, pooled 0.857 to 0.867. Chance is 0.5")


def judge_chart(W, size, phone):
    pad = 0 if phone else 24
    right = 44 if phone else 64
    s = (W - 2 * pad - right) / MIX["judge2"]
    shared, j1, j2 = MIX["judge1_mixed_still_mixed"], MIX["judge1"], MIX["judge2"]
    out, y = [t(pad, 18, "Traces with a right and a wrong chunk", size, MUTED)], 50
    # the phone version leaves the mixed-trace bars to the sentence above the chart, so the section keeps under 1.5 phone screens
    for name, total, extra in (() if phone else (("First judge", j1, j1 - shared), ("Second judge", j2, j2 - shared))):
        out.append(t(pad, y, name, size))
        by = y + 10
        out.append(f'<rect x="{pad}" y="{by}" width="{shared * s:.1f}" height="20" rx="4" fill="{ACCENT}"/>')
        out.append(f'<rect x="{pad + shared * s + 3:.1f}" y="{by + 1}" width="{extra * s - 4:.1f}" height="18" rx="4" fill="{SURFACE}" stroke="{OCHRE}" stroke-width="2"/>')
        out.append(t(pad + total * s + 10, by + 16, str(total), size))
        y = by + 46
    if phone:
        out, y = [], 0
    else:
        out.append(t(pad, y - 10, "101 mixed under both", size, INK))
        out.append(t(pad + (shared + 116) * s, y - 10, "116 only under the second", size, INK, "end"))
        y += 30
    x0, x1 = (12, W - 12) if phone else (pad + 8, W - pad - 112)
    x = lambda v: x0 + (v - 0.4) / 0.6 * (x1 - x0)
    out.append(t(pad, y + (18 if phone else 0), "AUC under each judge", size, MUTED))
    if phone:
        out.append(legend([(pad, "ring", "first"), (pad + 70, "dot", "second, released"), (pad + 206, "tick", "retrained")], y + 46, size, 5))
        y += 82
    else:
        out.append(legend([(pad, "ring", "released, first judge"), (pad + 176, "dot", "released, second"), (pad + 336, "tick", "retrained, both")], y + 28, size, 5))
        y += 52
    labels, ys = [], []
    for label, key, p1, p2, iv, rr in JUDGE_ROWS:
        labels.append(t(pad, y, label, size))
        my = y + 18
        ry = my + 20
        ys += [my, ry]
        lo, hi = (B2[key]["lo"], B2[key]["hi"]) if iv else (J2[key], J2[key])
        if iv:
            out.append(f'<path d="M{x(lo):.1f} {my}H{x(hi):.1f}" stroke="{ACCENT}" stroke-width="6" stroke-linecap="round"/>')
        out.append(f'<circle cx="{x(J2[key]):.1f}" cy="{my}" r="7" fill="{ACCENT}"/>')
        out.append(ring(x, my, J1[key], INK, 6))
        out.append(ticks(x, ry, CELLS[key], INK, 6))
        if phone:
            labels.append(t(W, y + 58, f"{p1} and {p2}, {iv}" if iv else f"{p1} and {p2}", size, INK, "end"))
            labels.append(t(W, y + 76, f"retrained {rr}", size, MUTED, "end"))
            y += 90
        else:
            out.append(t(max(x(hi), x(J1[key])) + 14, my + 5, f"{p2}" if iv else f"{p1} and {p2}", size))
            out.append(t(x(max(CELLS[key])) + 14, ry + 5, rr, size, MUTED))
            y += 56
    axis = y - 4
    out.append(f'<path d="M{x0} {axis}H{x1}" stroke="{INK}" stroke-opacity="0.35"/>')
    out.append(chance(x(0.5), ys + [axis - 8], 6))
    out.append(t(x0, axis + 20, "0.4", size, MUTED, "middle" if not phone else None))
    out.append(t(x(0.5), axis + 20, "chance 0.5" if not phone else "0.5", size, MUTED, "middle"))
    out.append(t(x(0.7), axis + 20, "0.7", size, MUTED, "middle"))
    out.append(t(x1, axis + 20, "1.0", size, MUTED, "end" if phone else "middle"))
    H = axis + 30
    cls = ' class="chart-phone"' if phone else ""
    return f'<svg{cls} viewBox="0 0 {W} {H:.0f}" role="img" aria-label="{JUDGE_ARIA}">{"".join(out)}<g class="lbl">{"".join(labels)}</g></svg>'


# The trained question-only probe: pooled AUC of both probes per seed, then the paired difference against the margin
QJ = A12["judges"]
Q_ARIA = ("Top: pooled AUC on the 3,425 cohort chunks for the five chunk probes, 0.861 on average, and the five question-only "
          "probes trained with the same recipe, 0.828 on average, under the first judge. Bottom: chunk minus question-only probe, "
          "seed mean with a 95% paired problem-cluster interval, on an axis with the sealed margin of 0.02 either side of 0 shaded: "
          "first judge 0.033 from 0.008 to 0.061; second judge 0.064 from 0.039 to 0.092")


def qprobe_chart(W, size, phone):
    pad = 0 if phone else 24
    out = [t(pad, 18, "Pooled AUC, first judge, five seeds each", size, MUTED)]
    x0, x1 = (12, W - 12) if phone else (pad + 8, W - pad - 8)
    xa = lambda v: x0 + (v - 0.80) / 0.10 * (x1 - x0)
    per = QJ["j1"]["per_seed"]
    rows = [("Chunk probe", [per[k]["chunk_pooled_auc"] for k in sorted(per)], "0.861 mean"),
            ("Question-only probe", [per[k]["question_probe_pooled_auc"] for k in sorted(per)], "0.828 mean")]
    y = 54
    for label, vals, txt in rows:
        out.append(t(pad, y, label, size))
        out.append(t(W - pad, y, txt, size, INK, "end"))
        out.append(ticks(xa, y + 22, vals, ACCENT, 8))
        y += 64
    axis = y - 18
    out.append(f'<path d="M{x0} {axis}H{x1}" stroke="{INK}" stroke-opacity="0.35"/>')
    out += [t(xa(v), axis + 20, lab, size, MUTED, "middle") for v, lab in ((0.80, "0.8"), (0.85, "0.85"), (0.90, "0.9"))]
    y = axis + (56 if phone else 70)
    out.append(t(pad, y, "Chunk minus question-only, paired 95%", size, MUTED))
    y += 30
    lo_v, hi_v = -0.04, 0.10
    xd = lambda v: x0 + (v - lo_v) / (hi_v - lo_v) * (x1 - x0)
    top = y - 6
    bands_end = top + 140
    out.append(f'<rect x="{xd(-0.02):.1f}" y="{top}" width="{xd(0.02) - xd(-0.02):.1f}" height="{bands_end - top}" fill="#f0f4f6"/>')
    out.append(t((xd(-0.02) + xd(0.02)) / 2, bands_end - 6, "sealed margin", size - 2, MUTED, "middle"))
    labels = []
    for name, key in (("First judge" if phone else "First judge, sealed primary", "j1"), ("Second judge", "j2")):
        m = QJ[key]["seed_mean"]
        labels.append(t(pad, y + 10, name, size))
        my = y + 34
        out.append(f'<path d="M{xd(m["interval"]["lo"]):.1f} {my}H{xd(m["interval"]["hi"]):.1f}" stroke="{ACCENT}" stroke-width="6" stroke-linecap="round"/>')
        out.append(f'<circle cx="{xd(m["chunk_minus_question"]):.1f}" cy="{my}" r="7" fill="{ACCENT}"/>')
        txt = "0.033, 0.008 to 0.061" if key == "j1" else "0.064, 0.039 to 0.092"
        labels.append(t(W - pad, y + 10, txt, size, INK, "end"))
        y += 64
    axis2 = bands_end
    out.append(f'<path d="M{x0} {axis2}H{x1}" stroke="{INK}" stroke-opacity="0.35"/>')
    out.append(chance(xd(0), [top + 46, top + 110], 12))
    out += [t(xd(v), axis2 + 20, lab, size, MUTED, "middle") for v, lab in ((-0.02, "-0.02"), (0, "0"), (0.02, "0.02"))]
    out.append(t(x1, axis2 + 20, "chunk higher", size, MUTED, "end"))
    H = axis2 + 30
    cls = ' class="chart-phone"' if phone else ""
    return f'<svg{cls} viewBox="0 0 {W} {H:.0f}" role="img" aria-label="{Q_ARIA}">{"".join(out)}<g>{"".join(labels)}</g></svg>'


# Early exit: the token saving at threshold 0.85, then the accuracy differences at the same saving
E = A8["last_real_token"]
T85 = E["thresholds"]["0.85"]
SAVE, SAVE_IV = T85["point"]["probe_saving"], T85["intervals"]["0"]["probe_saving"]
EP = E["endpoints"]
GEN = R1["R1-d"]["thresholds"]["0.85"]
GEN_SAVE, GEN_IV = GEN["point"]["saving"], GEN["intervals"]["saving"]
EXIT_ROWS = [("Probe minus question-only rule", "E8-1", "-0.002, -0.025 to 0.020"),
             ("Probe minus fixed chunk count", "E8-2", "-0.001, -0.029 to 0.025")]
EXIT_ARIA = ("A bar for all tokens up to the last labeled chunk, with the share the probe's rule saves at threshold 0.85 marked at its end: "
             "0.152, interval 0.124 to 0.185; a second bar for all tokens to the end of generation: 0.201 saved, 0.166 to 0.241. Below, accuracy differences at the same saving on an axis centred on 0: probe minus "
             "question-only rule -0.002 from -0.025 to 0.020; probe minus fixed chunk count -0.001 from -0.029 to 0.025")


EXIT_ARIA_PHONE = ("A bar for all tokens up to the last labeled chunk, with the share the probe's rule saves at threshold 0.85: 0.152, "
                   "interval 0.124 to 0.185; a second bar for all tokens to the end of generation: 0.201 saved, 0.166 to 0.241")


def exit_chart(W, size, phone):
    pad = 0 if phone else 24
    out = []
    bx0, bx1 = pad, W - pad
    bw = bx1 - bx0
    y = 44
    bars = (("Tokens to the last labeled chunk" if phone else "Tokens up to the last labeled chunk, threshold 0.85", SAVE, SAVE_IV, "0.152 saved, 0.124 to 0.185"),
            ("Tokens to the end of generation" if phone else "Tokens to the end of generation, threshold 0.85", GEN_SAVE, GEN_IV, "0.201 saved, 0.166 to 0.241"))
    for k, (title, save, iv, txt) in enumerate(bars):
        out.append(t(pad, y - 26, title, size, MUTED))
        cut = bx1 - save * bw
        out.append(f'<rect x="{bx0}" y="{y}" width="{cut - bx0 - 3:.1f}" height="28" rx="4" fill="{SURFACE}" stroke="{INK}" stroke-opacity="0.35"/>')
        out.append(f'<rect x="{cut:.1f}" y="{y}" width="{bx1 - cut:.1f}" height="28" rx="4" fill="{ACCENT}"/>')
        lo_x, hi_x = bx1 - iv["hi"] * bw, bx1 - iv["lo"] * bw
        out.append(f'<path d="M{lo_x:.1f} {y + 40}H{hi_x:.1f}M{lo_x:.1f} {y + 34}V{y + 46}M{hi_x:.1f} {y + 34}V{y + 46}" stroke="{INK}" stroke-width="2"/>')
        if k == 0:
            out.append(t(bx0 + 12, y + 19, "tokens read", size, INK))
        out.append(t(bx0, y + 46, txt, size, INK))
        y += 104
    y -= 24
    if phone:
        # phones print the two accuracy differences as fact rows beside the chart, so the section keeps under 1.5 screens
        return f'<svg class="chart-phone" viewBox="0 0 {W} {y - 26:.0f}" role="img" aria-label="{EXIT_ARIA_PHONE}">{"".join(out)}</svg>'
    x0, x1 = (12, W - 12) if phone else (pad + 8, W - pad - 8)
    span = 0.04
    x = lambda v: (x0 + x1) / 2 + v / span * (x1 - x0) / 2
    out.append(t(pad, y, "Accuracy difference at the same saving", size, MUTED))
    y += 36
    top = y - 18
    labels = []
    for label, key, txt in EXIT_ROWS:
        ep = EP[key]
        labels.append(t(pad, y, label, size))
        my = y + 20
        out.append(f'<path d="M{x(ep["interval"]["lo"]):.1f} {my}H{x(ep["interval"]["hi"]):.1f}" stroke="{OCHRE}" stroke-width="6" stroke-linecap="round"/>')
        out.append(f'<circle cx="{x(ep["point"]):.1f}" cy="{my}" r="7" fill="{OCHRE}"/>')
        labels.append(t(W - pad, y, txt, size, INK, "end") if not phone else t(W, y + 44, txt, size, INK, "end"))
        y += 66 if not phone else 74
    axis = y - 12
    out.append(f'<path d="M{x0} {axis}H{x1}" stroke="{INK}" stroke-opacity="0.35"/>')
    out.append(chance(x(0), [top + 38 + k * (66 if not phone else 74) for k in range(len(EXIT_ROWS))] + [axis - 10], 12))
    out.append(t(x(0), axis + 20, "0", size, MUTED, "middle"))
    out.append(t(x0, axis + 20, "rule better", size, MUTED))
    out.append(t(x1, axis + 20, "probe better", size, MUTED, "end"))
    H = axis + 30
    cls = ' class="chart-phone"' if phone else ""
    return f'<svg{cls} viewBox="0 0 {W} {H:.0f}" role="img" aria-label="{EXIT_ARIA}"><g class="lbl">{"".join(labels)}</g>{"".join(out)}</svg>'


def put(html, name, svg_wide, svg_phone, label):
    block = f'<!--chart:{name}--><div class="chart-scroll" role="region" tabindex="0" aria-label="{label}">{svg_wide}</div>{svg_phone}<!--/chart:{name}-->'
    pat = re.compile(rf"<!--chart:{name}-->.*?<!--/chart:{name}-->", re.S)
    assert pat.search(html), f"marker chart:{name} missing in index.html"
    return pat.sub(lambda m: block, html)


def main():
    path = SITE / "index.html"
    html = path.read_text()
    html = put(html, "rail", rail_wide(), rail_phone(), "Interval chart of six probes, scrolls sideways on small screens")
    html = put(html, "judge", judge_chart(560, 15, False), judge_chart(300, 14, True), "Chart of the two judges, scrolls sideways on small screens")
    html = put(html, "qprobe", qprobe_chart(560, 15, False), qprobe_chart(300, 14, True), "Chart of the chunk probe against the question-only probe, scrolls sideways on small screens")
    html = put(html, "exit", exit_chart(560, 15, False), exit_chart(300, 14, True), "Early-exit chart, scrolls sideways on small screens")
    backed = set()
    for c in json.loads((PKG / "claims.json").read_text())["claims"]:
        for v in c["display_values"]:
            backed.update(re.findall(r"\d[\d,]*(?:\.\d+)?", str(v)))
    structural = {"0.4", "0.7", "1.0", "0.8", "0.9"}  # axis ticks
    bad = sorted({tok.lstrip("-") for tok in LABELS} - backed - structural)
    assert not bad, f"chart labels not in claims.json display_values: {bad}"
    path.write_text(html)
    print("charts written: rail, judge, qprobe, exit;", len(LABELS), "printed numbers, all in claims.json or axis ticks")


if __name__ == "__main__":
    main()
