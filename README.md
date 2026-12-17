# IC — Trabalho prático 2: codificação de imagem

Informação e Codificação 2026/27, Universidade de Aveiro.
Francisco Matos (113726) e Duarte Lourenço (114421).

O projeto tem três partes:

| Parte | Programas | O que fazem |
|---|---|---|
| I | `img_hist`, `img_quant`, `img_cmp` | Histogramas e entropia, quantização escalar uniforme, erro máximo e PSNR |
| II | `img_lossless_enc`, `img_lossless_dec` | Codec sem perdas (predição, modelação de contexto e codificação aritmética) |
| III | `img_lossy_enc`, `img_lossy_dec` | Codec com perdas (DCT 8×8, quantização e o codificador aritmético da Parte II) |

Todos os programas leem PGM, PPM e RAW, com 8 ou 16 bits por amostra.

## Requisitos

- Linux, `make` e `g++` com suporte para C++17.
- Só para os gráficos do `img_hist`: Python 3 com `numpy` e `matplotlib`.

## Compilar e testar

```sh
make          # compila os programas para bin/
make test     # testes automáticos
make clean
```

As imagens de teste da cadeira (`imgs-pgm8/`, `imgs-ppm/`, `imgs-raw16/`) não estão no repositório. Para correr `make test`, copiem-se para a raiz do projeto.

## Utilização

```sh
bin/img_hist [-bits lo-hi] [-noplot] imagem
bin/img_quant -b bits [-index] imagem saida
bin/img_cmp original outra

bin/img_lossless_enc [-v] imagem comprimido
bin/img_lossless_dec [-v] comprimido saida

bin/img_lossy_enc [-v] [-q 1..100] imagem comprimido     # -q 75 por omissão
bin/img_lossy_dec [-v] comprimido saida
```

Nas imagens RAW, que não têm cabeçalho, indicam-se as dimensões com `-rows n -cols n` e, a 16 bits, `-bpp 16` e a ordem dos bytes (`-be` por omissão, ou `-le`). Os descodificadores leem estas informações do ficheiro comprimido. Correr um programa sem argumentos mostra todas as opções.

Exemplos:

```sh
bin/img_lossless_enc peppers.ppm peppers.icl
bin/img_lossless_dec peppers.icl recuperada.ppm

bin/img_lossy_enc -q 50 peppers.ppm peppers.icy
bin/img_lossy_dec peppers.icy peppers_q50.ppm
bin/img_cmp peppers.ppm peppers_q50.ppm

bin/img_lossless_enc -rows 1124 -cols 1124 -bpp 16 -be jkt.raw jkt.icl
```

## Organização do repositório

```
src/common/        leitura e escrita de imagens (partilhado por todos os programas)
src/lossless/      codec sem perdas (Parte II)
src/lossy/         codec com perdas (Parte III)
src/img_*.cpp      programas
tests/             testes automáticos (make test) e geração de ficheiros especiais
scripts/           comparação com outros codecs e obtenção de imagens de teste
experiments/       experiências da Parte III (escolha da transformada, curvas taxa-distorção, tempo e memória)
tools/             interface de linha de comandos para o JPEG-LS (CharLS), usada na comparação
results/           resultados das medições
```

## Resultados

- `results/sota_final_*.md`: codec sem perdas comparado com JPEG-LS, JPEG-XL, PNG, zstd, xz e bzip2, nas imagens da cadeira e em conjuntos de imagens independentes.
- `results/lossy_dct_experiments.md`: experiências e curvas taxa-distorção do codec com perdas.
- `results/lossy_speed_memory.md`: tempo e memória do codec com perdas, comparado com JPEG, JPEG 2000 e JPEG-XL à mesma taxa.

A comparação do codec sem perdas corre com `make bench` (precisa do CharLS, do JPEG-XL e do `optipng` instalados).
