#!/usr/bin/env python3
"""Part III: rate-distortion comparison of img_lossy_enc with JPEG and JPEG 2000.

For each image and each codec, several quality settings are run; the PSNR at
fixed bit rates (bits per pixel) is found by linear interpolation of each
curve, then averaged over the images. PSNR uses the MSE over all the samples
(all channels), like the "all" line of img_cmp.

Usage:
  python3 experiments/rd_compare.py [--ours "extra encoder options"]... images...
Each --ours adds one variant of our codec (e.g. --ours "" --ours "-nocolor").
Set CURVES_JSON=file to also save every (bpp, psnr) point.
"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(ROOT, "bin")
TARGETS = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]
OUR_Q = [1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 90]
JPEG_Q = [2, 5, 10, 20, 30, 40, 50, 60, 70, 80, 85, 90, 95, 98, 100]
JP2_RATIO = [2.5, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96]


def load(path):
    return np.array(Image.open(path)).astype(np.float64)


def psnr(a, b, peak=255.0):
    mse = np.mean((a - b) ** 2)
    return 99.0 if mse == 0 else 10 * np.log10(peak * peak / mse)


def run_ours(path, q, tmp, opts):
    c, d = os.path.join(tmp, "o.ily"), os.path.join(tmp, "o" + os.path.splitext(path)[1])
    subprocess.run([os.path.join(BIN, "img_lossy_enc"), *opts.split(), "-q", str(q), path, c], check=True)
    subprocess.run([os.path.join(BIN, "img_lossy_dec"), c, d], check=True)
    return os.path.getsize(c) * 8, load(d)


def run_jpeg(path, q, tmp, sample):
    c, d = os.path.join(tmp, "x.jpg"), os.path.join(tmp, "x" + os.path.splitext(path)[1])
    subprocess.run(["cjpeg", "-quality", str(q), "-sample", sample, "-optimize", "-outfile", c, path], check=True,
                   stderr=subprocess.DEVNULL)
    subprocess.run(["djpeg", "-pnm", "-outfile", d, c], check=True)
    return os.path.getsize(c) * 8, load(d)


def run_jp2(path, r, tmp, _):
    c, d = os.path.join(tmp, "x.jp2"), os.path.join(tmp, "y" + os.path.splitext(path)[1])
    subprocess.run(["convert", path, "-define", f"jp2:rate={r}", c], check=True)
    subprocess.run(["convert", c, d], check=True)
    return os.path.getsize(c) * 8, load(d)


def interp(points, bpp):
    pts = sorted(p for p in points if p[1] < 99)
    xs = [p[0] for p in pts]
    if not xs or bpp < xs[0] or bpp > xs[-1]:
        return None
    return float(np.interp(bpp, xs, [p[1] for p in pts]))


def main(args):
    variants = []
    while args and args[0] == "--ours":
        variants.append(args[1])
        args = args[2:]
    if not variants:
        variants = [""]
    codecs = [(f"ours {v}".strip(), run_ours, OUR_Q, v) for v in variants]
    # cjpeg halves the chroma resolution by default (4:2:0), which lowers its
    # PSNR except at low rates: for colour images both modes are measured.
    colour = load(args[0]).ndim == 3
    codecs += [("jpeg 4:2:0", run_jpeg, JPEG_Q, "2x2")] if colour else []
    codecs += [("jpeg 4:4:4" if colour else "jpeg", run_jpeg, JPEG_Q, "1x1"), ("jpeg2000", run_jp2, JP2_RATIO, None)]

    curves = {name: {} for name, *_ in codecs}
    with tempfile.TemporaryDirectory() as tmp:
        for path in args:
            orig = load(path)
            pixels = orig.shape[0] * orig.shape[1]
            for name, fn, settings, opt in codecs:
                pts = []
                for s in settings:
                    bits, rec = fn(path, s, tmp, opt)
                    pts.append((bits / pixels, psnr(orig, rec)))
                curves[name][os.path.basename(path)] = pts
            print(f"done {path}", file=sys.stderr)

    if os.environ.get("CURVES_JSON"):
        with open(os.environ["CURVES_JSON"], "w") as f:
            json.dump(curves, f)

    names = [n for n, *_ in codecs]
    print(f"Average PSNR (dB) over {len(args)} images at fixed bit rates "
          "(only images where every codec reaches that rate)\n")
    print("| bpp | " + " | ".join(names) + " |")
    print("|---" * (len(names) + 1) + "|")
    for t in TARGETS:
        rows = []
        for img in curves[names[0]]:
            vals = [interp(curves[n][img], t) for n in names]
            if all(v is not None for v in vals):
                rows.append(vals)
        if rows:
            avg = np.mean(rows, axis=0)
            print(f"| {t} | " + " | ".join(f"{v:.2f}" for v in avg) + f" |  ({len(rows)} images)")


if __name__ == "__main__":
    main(sys.argv[1:])
