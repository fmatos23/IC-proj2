#!/usr/bin/env python3
"""Ablation: size of every image with each part of the codec turned off.

Runs bin/img_lossless_enc -v with IC_TUNE set to each configuration and
prints the mean bpp of each set relative to the default configuration.

Usage: python3 scripts/ablation.py OUT.csv SET_NAME=DIR [SET_NAME=DIR ...]
       (each DIR holds imgs-pgm8/, imgs-ppm/, imgs-raw16/ like the benchmark)
"""
import csv
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ENC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin", "img_lossless_enc")

PRED_NAMES = {0: "W", 1: "N", 3: "W+N-NW", 5: "NLMS fast", 6: "W+NE-N", 8: "2N-NN",
              9: "cross W", 10: "cross N", 11: "NLMS slow"}
DEFAULT_MASK = 0xF6B

CONFIGS = [("default", "")]
for bit, name in PRED_NAMES.items():
    CONFIGS.append((f"no predictor {name}", f"predMask={DEFAULT_MASK & ~(1 << bit)}"))
CONFIGS += [
    ("no cascade", "cascade=0"),
    ("no mixing (1 model)", "mix=0"),
    ("no texture model", "tex=0,texSign=0"),
    ("texture model not for sign", "texSign=0"),
    ("no fraction in sign ctx", "signFrac=0"),
    ("no fraction in zero ctx", "zeroFrac=0"),
    ("coarse activity (1/octave)", "fineQ=0"),
    ("no residuals in activity", "wErr=0"),
    ("no ch0 residual in ctx", "wCross=0"),
    ("no spread in activity", "wSpreadQ=0"),
    ("no match model", "match=0"),
    ("no 2nd match candidate", "matchAlt=0"),
    ("no miss models", "missModels=0"),
]


def files(d):
    out = []
    for sub in ("imgs-pgm8", "imgs-ppm", "imgs-raw16"):
        p = os.path.join(d, sub)
        if os.path.isdir(p):
            out += [os.path.join(p, f) for f in sorted(os.listdir(p)) if not f.startswith(".") and os.path.isfile(os.path.join(p, f))]
    return out


def bits(path, tune):
    args = [ENC, "-v"]
    m = re.search(r"u(8|16)(be|le)?-1x(\d+)x(\d+)\.raw$", path)
    if m:
        args += ["-rows", m.group(3), "-cols", m.group(4), "-bpp", m.group(1), "-" + (m.group(2) or "be")]
    out = f"/tmp/abl_{os.getpid()}_{abs(hash((path, tune)))}.ill"
    env = dict(os.environ, IC_TUNE=tune) if tune else dict(os.environ)
    r = subprocess.run(args + [path, out], env=env, capture_output=True, text=True)
    os.remove(out)
    m = re.search(r"file\s+\S+\s+([0-9.]+)", r.stdout + r.stderr)
    if not m:
        raise RuntimeError(f"no size for {path}: {r.stderr[-300:]}")
    return float(m.group(1))


def main():
    out_csv = sys.argv[1]
    sets = [a.split("=", 1) for a in sys.argv[2:]]
    jobs = [(s, f) for s, d in sets for f in files(d)]
    rows = []
    with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
        for name, tune in CONFIGS:
            res = list(ex.map(lambda j: bits(j[1], tune), jobs))
            for (s, f), b in zip(jobs, res):
                rows.append({"config": name, "tune": tune, "set": s, "image": os.path.basename(f), "bpp": b})
            print(name, flush=True)
    with open(out_csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    base = {(r["set"], r["image"]): r["bpp"] for r in rows if r["config"] == "default"}
    names = [s for s, _ in sets]
    print("%-30s" % "config" + "".join("%12s" % n for n in names) + "  worse/total")
    for name, _ in CONFIGS:
        line, worse, tot = "%-30s" % name, 0, 0
        for s in names:
            rs = [r for r in rows if r["config"] == name and r["set"] == s]
            a = sum(r["bpp"] for r in rs) / len(rs)
            b = sum(base[(s, r["image"])] for r in rs) / len(rs)
            line += "%+11.2f%%" % (100 * (a / b - 1))
            worse += sum(1 for r in rs if r["bpp"] > base[(s, r["image"])] + 1e-9)
            tot += len(rs)
        print(line + "  %d/%d" % (worse, tot))


if __name__ == "__main__":
    main()
