# Parte III — codec DCT (img_lossy_enc / img_lossy_dec): experiências

Imagens: as 24 Kodak originais (r0k.us/graphics/kodak, PNG sem perdas), em cinzento (PGM) e a
cores (PPM). Script: `experiments/rd_compare.py`. PSNR médio (dB) a taxas fixas, obtido por
interpolação linear de cada curva; JPEG = libjpeg-turbo `cjpeg -optimize`; JPEG 2000 = OpenJPEG
(ImageMagick, `-define jp2:rate=R`).

## 1. Cinzento: nosso codec vs JPEG e JPEG 2000 (arredondamento 0.5)

| bpp | nosso | jpeg | jpeg2000 |
|---|---|---|---|
| 0.25 | 29.32 | 28.87 | 30.25 |
| 0.5 | 32.34 | 31.41 | 33.09 |
| 0.75 | 34.82 | 33.31 | 35.34 |
| 1.0 | 36.87 | 34.88 | 37.25 |
| 1.5 | 40.24 | 37.56 | 40.14 |
| 2.0 | 43.17 | 39.90 | 42.62 |
| 3.0 | 48.38 | 44.14 | 46.73 |

## 2. Arredondamento do quantizador (`-round r`: q = floor(|c|/passo + r))

| bpp | r=0.5 | **r=0.4** | r=0.3 | r=0.2 |
|---|---|---|---|---|
| 0.25 | 29.32 | **29.74** | 29.75 | 29.60 |
| 0.5 | 32.34 | **32.79** | 32.78 | 32.58 |
| 1.0 | 36.87 | **37.32** | 37.23 | 36.92 |
| 2.0 | 43.17 | **43.54** | 43.32 | 42.85 |
| 3.0 | 48.38 | **48.56** | 48.14 | 47.47 |

r = 0.4 ganha ~0.4 dB a todas as taxas (escolhido como valor por defeito). Com r = 0.4 o codec
fica acima do JPEG 2000 a partir de ~1 bpp.

## 3. Cores: transformada RGB→YCbCr e passo dos canais de cor (`-chroma f`)

24 imagens (f ≥ 1):

| bpp | sem YCbCr | f=1 | f=1.5 | f=2 | f=3 | jpeg | jpeg2000 |
|---|---|---|---|---|---|---|---|
| 0.5 | 28.44 | **31.30** | 31.04 | 30.61 | 29.68 | 30.58 | 32.58 |
| 1.0 | 30.31 | **34.40** | 34.31 | 34.03 | 33.31 | 32.90 | 35.26 |
| 2.0 | 34.02 | **39.30** | 39.29 | 39.06 | 38.43 | 36.82 | 39.56 |
| 3.0 | 36.75 | 42.76 | 42.81 | 42.60 | 41.99 | 39.61 | 42.41 |

12 imagens (kodim01–12), f < 1:

| bpp | f=0.7 | f=0.85 | f=1 |
|---|---|---|---|
| 0.5 | 30.61 | 30.67 | 30.66 |
| 1.0 | 34.52 | 34.64 | **34.68** |
| 2.0 | 39.32 | 39.50 | **39.59** |

Conclusões: a transformada de cor vale +4 a +6 dB; o mesmo passo para Y, Cb e Cr (f = 1) é o
melhor para o PSNR em RGB.

## 4. Versão final (r = 0.4, YCbCr, f = 1), cores, 24 imagens

| bpp | nosso | jpeg 4:2:0 | jpeg 4:4:4 | jpeg2000 |
|---|---|---|---|---|
| 0.5 (22 imagens) | 31.43 | 30.25 | 30.08 | 32.21 |
| 0.75 | 33.11 | 31.54 | 31.49 | 33.67 |
| 1.0 | 34.87 | 32.90 | 32.89 | 35.26 |
| 1.5 | 37.61 | 35.08 | 35.05 | 37.69 |
| 2.0 | 39.75 | 36.82 | 36.79 | 39.56 |
| 3.0 | 43.17 | 39.61 | 39.64 | 42.41 |

O `cjpeg` usa 4:2:0 por omissão (as tabelas da secção 3 também). Nas Kodak os dois modos são
equivalentes; nas 12 PPM da cadeira o 4:4:4 é melhor a partir de 0.5 bpp (1 bpp: nosso 31.29,
4:2:0 29.30, 4:4:4 30.05). Curvas: `results/lossy_rd_kodak.json`, `experiments/plot_rd.py`.

## 5. Tempo e memória (`/usr/bin/time`, q = 50)

| imagem | codificar | descodificar |
|---|---|---|
| peppers.ppm (512×512×3) | 0.04 s, 13.7 MB | 0.02 s, 12.0 MB |
| lena.pgm (512×512) | 0.01 s, 8.5 MB | <0.01 s, 7.8 MB |
