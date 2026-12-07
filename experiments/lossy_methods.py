#!/usr/bin/env python3
"""Part III, design experiment: which lossy method gives the best rate-distortion?

Compares, on grey-level images, three classic approaches, each in a simple
"textbook" form, with the SAME entropy estimate (so that only the method
changes), and the real JPEG (libjpeg-turbo) and JPEG 2000 (OpenJPEG through
ImageMagick) codecs as references:

  dpcm     predictive coding (JPEG-LS MED predictor) with a uniform quantizer of
           odd step 2d+1 on the prediction residual, predicting from the
           RECONSTRUCTED pixels (max error = d, "near-lossless").
  dct      8x8 orthonormal DCT, the same uniform quantizer step on every
           coefficient (best for PSNR), DC coded as a difference to the left block.
  wavelet  CDF 9/7 lifting wavelet (the JPEG 2000 lossy filter), 5 levels,
           uniform quantizer with the step scaled by each subband's gain.

Bit rate of our methods = adaptive-free estimate: zeroth-order entropy of the
quantized symbols inside a few context classes, plus 12 bits per distinct symbol
and class for the model (an arithmetic coder gets close to this). Each method
gets one simple context (local activity / coefficient position / neighbours
non-zero). PSNR is measured on the 8-bit reconstruction.

Usage: python3 experiments/lossy_methods.py imgs-pgm8/*.pgm > results/lossy_methods.md
"""
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

# ----------------------------------------------------------------------------
# helpers


def psnr(a, b):
    mse = np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2)
    return 99.0 if mse == 0 else 10 * np.log10(255.0 ** 2 / mse)


def entropy_bits(symbols, classes):
    """Zeroth-order entropy of `symbols` inside each class + model cost."""
    symbols = np.asarray(symbols).ravel()
    classes = np.asarray(classes).ravel()
    total = 0.0
    for c in np.unique(classes):
        s = symbols[classes == c]
        _, cnt = np.unique(s, return_counts=True)
        p = cnt / cnt.sum()
        total += -(cnt * np.log2(p)).sum() + 12 * len(cnt)
    return total


# ----------------------------------------------------------------------------
# 1. DPCM (predictive coding with quantized residual)


def dpcm(img, d):
    h, w = img.shape
    step = 2 * d + 1
    x = img.astype(np.int64).tolist()
    rec = [[0] * w for _ in range(h)]
    q = [[0] * w for _ in range(h)]
    ctx = [[0] * w for _ in range(h)]
    th = (0, 2, 6, 14, 30)
    for i in range(h):
        xi, ri, qi, ci = x[i], rec[i], q[i], ctx[i]
        up = rec[i - 1] if i else None
        for j in range(w):
            if i == 0:
                pred = ri[j - 1] if j else 128
                act = 0
            elif j == 0:
                pred = up[0]
                act = 0
            else:
                W, N, NW = ri[j - 1], up[j], up[j - 1]
                NE = up[j + 1] if j + 1 < w else N
                mx, mn = (W, N) if W > N else (N, W)
                pred = mn if NW >= mx else (mx if NW <= mn else W + N - NW)
                g = abs(W - NW) + abs(N - NW) + abs(NE - N)
                act = sum(g > t for t in th)
            e = xi[j] - pred
            qv = (e + d) // step if e >= 0 else -((-e + d) // step)
            r = pred + qv * step
            r = 0 if r < 0 else (255 if r > 255 else r)
            ri[j], qi[j], ci[j] = r, qv, act
    return entropy_bits(q, ctx), np.array(rec, dtype=np.uint8)


# ----------------------------------------------------------------------------
# 2. 8x8 DCT


def _dct_matrix(n=8):
    k = np.arange(n)
    m = np.cos(np.pi * (2 * k[None, :] + 1) * k[:, None] / (2 * n)) * np.sqrt(2 / n)
    m[0] /= np.sqrt(2)
    return m


C8 = _dct_matrix()


def dct(img, step):
    h, w = img.shape
    H, W = -(-h // 8) * 8, -(-w // 8) * 8
    x = np.pad(img.astype(np.float64) - 128, ((0, H - h), (0, W - w)), mode="edge")
    b = x.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3)  # blocks
    coef = np.einsum("ij,abjk,lk->abil", C8, b, C8)
    q = np.round(coef / step).astype(np.int64)
    # symbols: DC as difference to the left block, AC as they are
    sym = q.copy()
    sym[:, 1:, 0, 0] = q[:, 1:, 0, 0] - q[:, :-1, 0, 0]
    u, v = np.meshgrid(np.arange(8), np.arange(8), indexing="ij")
    band = np.minimum(u + v, 14)[None, None].repeat(q.shape[0], 0).repeat(q.shape[1], 1)
    left_nz = np.zeros_like(q)
    left_nz[:, 1:] = q[:, :-1] != 0  # same coefficient non-zero in the left block
    cls = band * 2 + left_nz
    cls[:, :, 0, 0] = 100  # DC class
    bits = entropy_bits(sym, cls)
    r = np.einsum("ji,abjk,kl->abil", C8, q * step, C8)
    r = r.transpose(0, 2, 1, 3).reshape(H, W)[:h, :w] + 128
    return bits, np.clip(np.round(r), 0, 255).astype(np.uint8)


