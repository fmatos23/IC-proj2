#!/usr/bin/env python3
"""Part III: compression/decompression time and memory of img_lossy_enc/dec
compared with JPEG (libjpeg-turbo), JPEG 2000 (OpenJPEG) and JPEG-XL (libjxl),
at the same rate.

For each image and each quality of our codec, the other codecs are tuned to
the same number of bits per pixel (JPEG: quality; JPEG 2000: compression
ratio; JPEG-XL: distance, by bisection), then every encoder and decoder is
timed (CPU time user+sys, minimum of 3 runs, one thread) and its peak memory
measured (max RSS, /usr/bin/time). PSNR is computed with bin/img_cmp.

Needs: cjpeg/djpeg, opj_compress/opj_decompress, cjxl/djxl.
Usage: python3 experiments/lossy_speed.py OUT.md [-q 50 75] images...
"""
import os
import platform
import re
import statistics
import subprocess
import sys
import tempfile

BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin")
ENV = dict(os.environ, OPJ_NUM_THREADS="1")


def run(cmd):
    r = subprocess.run(["/usr/bin/time", "-f", "%U %S %M"] + cmd, capture_output=True, text=True, env=ENV)
    if r.returncode != 0:
        raise RuntimeError(" ".join(cmd) + ": " + r.stderr[-300:])
    u, s, m = r.stderr.strip().split("\n")[-1].split()
    return float(u) + float(s), int(m)


def timed(cmd, reps=3):
    res = [run(cmd) for _ in range(reps)]
    t, m = min(t for t, _ in res), max(m for _, m in res)
    if t < 0.2:  # too short for the 10 ms clock: time a batch of runs
        n = 50 if t < 0.02 else 10
        loop = "for i in $(seq %d); do %s >/dev/null 2>&1 || exit 1; done" % (n, " ".join("'%s'" % a for a in cmd))
        t = min(run(["sh", "-c", loop])[0] for _ in range(2)) / n
    return t, m


def psnr(orig, dec):
    out = subprocess.run([os.path.join(BIN, "img_cmp"), orig, dec], capture_output=True, text=True).stdout
    last = [l for l in out.strip().split("\n") if l.strip()][-1].split()
    return float(last[-1]) if last[-1] != "inf" else float("inf")


def tool_versions():
    def first(cmd, pat):
        r = subprocess.run(cmd, capture_output=True, text=True)
        m = re.search(pat, r.stdout + r.stderr)
        return m.group(1) if m else "?"
    cpu = "?"
    with open("/proc/cpuinfo") as f:
        for l in f:
            if l.startswith("model name"):
                cpu = l.split(":", 1)[1].strip()
                break
    return (cpu, platform.system() + " " + platform.release(),
            first(["cjpeg", "-version"], r"version\s+(\S+)"),
            first(["opj_compress", "-h"], r"library v?([0-9][0-9.]*[0-9])"),
            first(["cjxl", "--version"], r"cjxl v?(\S+)"))


def pnm_info(path):
    with open(path, "rb") as f:
        head = re.sub(rb"#[^\n]*", b"", f.read(512))
    toks = re.findall(rb"\S+", head)
    return int(toks[1]), int(toks[2]), 3 if toks[0] == b"P6" else 1


