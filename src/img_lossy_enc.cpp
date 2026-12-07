// img_lossy_enc - lossy compression of RAW/PGM/PPM images with the 8x8 DCT (Part III).
//
//   img_lossy_enc [-v] [-q quality] input_img compressed_file                       (PGM/PPM)
//   img_lossy_enc [-v] [-q quality] -rows n -cols n [-bpp 8|16] [-be|-le] input compressed
//
// quality: 1 (smallest file, worst image) .. 100 (best image), default 75.

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <string>

#include "common/image.hpp"
#include "lossy/dct_codec.hpp"

using namespace ic;

static void usage() {
    std::cerr <<
        "Usage: img_lossy_enc [options] input_img compressed_file\n"
        "\n"
        "Options:\n"
        "  -q n       quality 1..100 (default 75)\n"
        "  -v         print statistics (step, bits per pixel, PSNR, time)\n"
        "RAW images:\n"
        "  -rows n -cols n [-bpp 8|16] [-be|-le]   (default 8 bpp, big-endian)\n"
        "Experiment options (used to justify the design):\n"
        "  -nocolor       code R, G, B directly (no RGB -> YCbCr)\n"
        "  -chroma f      step of Cb/Cr = f * step of Y (default 1)\n"
        "  -round r       quantizer rounding offset (default 0.4)\n"
        "  -step s        use quantization step s instead of the one given by -q\n";
}

static double parseDouble(const std::string& flag, const char* v) {
    if (!v) throw std::runtime_error(flag + " needs a value");
    char* end = nullptr;
    const double d = std::strtod(v, &end);
    if (*end != '\0' || !(d >= 0)) throw std::runtime_error("invalid value for " + flag);
    return d;
}

int main(int argc, char** argv) {
    try {
        RawParams raw;
        LossyParams prm;
        std::string in, out;
        bool verbose = false;
        for (int i = 1; i < argc; ++i) {
            std::string a = argv[i];
            if (parseRawOption(argc, argv, i, raw)) continue;
            const char* next = i + 1 < argc ? argv[i + 1] : nullptr;
            if (a == "-h" || a == "--help") { usage(); return 0; }
            if (a == "-v") verbose = true;
            else if (a == "-q") { prm.quality = parseIntArg(a, next); ++i; }
            else if (a == "-nocolor") prm.colourTransform = false;
            else if (a == "-chroma") { prm.chromaFactor = parseDouble(a, next); ++i; }
            else if (a == "-round") { prm.rounding = parseDouble(a, next); ++i; }
            else if (a == "-step") { prm.stepOverride = parseDouble(a, next); ++i; }
            else if (!a.empty() && a[0] == '-') throw std::runtime_error("unknown option " + a);
            else if (in.empty()) in = a;
            else if (out.empty()) out = a;
            else throw std::runtime_error("unexpected argument " + a);
        }
        if (in.empty() || out.empty()) { usage(); return 1; }
        if (prm.quality < 1 || prm.quality > 100) throw std::runtime_error("-q must be between 1 and 100");

        const auto t0 = std::chrono::steady_clock::now();
        const Image img = readImage(in, raw);
        LossyStats st;
        const std::vector<uint8_t> comp = lossyEncode(img, prm, &st);
        writeFileBytes(out, comp);
        const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();

        if (verbose) {
            std::printf("Input      : %s (%s)\n", in.c_str(), st.description.c_str());
            std::printf("Quality    : %d (step %.3f, %.1f%% of the coefficients are 0)\n", prm.quality, st.step,
                        100 * st.zeroFraction);
            std::printf("Output     : %s (%zu bytes)\n", out.c_str(), comp.size());
            for (size_t ch = 0; ch < st.channelBits.size(); ++ch)
                std::printf("  channel %zu: %.4f bits/pixel\n", ch, st.channelBits[ch] / st.pixels);
            std::printf("  file     : %.4f bpp\n", 8.0 * comp.size() / st.pixels);
            // Decode again to report the quality obtained (not counted in the time).
            const Image rec = lossyDecode(comp);
            double se = 0;
            for (size_t i = 0; i < img.data.size(); ++i) {
                const double d = static_cast<double>(img.data[i]) - rec.data[i];
                se += d * d;
            }
            const double mse = se / img.data.size();
            const double peak = img.maxval;
            if (mse == 0) std::printf("PSNR       : inf (no error)\n");
            else std::printf("PSNR       : %.2f dB (MSE %.4f)\n", 10 * std::log10(peak * peak / mse), mse);
            std::printf("Time       : %.3f s\n", secs);
        }
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "img_lossy_enc: " << e.what() << "\n";
        return 1;
    }
}
