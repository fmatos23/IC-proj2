// Lossy image codec based on the 8x8 DCT (Part III).
//
// Steps of the encoder (the decoder does the inverse steps in reverse order):
//   1. colour images: RGB -> YCbCr (Y = brightness, Cb/Cr = colour differences);
//   2. each channel is split into 8x8 blocks (the image is padded to a multiple
//      of 8 by repeating the last row/column);
//   3. each block goes through the 2-D DCT (orthonormal, 64 coefficients);
//   4. each coefficient is divided by the quantization step and rounded to an
//      integer (this is the only step that loses information);
//   5. the integers are coded with the adaptive binary arithmetic coder of the
//      lossless codec (src/lossless/range_coder.hpp, model.hpp).
//
// The quality -q (1..100) only chooses the quantization step:
//   step = 0.5 * 2^((100 - q) / 12) * (maxval + 1) / 256
// so that every 12 quality points double the step (about -6 dB of PSNR).
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "common/image.hpp"

namespace ic {

struct LossyParams {
    int quality = 75;            // 1..100
    // Options used only for the experiments that justify the design:
    bool colourTransform = true; // RGB -> YCbCr for 3-channel images
    double chromaFactor = 1.0;   // step(Cb, Cr) = chromaFactor * step(Y)
    double rounding = 0.4;       // floor(|c|/step + rounding); 0.5 = normal rounding, 0.4 chosen by experiment
    double stepOverride = 0;     // > 0: use this step instead of the one given by -q
};

struct LossyStats {
    std::string description;            // input image
    double step = 0;                    // quantization step (luma)
    std::vector<double> channelBits;    // coded bits per channel (encoder only)
    double zeroFraction = 0;            // fraction of quantized coefficients equal to 0
    size_t pixels = 0;
};

// Quantization step for a quality and a maximum sample value.
double stepForQuality(int quality, uint32_t maxval);

std::vector<uint8_t> lossyEncode(const Image& img, const LossyParams& p, LossyStats* st = nullptr);
Image lossyDecode(const std::vector<uint8_t>& comp, LossyStats* st = nullptr);

}  // namespace ic