def main():
    args = sys.argv[1:]
    out_md = args.pop(0)
    qs = [50, 75]
    if args and args[0] == "-q":
        args.pop(0)
        qs = []
        while args and args[0].isdigit():
            qs.append(int(args.pop(0)))
    images = args
    tmp = tempfile.mkdtemp()
    rows = []  # (q, codec, image, bpp, psnr, enc_s, dec_s, enc_mb, dec_mb, pixels)
    for img in images:
        w, h, ch = pnm_info(img)
        px = w * h
        ext = ".ppm" if ch == 3 else ".pgm"
        for q in qs:
            c, d = os.path.join(tmp, "o.icy"), os.path.join(tmp, "o" + ext)
            te, me = timed([os.path.join(BIN, "img_lossy_enc"), "-q", str(q), img, c])
            td, md = timed([os.path.join(BIN, "img_lossy_dec"), c, d])
            target = 8.0 * os.path.getsize(c) / px
            rows.append((q, "nosso", img, target, psnr(img, d), te, td, me, md, px))

            # JPEG: quality with the closest rate
            jc, jd = os.path.join(tmp, "o.jpg"), os.path.join(tmp, "j" + ext)
            best = None
            for jq in range(5, 101):
                subprocess.run(["cjpeg", "-optimize", "-sample", "1x1", "-quality", str(jq), "-outfile", jc, img], check=True, capture_output=True)
                b = 8.0 * os.path.getsize(jc) / px
                if best is None or abs(b - target) < abs(best[1] - target):
                    best = (jq, b)
                if b > target * 1.3:
                    break
            te, me = timed(["cjpeg", "-optimize", "-sample", "1x1", "-quality", str(best[0]), "-outfile", jc, img])
            td, md = timed(["djpeg", "-pnm", "-outfile", jd, jc])
            rows.append((q, "JPEG", img, 8.0 * os.path.getsize(jc) / px, psnr(img, jd), te, td, me, md, px))

            # JPEG 2000: the rate is set directly
            kc, kd = os.path.join(tmp, "o.j2k"), os.path.join(tmp, "k" + ext)
            ratio = 8.0 * ch / target
            te, me = timed(["opj_compress", "-i", img, "-o", kc, "-r", "%.4f" % ratio])
            td, md = timed(["opj_decompress", "-i", kc, "-o", kd])
            rows.append((q, "JPEG 2000", img, 8.0 * os.path.getsize(kc) / px, psnr(img, kd), te, td, me, md, px))

            # JPEG-XL (effort 7): distance by bisection
            xc, xd = os.path.join(tmp, "o.jxl"), os.path.join(tmp, "x" + ext)
            lo, hi = 0.05, 25.0
            for _ in range(12):
                mid = (lo * hi) ** 0.5
                subprocess.run(["cjxl", img, xc, "-d", "%.4f" % mid, "--num_threads=1", "--quiet"], check=True, capture_output=True)
                if 8.0 * os.path.getsize(xc) / px > target:
                    lo = mid
                else:
                    hi = mid
            dist = "%.4f" % ((lo * hi) ** 0.5)
            te, me = timed(["cjxl", img, xc, "-d", dist, "--num_threads=1", "--quiet"])
            td, md = timed(["djxl", xc, xd, "--num_threads=1", "--quiet"])
            rows.append((q, "JPEG-XL e7", img, 8.0 * os.path.getsize(xc) / px, psnr(img, xd), te, td, me, md, px))
            print(os.path.basename(img), q, flush=True)

    cpu, osv, vj, vk, vx = tool_versions()
    lines = ["# Parte III: tempo e memória contra a família JPEG, à mesma taxa", "",
             f"Máquina: {cpu}, {osv}. Versões: cjpeg (libjpeg-turbo) {vj}, opj_compress (OpenJPEG) {vk}, cjxl (libjxl) {vx}.", "",
             f"Imagens: {len(images)} ({', '.join(sorted({os.path.basename(os.path.dirname(i)) for i in images}))}). "
             "Para cada imagem e qualidade do nosso codec, os outros foram ajustados para a mesma taxa (bpp). "
             "Tempo de CPU (user+sys), mínimo de 3 corridas (comandos rápidos: média de lotes de 10–50), uma thread; memória = máximo RSS. "
             "O JPEG é usado sem subamostragem da crominância (`-sample 1x1`, 4:4:4), para não perder PSNR nas imagens a cores. "
             "Se mesmo com qualidade 100 não chegar à taxa do nosso, fica abaixo da taxa dos outros. "
             "Nota: o cjxl otimiza por omissão a qualidade visual (distância perceptual), não o PSNR, por isso o seu PSNR não mostra o que ele otimiza.", ""]
    for kind, sel in (("cinzento (PGM)", 1), ("cores (PPM)", 3)):
        for q in qs:
            sub = [r for r in rows if r[0] == q and pnm_info(r[2])[2] == sel]
            if not sub:
                continue
            lines += [f"## {kind}, nosso -q {q}", "",
                      "| codec | bpp | PSNR (dB) | codificação Mpix/s | descodificação Mpix/s | memória máx. cod. / desc. (MB) |",
                      "|---|---|---|---|---|---|"]
            for codec in ("nosso", "JPEG", "JPEG 2000", "JPEG-XL e7"):
                rs = [r for r in sub if r[1] == codec]
                tot = sum(r[9] for r in rs) / 1e6
                lines.append("| %s | %.3f | %.2f | %.1f | %.1f | %.0f / %.0f |" % (
                    codec, statistics.mean(r[3] for r in rs), statistics.mean(r[4] for r in rs),
                    tot / max(1e-9, sum(r[5] for r in rs)), tot / max(1e-9, sum(r[6] for r in rs)),
                    max(r[7] for r in rs) / 1024, max(r[8] for r in rs) / 1024))
            lines.append("")
    with open(out_md, "w") as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
