// Local activity of a pixel from its already coded neighbours:
//
//     NW  N  NE
//     W   x
#pragma once

#include <cstdlib>

namespace ic {

// Sum of absolute gradients around the pixel.
inline int activity(int W, int N, int NW, int NE) {
    return std::abs(N - NW) + std::abs(W - NW) + std::abs(NE - N);
}

}  // namespace ic