# ----------------------------------------------------------------------------
# 3. CDF 9/7 wavelet (lifting)

A_, B_, C_, D_, K_ = -1.586134342, -0.05298011854, 0.8829110762, 0.4435068522, 1.149604398


def _lift_fwd(x):  # along axis 0
    s, d = x[0::2].copy(), x[1::2].copy()
    ns, nd = len(s), len(d)
    if nd == 0:
        return s, d
    iR = np.minimum(np.arange(nd) + 1, ns - 1)
    iL = np.minimum(np.maximum(np.arange(ns) - 1, 0), nd - 1)
    iC = np.minimum(np.arange(ns), nd - 1)
    d += A_ * (s[:nd] + s[iR])
    s += B_ * (d[iL] + d[iC])
    d += C_ * (s[:nd] + s[iR])
    s += D_ * (d[iL] + d[iC])
    return s / K_, d * K_


def _lift_inv(s, d):
    s, d = s * K_, d / K_
    ns, nd = len(s), len(d)
    if nd:
        iR = np.minimum(np.arange(nd) + 1, ns - 1)
        iL = np.minimum(np.maximum(np.arange(ns) - 1, 0), nd - 1)
        iC = np.minimum(np.arange(ns), nd - 1)
        s -= D_ * (d[iL] + d[iC])
        d -= C_ * (s[:nd] + s[iR])
        s -= B_ * (d[iL] + d[iC])
        d -= A_ * (s[:nd] + s[iR])
    x = np.empty((ns + nd,) + s.shape[1:])
    x[0::2], x[1::2] = s, d
    return x


def wt_fwd(x, levels):
    x = x.copy()
    h, w = x.shape
    for _ in range(levels):
        s, d = _lift_fwd(x[:h, :w])  # columns
        x[:h, :w] = np.vstack([s, d])
        s, d = _lift_fwd(x[:h, :w].T)  # rows
        x[:h, :w] = np.vstack([s, d]).T
        h, w = (h + 1) // 2, (w + 1) // 2
    return x


def wt_inv(x, levels):
    x = x.copy()
    sizes = []
    h, w = x.shape
    for _ in range(levels):
        sizes.append((h, w))
        h, w = (h + 1) // 2, (w + 1) // 2
    for h, w in reversed(sizes):
        hs, ws = (h + 1) // 2, (w + 1) // 2
        x[:h, :w] = _lift_inv(x[:h, :ws].T, x[:h, ws:w].T).T  # rows
        x[:h, :w] = _lift_inv(x[:hs, :w], x[hs:h, :w])  # columns
    return x


def subband_map(h, w, levels):
    """Id of the subband of each coefficient (0 = final LL)."""
    m = np.zeros((h, w), dtype=np.int64)
    sid = 1
    for _ in range(levels):
        hs, ws = (h + 1) // 2, (w + 1) // 2
        m[:hs, ws:w] = sid
        m[hs:h, :ws] = sid + 1
        m[hs:h, ws:w] = sid + 2
        sid += 3
        h, w = hs, ws
    m[:h, :w] = 0
    return m


_gain_cache = {}


def subband_gains(h, w, levels):
    """Norm of the synthesis basis function of each subband (for step scaling)."""
    key = (h, w, levels)
    if key not in _gain_cache:
        m = subband_map(h, w, levels)
        g = {}
        for b in np.unique(m):
            ys, xs = np.nonzero(m == b)
            k = len(ys) // 2
            z = np.zeros((h, w))
            z[ys[k], xs[k]] = 1.0
            g[b] = np.sqrt((wt_inv(z, levels) ** 2).sum())
        _gain_cache[key] = (m, g)
    return _gain_cache[key]


def wavelet(img, step, levels=5):
    h, w = img.shape
    m, g = subband_gains(h, w, levels)
    c = wt_fwd(img.astype(np.float64) - 128, levels)
    stepmap = np.vectorize(lambda b: step / g[b])(m)
    q = np.round(c / stepmap).astype(np.int64)
    # context: number of non-zero causal neighbours (W, N) in the same subband
    nz = (q != 0).astype(np.int64)
    ctx = np.zeros_like(q)
    ctx[:, 1:] += nz[:, :-1] * (m[:, 1:] == m[:, :-1])
    ctx[1:, :] += nz[:-1, :] * (m[1:, :] == m[:-1, :])
    bits = entropy_bits(q, m * 3 + ctx)
    r = wt_inv(q * stepmap, levels) + 128
    return bits, np.clip(np.round(r), 0, 255).astype(np.uint8)


# ----------------------------------------------------------------------------
# reference codecs


def run_jpeg(path, img, quality, tmp):
    out = os.path.join(tmp, "x.jpg")
    subprocess.run(["cjpeg", "-quality", str(quality), "-optimize", "-outfile", out, path], check=True)
    dec = os.path.join(tmp, "x.pgm")
    subprocess.run(["djpeg", "-pnm", "-outfile", dec, out], check=True)
    return os.path.getsize(out) * 8, np.array(Image.open(dec))


