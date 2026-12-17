# Parte III: tempo e memória contra a família JPEG, à mesma taxa

Imagens: 19 (imgs-pgm8, imgs-ppm). Para cada imagem e qualidade do nosso codec, os outros foram ajustados para a mesma taxa (bpp). Tempo de CPU (user+sys), mínimo de 3 corridas (comandos rápidos: média de lotes de 10–50), uma thread; memória = máximo RSS. O JPEG não chega às taxas mais altas (qualidade 100 é o seu máximo): nesse caso fica abaixo da taxa dos outros.

## cinzento (PGM), nosso -q 50

| codec | bpp | PSNR (dB) | codificação Mpix/s | descodificação Mpix/s | memória máx. cod. / desc. (MB) |
|---|---|---|---|---|---|
| nosso | 1.228 | 42.94 | 23.5 | 30.6 | 49 / 42 |
| JPEG | 1.229 | 37.82 | 117.0 | 213.3 | 7 / 2 |
| JPEG 2000 | 1.227 | 40.32 | 6.5 | 16.0 | 22 / 16 |
| JPEG-XL e7 | 1.229 | 42.68 | 3.3 | 21.7 | 118 / 49 |

## cinzento (PGM), nosso -q 75

| codec | bpp | PSNR (dB) | codificação Mpix/s | descodificação Mpix/s | memória máx. cod. / desc. (MB) |
|---|---|---|---|---|---|
| nosso | 2.513 | 53.06 | 16.7 | 22.3 | 49 / 42 |
| JPEG | 2.509 | 48.46 | 90.6 | 182.4 | 7 / 2 |
| JPEG 2000 | 2.511 | 47.06 | 6.6 | 11.3 | 22 / 16 |
| JPEG-XL e7 | 2.513 | 51.14 | 3.2 | 20.2 | 119 / 47 |

## cores (PPM), nosso -q 50

| codec | bpp | PSNR (dB) | codificação Mpix/s | descodificação Mpix/s | memória máx. cod. / desc. (MB) |
|---|---|---|---|---|---|
| nosso | 3.127 | 37.08 | 8.2 | 11.1 | 32 / 26 |
| JPEG | 3.141 | 32.72 | 52.7 | 78.2 | 4 / 2 |
| JPEG 2000 | 3.124 | 36.92 | 2.0 | 5.6 | 22 / 15 |
| JPEG-XL e7 | 3.142 | 35.63 | 2.7 | 12.7 | 93 / 23 |

## cores (PPM), nosso -q 75

| codec | bpp | PSNR (dB) | codificação Mpix/s | descodificação Mpix/s | memória máx. cod. / desc. (MB) |
|---|---|---|---|---|---|
| nosso | 8.425 | 47.38 | 5.0 | 6.7 | 32 / 27 |
| JPEG | 6.906 | 34.74 | 34.3 | 54.3 | 4 / 2 |
| JPEG 2000 | 8.415 | 45.07 | 1.9 | 3.2 | 23 / 16 |
| JPEG-XL e7 | 8.429 | 43.72 | 2.2 | 9.7 | 99 / 23 |
