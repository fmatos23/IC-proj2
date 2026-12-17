# Parte III: tempo e memória contra a família JPEG, à mesma taxa

Máquina: Intel(R) Xeon(R) Processor @ 2.10GHz, Linux 6.18.44-fc-v2771. Versões: cjpeg (libjpeg-turbo) 2.1.5, opj_compress (OpenJPEG) 2.5.0, cjxl (libjxl) 0.7.0.

Imagens: 19 (imgs-pgm8, imgs-ppm). Para cada imagem e qualidade do nosso codec, os outros foram ajustados para a mesma taxa (bpp). Tempo de CPU (user+sys), mínimo de 3 corridas (comandos rápidos: média de lotes de 10–50), uma thread; memória = máximo RSS. O JPEG é usado sem subamostragem da crominância (`-sample 1x1`, 4:4:4), para não perder PSNR nas imagens a cores. O JPEG usa a qualidade (inteira) com a taxa mais próxima, por isso a sua taxa pode afastar-se um pouco da dos outros (cores, -q 75: 8,81 contra 8,43 bpp). Nota: o cjxl otimiza por omissão a qualidade visual (distância perceptual), não o PSNR, por isso o seu PSNR não mostra o que ele otimiza.

## cinzento (PGM), nosso -q 50

| codec | bpp | PSNR (dB) | codificação Mpix/s | descodificação Mpix/s | memória máx. cod. / desc. (MB) |
|---|---|---|---|---|---|
| nosso | 1.228 | 42.94 | 22.3 | 28.0 | 49 / 42 |
| JPEG | 1.229 | 37.82 | 113.5 | 206.6 | 7 / 2 |
| JPEG 2000 | 1.227 | 40.32 | 6.3 | 15.4 | 22 / 16 |
| JPEG-XL e7 | 1.229 | 42.68 | 3.2 | 20.7 | 117 / 49 |

## cinzento (PGM), nosso -q 75

| codec | bpp | PSNR (dB) | codificação Mpix/s | descodificação Mpix/s | memória máx. cod. / desc. (MB) |
|---|---|---|---|---|---|
| nosso | 2.513 | 53.06 | 15.6 | 21.8 | 49 / 42 |
| JPEG | 2.509 | 48.46 | 87.0 | 169.5 | 7 / 2 |
| JPEG 2000 | 2.511 | 47.06 | 6.3 | 10.7 | 22 / 16 |
| JPEG-XL e7 | 2.513 | 51.14 | 2.9 | 19.2 | 119 / 47 |

## cores (PPM), nosso -q 50

| codec | bpp | PSNR (dB) | codificação Mpix/s | descodificação Mpix/s | memória máx. cod. / desc. (MB) |
|---|---|---|---|---|---|
| nosso | 3.127 | 37.08 | 8.7 | 11.0 | 32 / 26 |
| JPEG | 3.132 | 34.81 | 42.8 | 69.2 | 6 / 2 |
| JPEG 2000 | 3.124 | 36.92 | 1.9 | 5.3 | 22 / 15 |
| JPEG-XL e7 | 3.142 | 35.63 | 2.5 | 12.0 | 93 / 23 |

## cores (PPM), nosso -q 75

| codec | bpp | PSNR (dB) | codificação Mpix/s | descodificação Mpix/s | memória máx. cod. / desc. (MB) |
|---|---|---|---|---|---|
| nosso | 8.425 | 47.38 | 4.8 | 6.3 | 32 / 27 |
| JPEG | 8.814 | 43.57 | 23.7 | 42.7 | 6 / 2 |
| JPEG 2000 | 8.415 | 45.07 | 1.9 | 3.1 | 23 / 16 |
| JPEG-XL e7 | 8.429 | 43.72 | 2.0 | 9.3 | 99 / 23 |
