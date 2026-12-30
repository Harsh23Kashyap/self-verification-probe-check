"""Draws the hero window's ground: the trace ladder of the 144 mixed traces, as an inline SVG snippet.

Reads public/data.json (written by project_data.py from validated results) and writes
build/hero-ground.svg, which vite.config.ts inlines into the hero window at build time (inline, so the
picture costs no request and follows the theme through CSS classes). One column per mixed trace,
sorted by its mean probe score; each chunk is a dot at its probe score, filled when right and a ring
when wrong. No text, so the picture carries no number of its own.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
W, H, PAD = 1440, 520, 24


def main() -> None:
    data = json.loads((HERE / "public" / "data.json").read_text())
    mixed = [t for t in data["traces"] if t["mixed"]]
    assert len(mixed) == 144, len(mixed)
    mixed.sort(key=lambda t: (sum(c["probe"] for c in t["chunks"]) / len(t["chunks"]), t["id"]))
    dx = (W - 2 * PAD) / len(mixed)
    cols, right, wrong = [], [], []
    for k, t in enumerate(mixed):
        x = round(PAD + (k + 0.5) * dx)
        cols.append(f"M{x} {PAD}V{H - PAD}")
        for ch in t["chunks"]:
            y = round(PAD + (1 - ch["probe"]) * (H - 2 * PAD))
            (right if ch["label"] else wrong).append(f"M{x} {y}h0")
    svg = (f'<svg class="hw-ground" viewBox="0 0 {W} {H}" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
           f'<path class="hw-ground__col" d="{"".join(cols)}"/>'
           f'<path class="hw-ground__right" d="{"".join(right)}"/>'
           f'<path class="hw-ground__wrong" d="{"".join(wrong)}"/>'
           f'<path class="hw-ground__hole" d="{"".join(wrong)}"/></svg>')
    (HERE / "build" / "hero-ground.svg").write_text(svg)
    print(f"hero-ground.svg: {len(mixed)} traces, {len(right)} right and {len(wrong)} wrong chunks, {len(svg)} bytes")


if __name__ == "__main__":
    main()
