#!/usr/bin/env python3
"""Render plant stages to a PNG without opening a window: preview.py OUT.png (needs node + Pillow)."""
import json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw

week = [{"repo": "alpha", "commits": 12}, {"repo": "beta", "commits": 6}, {"repo": "gamma", "commits": 3}]
states = [(0, 1), (.08, 1), (.25, 1), (.5, 1), (.75, 1), (.95, 1), (.75, .6), (.75, .3), (.75, 0)]
states = [{"growth": g, "health": h, "week": week} for g, h in states]
if len(sys.argv) > 2:
    states = [json.loads(Path(sys.argv[2]).read_text())]
js = (Path(__file__).parent.parent / "plant.js").read_text()
js += f"\nconsole.log(JSON.stringify({{W,H,f:{json.dumps(states)}.map(s=>render(s,1))}}))"
d = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
S = 4
img = Image.new("RGB", (d["W"] * S * min(5, len(states)), d["H"] * S * ((len(states) + 4) // 5)), "#26324a")
draw = ImageDraw.Draw(img)
for i, runs in enumerate(d["f"]):
    ox, oy = i % 5 * d["W"] * S, i // 5 * d["H"] * S
    for x, y, w, c in runs:
        draw.rectangle([ox + x * S, oy + y * S, ox + (x + w) * S - 1, oy + y * S + S - 1], fill=c)
img.save(sys.argv[1])
