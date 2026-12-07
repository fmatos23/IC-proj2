// img_lossy_dec - decoder of img_lossy_enc (Part III).
//
//   img_lossy_dec [-v] compressed_file output_img
//
// The format, dimensions, bit depth and byte order are stored in the
// compressed file; the output has the same format as the encoder's input.

#include <chrono>
#include <cstdio>
#include <iostream>
#include <stdexcept>
#include <string>

#include "common/image.hpp"
#include "lossy/dct_codec.hpp"

using namespace ic;

static void usage() {
    std::cerr <<
        "Usage: img_lossy_dec [options] compressed_file output_img\n"
        "\n"
        "Options:\n"
        "  -v         print statistics\n";
}

int main(int argc, char** argv) {
    try {
        std::string in, out;
        bool verbose = false;
        for (int i = 1; i < argc; ++i) {
            std::string a = argv[i];
            if (a == "-h" || a == "--help") { usage(); return 0; }
            if (a == "-v") verbose = true;
            else if (!a.empty() && a[0] == '-') throw std::runtime_error("unknown option " + a);
            else if (in.empty()) in = a;
            else if (out.empty()) out = a;
            else throw std::runtime_error("unexpected argument " + a);
        }
        if (in.empty() || out.empty()) { usage(); return 1; }

        const auto t0 = std::chrono::steady_clock::now();
        const std::vector<uint8_t> comp = readFileBytes(in);
        LossyStats st;
        const Image img = lossyDecode(comp, &st);
        writeImage(out, img);
        const double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();

        if (verbose) {
            std::printf("Input      : %s (%zu bytes, %.4f bpp)\n", in.c_str(), comp.size(),
                        8.0 * comp.size() / st.pixels);
            std::printf("Output     : %s (%s, step %.3f)\n", out.c_str(), st.description.c_str(), st.step);
            std::printf("Time       : %.3f s\n", secs);
        }
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "img_lossy_dec: " << e.what() << "\n";
        return 1;
    }
}
