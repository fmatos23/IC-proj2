#!/usr/bin/env python3
"""Figure of the report (Part III): average rate-distortion curves.

Reads results/lossy_rd_kodak.json ((bpp, PSNR) points of rd_compare.py on the
24 original Kodak images) and averages the PSNR at fixed bit rates, only where
every image is covered by every codec.
Usage: python3 experiments/plot_rd.py OUT.pdf
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from rd_compare import interp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STYLE = {"ours": ("nosso", "#257de0", "o", "-"), "jpeg": ("JPEG", "#f47230", "s", "--"),
         "jpeg2000": ("JPEG 2000", "#00b894", "^", "-.")}

data = json.load(open(os.path.join(ROOT, "results", "lossy_rd_kodak.json")))
data["colour"]["jpeg"] = data["colour"].pop("jpeg 4:4:4")
plt.rcParams.update({"font.size": 9})
fig, axes = plt.subplots(1, 2, figsize=(7, 2.7))
for ax, key, title in ((axes[0], "gray", "Cinzento"), (axes[1], "colour", "Cores")):
    xs, ys = [], {k: [] for k in STYLE}
    for t in np.arange(0.25, 4.01, 0.25):
        vals = {k: [interp(p, t) for p in data[key][k].values()] for k in STYLE}
        if any(v is None for vs in vals.values() for v in vs):
            continue
        xs.append(t)
        for k in STYLE:
            ys[k].append(np.mean(vals[k]))
    print(key, "bpp", xs[0], "-", xs[-1])
    for k, (name, col, mk, ls) in STYLE.items():
        ax.plot(xs, ys[k], color=col, marker=mk, ls=ls, lw=1.6, ms=4, label=name)
    ax.set_title(title, fontsize=9)
    ax.set_xlabel("bits por píxel")
    ax.grid(color="#e4e4e4", lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
axes[0].set_ylabel("PSNR médio (dB)")
axes[0].legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(sys.argv[1])