def run_jp2(path, img, ratio, tmp):
    out = os.path.join(tmp, "x.jp2")
    subprocess.run(["convert", path, "-define", f"jp2:rate={ratio}", out], check=True)
    dec = os.path.join(tmp, "y.pgm")
    subprocess.run(["convert", out, dec], check=True)
    return os.path.getsize(out) * 8, np.array(Image.open(dec))


# ----------------------------------------------------------------------------

METHODS = {
    "dpcm": (dpcm, [0, 1, 2, 3, 4, 6, 8, 11, 15, 20, 28, 40, 60]),
    "dct": (dct, [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128]),
    "wavelet": (wavelet, [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128]),
    "jpeg": (run_jpeg, [2, 5, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 98, 100]),
    "jpeg2000": (run_jp2, [2.2, 2.5, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 128]),
}
TARGETS = [0.25, 0.5, 1.0, 1.5, 2.0, 3.0]


def interp_psnr(curve, bpp):
    # lossless points (infinite PSNR, stored as 99) would distort the interpolation
    pts = sorted(p for p in curve if p[1] < 99)
    xs = np.array([p[0] for p in pts])
    ys = np.array([p[1] for p in pts])
    if bpp < xs.min() or bpp > xs.max():
        return None
    return float(np.interp(bpp, xs, ys))


def main(paths):
    curves = {}  # (image, method) -> [(bpp, psnr)]
    with tempfile.TemporaryDirectory() as tmp:
        for path in paths:
            img = np.array(Image.open(path))
            name = os.path.splitext(os.path.basename(path))[0]
            npx = img.size
            for meth, (fn, params) in METHODS.items():
                pts = []
                for p in params:
                    if meth in ("jpeg", "jpeg2000"):
                        bits, rec = fn(path, img, p, tmp)
                    else:
                        bits, rec = fn(img, p)
                    pts.append((bits / npx, psnr(img, rec), p))
                curves[(name, meth)] = pts
                print(f"{name:24s} {meth:9s} " + "  ".join(f"{b:.2f}/{q:.1f}" for b, q, _ in pts),
                      file=sys.stderr, flush=True)

    names = sorted({k[0] for k in curves})
    import json
    with open(os.environ.get("CURVES_JSON", "/dev/null"), "w") as f:
        json.dump({f"{n}|{m}": v for (n, m), v in curves.items()}, f)

    def at(n, m, t):
        return interp_psnr([(b, q) for b, q, _ in curves[(n, m)]], t)

    print("# Parte III: comparação de métodos com perdas\n")
    print("Os nossos três métodos (dpcm, dct, wavelet) usam a MESMA estimativa de entropia, "
          "para só o método mudar; JPEG e JPEG 2000 são ficheiros reais.\n")
    print("## Diferença de PSNR face ao JPEG, no mesmo débito (dB; positivo = melhor que o JPEG)\n")
    print("Para cada imagem e débito: PSNR(método) − PSNR(JPEG), interpolados nas curvas; média das "
          "imagens em que os dois têm esse débito. Entre parênteses: nº de imagens.\n")
    print("| Método | " + " | ".join(f"{t} bpp" for t in TARGETS) + " |")
    print("|---|" + "---|" * len(TARGETS))
    for meth in METHODS:
        if meth == "jpeg":
            continue
        row = []
        for t in TARGETS:
            dif = [at(n, meth, t) - at(n, "jpeg", t) for n in names
                   if at(n, meth, t) is not None and at(n, "jpeg", t) is not None]
            row.append(f"{np.mean(dif):+.2f} ({len(dif)})" if dif else "não chega")
        print(f"| {meth} | " + " | ".join(row) + " |")
    print("\n## PSNR absoluto (dB), só imagens em que TODOS os métodos têm esse débito\n")
    print("| Débito | nº imagens | " + " | ".join(METHODS) + " |")
    print("|---|---|" + "---|" * len(METHODS))
    for t in TARGETS:
        common = [n for n in names if all(at(n, m, t) is not None for m in METHODS)]
        if not common:
            print(f"| {t} bpp | 0 | " + " | ".join("—" for _ in METHODS) + " |")
            continue
        vals = [np.mean([at(n, m, t) for n in common]) for m in METHODS]
        best = max(vals)
        cells = [f"**{v:.2f}**" if v == best else f"{v:.2f}" for v in vals]
        print(f"| {t} bpp | {len(common)} | " + " | ".join(cells) + " |")
    print()
    print("## Curvas por imagem (bpp / PSNR / parâmetro)\n")
    for n in names:
        print(f"### {n}\n")
        for meth in METHODS:
            print(f"- **{meth}**: " + ", ".join(f"{b:.3f}/{q:.2f}/{p}" for b, q, p in curves[(n, meth)]))
        print()


if __name__ == "__main__":
    main(sys.argv[1:])
