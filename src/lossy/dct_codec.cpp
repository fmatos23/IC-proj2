// Lossy image codec based on the 8x8 DCT (Part III). See dct_codec.hpp.

#include "lossy/dct_codec.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <stdexcept>

#include "lossless/model.hpp"
#include "lossless/range_coder.hpp"

namespace ic {

namespace {

constexpr int N = 8;
constexpr uint8_t kMagic[4] = {'I', 'C', 'L', 'Y'};
constexpr uint8_t kVersion = 1;

// Zigzag order: kZigzag[k] = position (row * 8 + col) of the k-th coefficient.
// It goes from the low frequencies (top-left) to the high ones (bottom-right),
// so the coefficients that are usually zero end up at the end of the list.
constexpr int kZigzag[64] = {
    0,  1,  8,  16, 9,  2,  3,  10, 17, 24, 32, 25, 18, 11, 4,  5,
    12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6,  7,  14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63};

// DCT matrix: C[u][x] = a(u) cos((2x + 1) u pi / 16), a(0) = sqrt(1/8),
// a(u > 0) = sqrt(2/8). It is orthonormal, so the inverse is its transpose
// and an error e in a coefficient gives the same energy e^2 in the pixels.
struct DctMatrix {
    double c[N][N];
    DctMatrix() {
        const double pi = std::acos(-1.0);
        for (int u = 0; u < N; ++u)
            for (int x = 0; x < N; ++x)
                c[u][x] = (u == 0 ? std::sqrt(1.0 / N) : std::sqrt(2.0 / N)) *
                          std::cos((2 * x + 1) * u * pi / (2 * N));
    }
};
const DctMatrix kDct;

// F = C * B * C^T (rows, then columns).
void forwardDct(const double in[64], double out[64]) {
    double t[64];
    for (int u = 0; u < N; ++u)
        for (int x = 0; x < N; ++x) {
            double s = 0;
            for (int y = 0; y < N; ++y) s += kDct.c[u][y] * in[y * N + x];
            t[u * N + x] = s;
        }
    for (int u = 0; u < N; ++u)
        for (int v = 0; v < N; ++v) {
            double s = 0;
            for (int x = 0; x < N; ++x) s += t[u * N + x] * kDct.c[v][x];
            out[u * N + v] = s;
        }
}

// B = C^T * F * C.
void inverseDct(const double in[64], double out[64]) {
    double t[64];
    for (int y = 0; y < N; ++y)
        for (int v = 0; v < N; ++v) {
            double s = 0;
            for (int u = 0; u < N; ++u) s += kDct.c[u][y] * in[u * N + v];
            t[y * N + v] = s;
        }
    for (int y = 0; y < N; ++y)
        for (int x = 0; x < N; ++x) {
            double s = 0;
            for (int v = 0; v < N; ++v) s += t[y * N + v] * kDct.c[v][x];
            out[y * N + x] = s;
        }
}

// ---------------------------------------------------------------------------
// Entropy coding of the quantized integers.
//
// A signed integer v is turned into binary decisions, each coded with its own
// adaptive probability (BitModel):
//   - is v zero?                       (1 decision)
//   - sign                             (1 decision)
//   - number of bits n of |v|          (unary: n-1 "continue" decisions)
//   - the n-1 bits of |v| below the leading 1 (the first with a model,
//     the rest with probability 1/2)
// Example: v = -5 -> not zero, negative, |v| = 101b has n = 3 bits
//          (decisions: 1,1,0), then the bits "01".
struct IntModel {
    static constexpr int kMaxBits = 24;
    BitModel zero, sign, len[kMaxBits], top[kMaxBits];
};

template <class Coder>
int codeInt(Coder& c, IntModel& m, int v) {
    if (codeBit(c, m.zero, v == 0)) return 0;
    const int neg = codeBit(c, m.sign, v < 0);
    const uint32_t mag = static_cast<uint32_t>(v < 0 ? -v : v);
    int n = 1;  // number of bits of mag
    if (Coder::kEncoding)
        while ((mag >> n) != 0) ++n;
    // unary code of n - 1
    int k = 1;
    while (k < IntModel::kMaxBits && codeBit(c, m.len[k], k < n)) ++k;
    if (!Coder::kEncoding) n = k;
    if (n >= IntModel::kMaxBits) throw std::runtime_error("corrupted data (value too large)");
    uint32_t r = 1;
    if (n >= 2) r = (r << 1) | static_cast<uint32_t>(codeBit(c, m.top[n], (mag >> (n - 2)) & 1));
    if (n >= 3) r = (r << (n - 2)) | c.bits(n - 2, mag & ((1u << (n - 2)) - 1));
    const int out = static_cast<int>(r);
    return neg ? -out : out;
}

// Groups the 63 AC positions (zigzag index 1..63) into 10 frequency bands.
int bandOf(int k) {
    static const int limits[10] = {1, 2, 5, 9, 14, 20, 27, 35, 44, 63};
    int b = 0;
    while (k > limits[b]) ++b;
    return b;
}

// All the adaptive models, separately for Y (class 0) and Cb/Cr (class 1).
struct Models {
    IntModel dc[2];
    // Position of the last non-zero coefficient (0..63, 0 = only DC),
    // coded as 6 bits in a binary tree (64 nodes), with 3 contexts given by
    // the same value in the block on the left (smooth / medium / detailed).
    BitModel last[2][3][64];
    // AC coefficients: per band and per "neighbourhood" (sum of the absolute
    // values of the two previous coefficients in zigzag order: 0, 1-2, >2).
    IntModel ac[2][10][3];
};

int lastContext(int prevLast) { return prevLast == 0 ? 0 : (prevLast < 10 ? 1 : 2); }

// Codes one block: q[0..63] in zigzag order (q[0] is the DC prediction error).
template <class Coder>
int codeBlock(Coder& c, Models& m, int cls, int prevLast, int q[64]) {
    int last = 0;
    if (Coder::kEncoding)
        for (int k = 63; k > 0; --k)
            if (q[k] != 0) { last = k; break; }

    q[0] = codeInt(c, m.dc[cls], q[0]);

    BitModel* tree = m.last[cls][lastContext(prevLast)];
    int node = 1;
    for (int b = 5; b >= 0; --b) node = (node << 1) | codeBit(c, tree[node], (last >> b) & 1);
    last = node - 64;

    for (int k = 1; k <= 63; ++k) {
        if (k > last) { q[k] = 0; continue; }
        // q[0] is the DC, so only AC neighbours (index >= 1) count
        const int s = (k > 1 ? std::abs(q[k - 1]) : 0) + (k > 2 ? std::abs(q[k - 2]) : 0);
        const int nctx = s == 0 ? 0 : (s <= 2 ? 1 : 2);
        q[k] = codeInt(c, m.ac[cls][bandOf(k)][nctx], q[k]);
    }
    return last;
}

// ---------------------------------------------------------------------------
// Header

void put8(std::vector<uint8_t>& o, uint32_t v) { o.push_back(static_cast<uint8_t>(v)); }
void put32(std::vector<uint8_t>& o, uint32_t v) {
    for (int i = 0; i < 4; ++i) o.push_back(static_cast<uint8_t>(v >> (8 * i)));
}
uint32_t get32(const uint8_t* p) {
    return p[0] | (p[1] << 8) | (p[2] << 16) | (static_cast<uint32_t>(p[3]) << 24);
}

constexpr size_t kHeaderSize = 4 + 1 + 1 + 1 + 1 + 1 + 1 + 4 + 4 + 4 + 4 + 4;

// Steps are stored as integers in units of 1/256, so that the encoder and
// the decoder use exactly the same value.
uint32_t stepCode(double step) {
    const double s = std::round(step * 256);
    return static_cast<uint32_t>(std::clamp(s, 1.0, 4.0e9));
}

// Colour transform (the one of JPEG / ITU-R BT.601, without the +128 offset).
void rgbToYcc(double r, double g, double b, double& y, double& cb, double& cr) {
    y = 0.299 * r + 0.587 * g + 0.114 * b;
    cb = (b - y) / 1.772;
    cr = (r - y) / 1.402;
}
void yccToRgb(double y, double cb, double cr, double& r, double& g, double& b) {
    r = y + 1.402 * cr;
    b = y + 1.772 * cb;
    g = (y - 0.299 * r - 0.114 * b) / 0.587;
}

// Encodes or decodes all the blocks of all the channels. planes[ch] holds a
// padded channel (pw x ph); it is read by the encoder and written by the
// decoder (with the reconstructed values).
template <class Coder>
void codePlanes(Coder& c, std::vector<std::vector<double>>& planes, int pw, int ph, bool colour,
                const double steps[2], double rounding, std::vector<double*>* bitStats,
                size_t* zeros) {
    Models* m = new Models();  // ~100 KB: keep it off the stack
    const int bw = pw / N, bh = ph / N;
    std::vector<int> dcRow(bw), lastRow(bw);
    for (size_t ch = 0; ch < planes.size(); ++ch) {
        if (bitStats) c.setStats((*bitStats)[ch]);
        const int cls = (colour && ch > 0) ? 1 : 0;
        const double step = steps[cls];
        std::vector<double>& p = planes[ch];
        for (int by = 0; by < bh; ++by) {
            int leftDc = 0, leftLast = 0;
            for (int bx = 0; bx < bw; ++bx) {
                double blk[64], coef[64];
                int q[64] = {0};
                if (Coder::kEncoding) {
                    for (int y = 0; y < N; ++y)
                        for (int x = 0; x < N; ++x)
                            blk[y * N + x] = p[static_cast<size_t>(by * N + y) * pw + bx * N + x];
                    forwardDct(blk, coef);
                    for (int k = 0; k < 64; ++k) {
                        const double a = std::fabs(coef[kZigzag[k]]) / step + rounding;
                        const int v = static_cast<int>(std::floor(a));
                        q[k] = coef[kZigzag[k]] < 0 ? -v : v;
                    }
                }
                // DC: code the difference to the DC of the block on the left
                // (first block of a row: the block above).
                const int predDc = bx > 0 ? leftDc : (by > 0 ? dcRow[0] : 0);
                const int prevLast = bx > 0 ? leftLast : (by > 0 ? lastRow[0] : 0);
                const int dc = q[0];
                q[0] = dc - predDc;
                const int last = codeBlock(c, *m, cls, prevLast, q);
                q[0] += predDc;
                leftDc = q[0];
                leftLast = last;
                dcRow[bx] = q[0];
                lastRow[bx] = last;
                if (zeros)
                    for (int k = 0; k < 64; ++k) *zeros += q[k] == 0;
                if (!Coder::kEncoding) {
                    for (int k = 0; k < 64; ++k) coef[kZigzag[k]] = q[k] * step;
                    inverseDct(coef, blk);
                    for (int y = 0; y < N; ++y)
                        for (int x = 0; x < N; ++x)
                            p[static_cast<size_t>(by * N + y) * pw + bx * N + x] = blk[y * N + x];
                }
            }
        }
    }
    if (bitStats) c.setStats(nullptr);
    delete m;
}

}  // namespace

double stepForQuality(int quality, uint32_t maxval) {
    return 0.5 * std::pow(2.0, (100 - quality) / 12.0) * (maxval + 1.0) / 256.0;
}

std::vector<uint8_t> lossyEncode(const Image& img, const LossyParams& prm, LossyStats* st) {
    if (prm.quality < 1 || prm.quality > 100) throw std::runtime_error("quality must be 1..100");
    if (img.channels != 1 && img.channels != 3) throw std::runtime_error("only 1 or 3 channels supported");
    if (img.width <= 0 || img.height <= 0) throw std::runtime_error("empty image");

    const bool colour = img.channels == 3 && prm.colourTransform;
    const double baseStep = prm.stepOverride > 0 ? prm.stepOverride : stepForQuality(prm.quality, img.maxval);
    const uint32_t codes[2] = {stepCode(baseStep), stepCode(baseStep * (colour ? prm.chromaFactor : 1.0))};
    const double steps[2] = {codes[0] / 256.0, codes[1] / 256.0};
    for (uint16_t v : img.data)
        if (v > img.maxval) throw std::runtime_error("invalid image: sample larger than maxval");

    std::vector<uint8_t> out(kMagic, kMagic + 4);
    put8(out, kVersion);
    put8(out, static_cast<uint32_t>(img.format));
    put8(out, static_cast<uint32_t>(img.channels));
    put8(out, static_cast<uint32_t>(img.bpp));
    put8(out, img.bigEndian ? 1 : 0);
    put8(out, colour ? 1 : 0);
    put32(out, img.maxval);
    put32(out, static_cast<uint32_t>(img.width));
    put32(out, static_cast<uint32_t>(img.height));
    put32(out, codes[0]);
    put32(out, codes[1]);

    // Padded planes, level-shifted so that the values are centred on 0.
    const int pw = (img.width + N - 1) / N * N, ph = (img.height + N - 1) / N * N;
    const double mid = (img.maxval + 1) / 2.0;
    std::vector<std::vector<double>> planes(img.channels, std::vector<double>(static_cast<size_t>(pw) * ph));
    for (int y = 0; y < ph; ++y)
        for (int x = 0; x < pw; ++x) {
            const int sy = std::min(y, img.height - 1), sx = std::min(x, img.width - 1);
            const size_t i = static_cast<size_t>(y) * pw + x;
            if (colour) {
                double yy, cb, cr;
                rgbToYcc(img.at(sy, sx, 0), img.at(sy, sx, 1), img.at(sy, sx, 2), yy, cb, cr);
                planes[0][i] = yy - mid;
                planes[1][i] = cb;
                planes[2][i] = cr;
            } else {
                for (int ch = 0; ch < img.channels; ++ch) planes[ch][i] = img.at(sy, sx, ch) - mid;
            }
        }

    RangeEncoder enc(out);
    std::vector<double> bits(img.channels, 0.0);
    std::vector<double*> bitPtrs;
    for (auto& b : bits) bitPtrs.push_back(&b);
    size_t zeros = 0;
    codePlanes(enc, planes, pw, ph, colour, steps, prm.rounding, st ? &bitPtrs : nullptr, &zeros);
    enc.finish();

    if (st) {
        st->description = img.describe();
        st->step = steps[0];
        st->channelBits = bits;
        st->pixels = img.numPixels();
        st->zeroFraction = static_cast<double>(zeros) / (static_cast<double>(pw) * ph * img.channels);
    }
    return out;
}

Image lossyDecode(const std::vector<uint8_t>& comp, LossyStats* st) {
    if (comp.size() < kHeaderSize || std::memcmp(comp.data(), kMagic, 4) != 0)
        throw std::runtime_error("not a file produced by img_lossy_enc");
    const uint8_t* h = comp.data() + 4;
    if (h[0] != kVersion) throw std::runtime_error("unsupported version");
    Image img;
    if (h[1] > static_cast<uint8_t>(Format::PPM)) throw std::runtime_error("corrupted header");
    img.format = static_cast<Format>(h[1]);
    img.channels = h[2];
    img.bpp = h[3];
    img.bigEndian = h[4] != 0;
    const bool colour = h[5] != 0;
    img.maxval = get32(h + 6);
    img.width = static_cast<int>(get32(h + 10));
    img.height = static_cast<int>(get32(h + 14));
    const double steps[2] = {get32(h + 18) / 256.0, get32(h + 22) / 256.0};
    if ((img.channels != 1 && img.channels != 3) || (img.bpp != 8 && img.bpp != 16) || img.maxval == 0 ||
        img.maxval > 65535 || img.width <= 0 || img.height <= 0 || img.width > (1 << 16) ||
        img.height > (1 << 16) || steps[0] <= 0 || steps[1] <= 0 || (colour && img.channels != 3))
        throw std::runtime_error("corrupted header");

    const int pw = (img.width + N - 1) / N * N, ph = (img.height + N - 1) / N * N;
    std::vector<std::vector<double>> planes(img.channels, std::vector<double>(static_cast<size_t>(pw) * ph));
    RangeDecoder dec(comp.data() + kHeaderSize, comp.size() - kHeaderSize);
    codePlanes(dec, planes, pw, ph, colour, steps, 0.5, nullptr, nullptr);
    if (dec.overrun() > 8) throw std::runtime_error("corrupted or truncated file");

    // Inverse colour transform, undo the level shift, round and clip.
    const double mid = (img.maxval + 1) / 2.0;
    img.data.resize(img.numSamples());
    auto clip = [&](double v) {
        const double r = std::round(v);
        return static_cast<uint16_t>(r < 0 ? 0 : (r > img.maxval ? img.maxval : r));
    };
    for (int y = 0; y < img.height; ++y)
        for (int x = 0; x < img.width; ++x) {
            const size_t i = static_cast<size_t>(y) * pw + x;
            if (colour) {
                double r, g, b;
                yccToRgb(planes[0][i] + mid, planes[1][i], planes[2][i], r, g, b);
                img.at(y, x, 0) = clip(r);
                img.at(y, x, 1) = clip(g);
                img.at(y, x, 2) = clip(b);
            } else {
                for (int ch = 0; ch < img.channels; ++ch) img.at(y, x, ch) = clip(planes[ch][i] + mid);
            }
        }
    if (st) {
        st->description = img.describe();
        st->step = steps[0];
        st->pixels = img.numPixels();
    }
    return img;
}

}  // namespace ic
