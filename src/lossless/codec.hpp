// Lossless image codec: public interface used by img_lossless_enc/dec.
//
// Compressed file layout (multi-byte fields little-endian):
//   "ICLL"  magic
//   u8      version (5)
//   u8      mode: 0 = image, 1 = generic bytes (fallback), 2 = stored
//   u64     size of the original file
//   u32     CRC-32 of the original file
//   mode 0:
//     u8 format (0 RAW, 1 PGM, 2 PPM), u8 channels, u8 bpp, u8 big-endian
//     u32 width, u32 height, u32 maxval
//     u32 header length + header bytes   (the original PNM header, verbatim)
//     u64 trailer length                 (bytes after the samples; coded in the stream)
//     u8  colour transform               (see transform.hpp; 0 for grey images)
//     u16 palette size K (0: no palette)
//     u8  values scaled flag (+ u16 step, u16 offset, x3)
//     u8  packed values flag (+ u32 minimum, u32 bitmap bytes)
//     u8  match model on/off
//     u32 length of the side stream
//     side stream (range coded): palette entries or bitmap of packed values,
//     then the trailer bytes
//     image stream (range coded): palette indices or samples, to the end
//   mode 1: range-coded stream of all the bytes
//   mode 2: the original bytes, stored
//
// The fallback mode is used when the file cannot be rebuilt byte for byte from
// its samples (ASCII PNM, samples above maxval, not an image at all...), so
// that decoding always gives back exactly the original file.
#pragma once

#include <cstdint>
#include <string>
#include <vector>

#include "common/image.hpp"

namespace ic {

struct CodecStats {
    std::string mode;                  // "image" or "bytes" (+ reason)
    std::string description;           // image description
    std::vector<double> channelBits;   // estimated bits spent per channel
    double otherBits = 0;              // trailer / generic bytes
    size_t originalBytes = 0, compressedBytes = 0, pixels = 0;
};

// Compresses an image file (RAW needs raw.given()).
std::vector<uint8_t> losslessEncode(const std::vector<uint8_t>& file, const RawParams& raw, CodecStats* stats);

// Rebuilds the original file; throws std::runtime_error on corrupted input.
std::vector<uint8_t> losslessDecode(const std::vector<uint8_t>& comp, CodecStats* stats);

}  // namespace ic
