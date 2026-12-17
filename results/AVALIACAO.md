# Avaliação do codec sem perdas (Parte II): resultados honestos

Data: 21 nov 2026. Versão: fim da etapa 3, mais a correção da escolha de modo (ver 4).
Máquina: VM, Intel Xeon @ 2,1 GHz, 2 CPUs. Os tempos variam ±15% de execução para
execução e têm de ser medidos de novo na máquina final.

O enunciado avalia: **taxa de compressão (bpp médio), velocidade de codificação e de
descodificação e memória**, num **conjunto de imagens privado**. O codec só pode ser
avaliado com honestidade em imagens que não foram usadas para o afinar.

## 1. Sem perdas: OK

- `make test`: 122 testes passam. 82 são do codec: 50 idas e voltas byte a byte com as
  imagens da cadeira (RAW também em little-endian), 29 casos especiais e 3 entradas corrompidas.
- 27 imagens novas (conjunto separado, ver 2): todas reconstruídas byte a byte.
- **Determinismo:** o ficheiro comprimido é igual byte a byte com `g++ -O0`, `g++ -O3`,
  `g++ -O3 -march=native` e `clang++ -O2`, e cada versão descodifica os ficheiros das
  outras (21 verificações, 0 falhas). Uma imagem comprimida numa máquina descomprime noutra.

## 2. Compressão: imagens da cadeira vs imagens novas

As **imagens da cadeira** foram usadas para afinar todos os parâmetros. Os resultados
nelas são otimistas.

| Grupo (cadeira) | Nosso | JPEG-LS | JPEG-XL e7 | JPEG-XL e9 |
|---|---|---|---|---|
| PGM (7) | **3,631** | 3,883 | 3,718 | 3,647 |
| PPM (12) | **11,656** | 13,938 | 12,199 | 11,747 |
| RAW 16 (4) | 6,930 | 7,254 | 7,079 | **6,924** |
| Kodak, 256 cores (23) | **3,132** | 12,848 | 4,301 | 3,899 |

O **conjunto separado** (`scripts/get_holdout_images.py`, nunca usado para afinar)
tem 27 imagens: 16 amostras do scikit-image e imagens de teste do libjxl. O "flower"
vem do conjunto de teste do próprio JPEG-XL.

| Grupo (novo) | Nosso | JPEG-LS | JPEG-XL e7 | JPEG-XL e9 | vs JPEG-LS: nosso / e7 / e9 |
|---|---|---|---|---|---|
| PGM (13) | 3,308 | 3,618 | 3,334 | **3,305** | −11,7% / −13,1% / −14,1% |
| PPM (10) | 7,868 | 10,161 | 8,033 | **7,834** | −22,6% / −20,7% / −23,7% |
| RAW 16 (4)\* | **2,762** | 8,211 | 2,917 | 2,905 | −65,0% / −63,0% / −63,2% |
| Todas (27) | | | | | −26,6% / −26,0% / −27,5% |

\* As 4 RAW são a mesma imagem (flower_small) a 10, 12, 14 e 16 bits. Não são independentes.

**Conclusão honesta:** em imagens que o codec nunca viu, ficamos **entre o JPEG-XL e7
e o e9**, ligeiramente atrás do e9. Nas imagens da cadeira parecíamos à frente do e9:
essa diferença (~1–2%) é o efeito da afinação nessas imagens. Melhores do que o
JPEG-LS em todas as 27 imagens novas. Melhores do que o e9 em 18 das 27.

**Onde perdemos claramente** (imagens novas):
- `sk_moon` (+58% face ao e9): imagem ampliada com píxeis duplicados. O nosso modelo
  não explora píxeis repetidos em posições fixas.
- `sk_color` (+14%): imagem sintética (gráfico de cores).
- `flower.ppm` (+6%) e `chelsea` (+4%): fotografias em que o JPEG-XL é simplesmente melhor.
- Ganhamos sobretudo em fotografias naturais de 500×500 e em dados com poucos valores usados.

## 3. Velocidade e memória (imagens novas; Mpix/s, mais é melhor)

| | Nosso enc / dec | JPEG-LS | JPEG-XL e7 | JPEG-XL e9 |
|---|---|---|---|---|
| PGM | 3,1 / 4,9 | 20,4 / 25,1 | 1,2 / 8,0 | 0,10 / 6,3 |
| PPM | 1,2 / 1,6 | 6,7 / 7,2 | 0,45 / 3,5 | 0,04 / 3,2 |
| Memória máx. PPM enc / dec (antes do ponto 2) | 91 / 66 MB | 40 / 32 MB | 266 / 72 MB | 558 / 72 MB |

Numa imagem grande (PPM 4536×3024, 13,7 Mpix, 41 MB):

| | Codificação | Descodificação | bpp |
|---|---|---|---|
| Nosso | 9,3 s, 357 MB | 8,5 s, 257 MB | 6,21 |
| JPEG-XL e7 | 42,4 s, 1256 MB | 4,4 s, 227 MB | 5,86 |
| JPEG-LS | 2,0 s, 124 MB | 1,7 s, 116 MB | — |

Avaliação honesta:
- **Codificação:** 2–3× mais rápida do que o JPEG-XL e7, ~30× mais rápida do que o e9.
- **Descodificação:** **o nosso ponto fraco.** ~2× mais lenta do que o JPEG-XL e 3–5× mais
  lenta do que o JPEG-LS. O codec é simétrico: o descodificador faz o mesmo trabalho que o
  codificador.
- **Memória:** (antes do ponto 2) ~26 bytes/píxel a codificar PPM, porque a imagem inteira
  ficava em memória. Ver a atualização abaixo.

**Atualização (ponto 2, memória):** o codec passou a processar a imagem por linhas,
sem a guardar inteira (o ficheiro comprimido é o mesmo). Na imagem de 13,7 Mpix:
**73 MB a codificar e 57 MB a descodificar** (antes 357 / 257 MB). Nas imagens da cadeira,
o máximo em PPM é agora 10 / 8 MB, menos do que o JPEG-LS (12 / 12 MB). A memória
deixou de ser um ponto fraco.

**Atualização (ponto 3, imagens sintéticas):** em 15 imagens sintéticas de teste (gráficos,
texto, capturas de ecrã, tabelas, cartas de cores; `results/sota_synthetic.md`), o modelo de
correspondências baixou a média de 2,011 para **1,700 bpp**: igual ao JPEG-XL e7 (1,702), melhor
do que xz/bzip2/PNG, mas **~19% atrás do JPEG-XL e9** (1,495). Antes estávamos +90% atrás do e9.
As fotografias não mudaram.

## 4. Problema encontrado e corrigido com este teste

Nas imagens novas, as imagens em tons de cinzento com ≤ 256 valores distintos mas não
consecutivos (por exemplo, dados de 8 bits guardados em 12 ou 16 bits) iam para o modo de
paleta, porque a escolha não comparava com o modo "valores empacotados". Resultado: RAW
3,60 bpp, contra 2,90 do JPEG-XL. Depois da correção (o encoder compara os três modos):
**2,76 bpp**. Isto não mudou nada nas imagens da cadeira (é uma correção da lógica de
escolha, não uma afinação). Mesmo assim, os resultados das RAW novas deixam de ser 100%
"nunca vistos".

Nota: o PNG (optipng) aparece como "não sem perdas" numa RAW de 16 bits porque reduz a
imagem para 8 bits (todos os valores eram múltiplos de 257). Na prática é sem perdas;
o nosso script de verificação é que compara a representação. Não afeta o nosso codec.

## 4b. Ponto 4: imagens de 16 bits reais e imagens grandes

Três conjuntos novos, nunca usados para afinar (`scripts/get_more_images.py`), comparados com
todos os codecs de referência (`results/sota_p4_*.md`). Tudo verificado sem perdas.

| Conjunto | nosso | JPEG-LS | JPEG-XL e7 | JPEG-XL e9 | melhor genérico |
|---|---|---|---|---|---|
| Médicas, cinzento 10–15 bits em 16 (5: TAC, RM, radiografia) | **4,027** | 4,467 | 4,189 | 4,141 | 5,309 (bzip2) |
| Cor 16 bits (4: fotograma 4K e 3 fotogramas de cinema 2K) | **25,64** | 33,15 | 27,33 | 27,19 | 39,26 (xz) |
| Fotografias 8 bits grandes (3, até 5 Mpix) | 7,102 | 9,164 | 7,054 | **6,788** | 9,073 (bzip2) |

(bpp médio; nas de cor, 48 bpp sem compressão. Valores do nosso codec já com o ponto 5.)

- **Médicas:** melhor em 4 de 5 (o e9 ganha na radiografia RG3 por 3%).
- **Cor 16 bits:** melhor nas 4. **Problema encontrado e corrigido:** um dos fotogramas
  (`X_6`) tem dados de 12 bits guardados nos bits altos de 16 bits (todos os valores múltiplos
  de 16). Só os cinzentos tinham tratamento para isto; na cor gastávamos 4 bits a mais por
  amostra: **30,57 bpp contra 18,68 do e9**. Novo passo "escala de valores" (por canal,
  `v = off + k·passo`, codifica-se `k`): **18,50 bpp**. Não mudou nada nas imagens da cadeira
  nem no conjunto separado (só atua quando todos os valores de um canal estão numa grelha).
- **Fotografias grandes:** pior do que o e9 nas 3 (+4,6%) e do que o e7 numa (Bretagne2,
  7,27 contra 6,66). Esta imagem foi, quase de certeza, descodificada de um JPEG (blocos 8×8,
  croma subamostrado): ver o ponto 5 abaixo.
- **Imagem muito grande:** 80,6 Mpix (10368×7776, 242 MB): codificação 65 s / 382 MB,
  descodificação 63 s / 317 MB, sem perdas. A memória é ~o tamanho do ficheiro + 75–140 MB
  (o ficheiro inteiro é lido para memória; o resto é processado por linhas).
- **Velocidade nas de 16 bits:** cerca de 1 Mpix/s (cor) e 3,6 Mpix/s (cinzento) nos dois
  sentidos; o JPEG-XL e7 descodifica 2,4× mais depressa mas codifica 4× mais devagar e usa
  10× mais memória (1092 MB contra 107 MB no 4K).

## 4c. Ponto 5: imagens descodificadas de JPEG

Separação feita antes de começar (`scripts/get_jpeg_images.py`): **dev** = 7 fotografias do
conjunto separado comprimidas em JPEG e descodificadas (para desenhar); **teste** = 5 JPEG reais
dos dados de teste do libjxl + as 3 fotografias grandes do ponto 4 (só para medir).

Diagnóstico: o problema está nos canais de cor (R−G, B−G). Numa imagem de dev, só o canal G
fica 6% *melhor* do que o JPEG-XL, mas os canais de cor sozinhos ficam 10% piores. Com o
preditor mais simples possível (W), o JPEG-XL já faz 1,14 bpp nesse canal, contra 1,25 do
nosso: a vantagem dele está nos contextos (a árvore usa os gradientes exatos), não na
predição.

Alteração: um 3.º modelo, com os gradientes locais com sinal (NE−N, N−NW, NW−W, 13 níveis cada,
2197 contextos) como contexto, misturado na decisão "resíduo = 0" e no sinal.

| bpp médio | antes | depois | JPEG-XL e7 | JPEG-XL e9 |
|---|---|---|---|---|
| JPEG, dev (7) | 6,449 | 6,417 | 6,259 | 6,227 |
| **JPEG, teste (8)** | 6,223 | **6,171** (−0,8%) | 6,117 | 5,966 |
| Cadeira, PGM / PPM | 3,632 / 11,656 | 3,616 / 11,634 | 3,718 / 12,199 | 3,647 / 11,747 |
| Conjunto separado, PGM / PPM / RAW | 3,308 / 7,868 / 2,762 | 3,303 / 7,843 / 2,758 | | |
| Sintéticas, teste (15) | 1,700 | 1,685 | 1,702 | 1,495 |

Honestamente: **ganho pequeno** (−0,8% nas JPEG, −0,1 a −0,4% no resto) e **descodificação
~5–10% mais lenta** (medido no mesmo momento, sem/com o modelo). Continuamos ~3% atrás do e9 e
~1% atrás do e7 nas imagens vindas de JPEG.

Tentado sem ganho que justificasse (removido do código): modelos separados nas bordas dos blocos
8×8 (−0,2%), preditores de croma que resolvem R e B a partir de Cb/Cr previstos (ganho só em
1 de 5 imagens), o preditor MED nos canais de cor (ajuda nas JPEG, piora na cadeira), o 3.º
modelo também nos bits de classe (+0,15% de ganho por ~10% de tempo).

## 4d. Benchmark final no PC do Duarte (imagens da cadeira)

> Medido **antes** da simplificação da secção 4f. Os números finais do codec simplificado estão em `results/sota_final_*` (medidos na VM; mesmos bpp em qualquer máquina, o codec é determinístico).

`results/sota_pc-do-duarte.md`: AMD Ryzen 7 6800H (16 threads), Ubuntu 24.04, cjxl 0.7.0, CharLS 2.4.2.
Versão final do codec (com a alteração da secção 4e). 598 medições, todas sem perdas.

- **bpp:** iguais, imagem a imagem, aos medidos na VM em todos os codecs de uma thread (o codec é
  determinístico). Diferem só o `ours-mt` (usa 16 faixas, uma por thread) e o PNG, por milésimas.
- **bpp médio por grupo:**

| Grupo | nosso | JPEG-XL e9 | JPEG-XL e7 | JPEG-LS | PNG |
|---|---|---|---|---|---|
| PGM 8 bits (7) | **3,616** | 3,647 | 3,718 | 3,883 | 4,238 |
| PPM 24 bits (12) | **11,597** | 11,747 | 12,199 | 13,938 | 13,998 |
| Kodak 256 cores (23) | **3,132** | 3,899 | 4,301 | 12,848 | 4,630 |
| RAW 16 bits (4) | 6,925 | **6,924** | 7,079 | 7,254 | 8,744 |

- **Resultado global (46 imagens), média geométrica face ao JPEG-LS:**

| Codec | vs JPEG-LS | vitórias | cod. Mpix/s | desc. Mpix/s | memória máx. cod./desc. (MB) |
|---|---|---|---|---|---|
| **nosso** | **−54,4%** | **36/46** | 1,74 | 3,40 | 35 / 28 |
| nosso `-fast` | −54,0% | | 2,37 | 4,69 | 36 / 28 |
| nosso `-t 16` | −52,2% | | 2,99 | 20,23 | 136 / 134 |
| JPEG-XL e7 | −45,3% | 0/46 | 1,16 | 7,83 | 694 / 156 |
| JPEG-XL e9 | −48,8% | 9/46 | 0,08 | 8,01 | 719 / 157 |
| JPEG-LS | 0% | 0/46 | 14,06 | 18,41 | 56 / 45 |

- **Honestamente:** comprimimos mais do que todos e codificamos mais depressa do que o JPEG-XL e7,
  com 5–20× menos memória; mas **descodificamos 2,3× mais devagar do que o e7** (PPM: 1,61 contra
  3,94 Mpix/s) e 5,4× mais devagar do que o JPEG-LS. Com 16 faixas a descodificação passa à frente
  do JPEG-XL (20,2 Mpix/s), mas perde ~2 pontos de compressão e só ajuda se contarem tempo real.

## 4e. Revisão de todas as peças (ablação) e correção entre canais desligada

Ao explicar o codec, medi a "correção entre canais" (somar aos canais 1–2 uma fração aprendida do
erro do canal 0) e descobri que **piorava** a compressão: tinha sido útil no início, mas ficou
redundante (e prejudicial) quando entraram os preditores entre canais, as entradas entre canais
dos NLMS e o erro do canal 0 nos contextos. Também anulava os contextos da parte decimal da
previsão sempre que alterava a previsão. Foi **removida do código**.

Para ver se havia mais peças assim, refiz a ablação de todas, com o codec completo
(`scripts/ablation.py`, `results/ablation_dev.csv` e `ablation_check.csv`; o script foi removido na simplificação, porque usava o mecanismo `IC_TUNE` que já não existe, e continua no histórico: `git show d40e157:scripts/ablation.py`): cada peça desligada
sozinha, primeiro nos conjuntos de desenvolvimento (cadeira sem Kodak, sintéticas dev) e depois
nos de verificação (separado, JPEG, sintéticas teste, médicas 16 bits, cor 16 bits). Variação do
bpp médio ao **desligar** cada peça (positivo = a peça ajuda):

| Peça desligada | cadeira | sint. dev | separado | JPEG | sint. teste | méd. 16 | cor 16 |
|---|---|---|---|---|---|---|---|
| NLMS rápido | +0,27% | +1,99% | +0,52% | +0,85% | +1,69% | +0,31% | +0,56% |
| NLMS lento | +0,24% | +1,30% | +0,43% | +0,79% | +1,28% | +0,35% | +0,59% |
| preditor 2N−NN | +0,03% | +0,09% | +0,46% | +0,34% | +0,07% | +0,57% | +0,30% |
| preditor N | +0,14% | −0,33% | +0,40% | +0,21% | −0,04% | +0,36% | +0,02% |
| preditor W | +0,04% | −0,38% | +0,20% | +0,46% | −0,24% | 0,00% | 0,00% |
| preditor W+NE−N | +0,05% | −0,42% | +0,32% | +0,33% | −0,29% | −0,01% | +0,07% |
| preditor W+N−NW | −0,02% | −1,13% | −0,02% | +0,14% | −0,62% | +0,13% | +0,10% |
| preditores entre canais (W / N) | +0,12 / +0,23% | +0,98 / +1,25% | −0,04 / +0,01% | +0,15 / −0,02% | +0,41 / +0,58% | — | −0,06 / −0,11% |
| cascata (NLMS dos erros) | +0,27% | −1,13% | +0,26% | +0,35% | −1,62% | +0,95% | +0,73% |
| mistura de modelos | +0,56% | +2,10% | +1,00% | +1,71% | +2,09% | +0,49% | +0,44% |
| modelo de textura (gradientes) | +0,19% | +1,10% | +0,32% | +0,95% | +1,14% | +0,14% | +0,07% |
| parte decimal no contexto do sinal | +0,05% | +3,24% | +0,75% | +1,17% | +3,60% | +0,14% | −0,01% |
| parte decimal no contexto do zero | +0,01% | +0,48% | +0,07% | +0,26% | +0,47% | +0,01% | 0,00% |
| atividade com 2 níveis por oitava | +0,13% | −0,01% | +0,14% | +0,10% | −0,03% | +0,02% | −0,01% |
| modelo de repetição | +0,03% | +11,90% | 0,00% | 0,00% | +16,24% | 0,00% | 0,00% |
| **correção entre canais ligada** (antigo) | **+0,23%** | **+9,69%** | **+0,86%** | **+2,28%** | **+6,93%** | 0,00% | **−0,29%** |

Conclusão: só a correção entre canais prejudicava de forma consistente. As outras peças ajudam na
maioria dos conjuntos; as que têm sinais mistos (W+N−NW, cascata) ajudam nas fotografias e
prejudicam nas sintéticas, e ficaram (as fotografias são o caso principal).

Efeito de desligar a correção entre canais (bpp médio, nosso codec):

| Conjunto | antes | agora | JPEG-XL e9 | JPEG-XL e7 |
|---|---|---|---|---|
| Cadeira (46) | 5,753 | 5,744 (−0,2%) | 6,171 | 6,514 |
| Separado (27), vs JPEG-LS | −26,9% | **−27,5%** | −27,5% | −26,0% |
| Sintéticas teste (15) | 1,685 | 1,576 (−6,5%) | 1,495 | 1,702 |
| Vindas de JPEG (8) | 6,171 | 6,033 (−2,2%) | 5,966 | 6,117 |
| Fotografias grandes (3) | 7,102 | 6,980 (−1,7%) | 6,788 | 7,054 |
| Médicas 16 bits (5) | 4,027 | 4,027 | 4,141 | 4,189 |
| Cor 16 bits (4) | 25,638 | 25,712 (+0,3%) | 27,191 | 27,326 |

No conjunto separado passamos a empatar com o e9 (−27,5% os dois). Nota de honestidade: esta
alteração foi decidida já depois de ver todos os conjuntos, incluindo os de verificação; mas a
direção é a mesma em todos menos um (cor 16 bits, +0,3%), por isso não é um ajuste a um conjunto.

## 4f. Simplificação: ganho de cada peça vs. dificuldade de a entender

Para cada peça mediu-se o que ela ganha (bits em 8 conjuntos; tempo e memória num subconjunto
fixo de 10 imagens) e avaliou-se quão difícil é de entender (1 a 5). Regra: cortar o que é
difícil e ganha pouco. Ficaram as peças com ganho claro: os 5 preditores fixos e a mistura pelos
erros, os 2 NLMS, os preditores entre canais, a cascata, a mistura de 2 modelos, a mantissa com
contexto, o lado do arredondamento no contexto do sinal, a escala de valores, o empacotamento, a
paleta, a escolha da transformada de cor, o modelo de repetição, o CRC e o modo bytes.

**Ablação das ferramentas por imagem** (`results/ablation_ferramentas.csv`). Medida a 2/12/2026,
antes da simplificação, com uma versão experimental do codec (a de então, com interruptores por
variável de ambiente que já não existem no código; o script e o binário não estão no
repositório, só os resultados). Variação do bpp médio ao desligar cada peça e, entre
parênteses, o máximo numa imagem; "—" = conjunto não medido para essa peça:

| Peça desligada | cadeira sem Kodak (23) | Kodak (23) | separado (27) | JPEG (8) | sint. teste (15) | méd. 16 (5) | cor 16 (4) |
|---|---|---|---|---|---|---|---|
| empacotamento | +0,01% (máx. +0,4%) | — | +2,26% (máx. +30,7%) | — | — | +2,38% (máx. +19,9%) | — |
| escala de valores | — | — | +0,01% (máx. +0,4%) | — | — | +0,00% (máx. +0,0%) | +11,74% (máx. +64,8%) |
| paleta | — | +233,38% (máx. +380,3%) | −0,02% (máx. +0,0%) | — | +0,00% (máx. +0,0%) | — | — |
| transformada fixa: nenhuma (RGB) | +0,69% (máx. +8,5%) | — | +2,09% (máx. +11,7%) | +6,92% (máx. +11,6%) | +0,37% (máx. +29,2%) | — | — |
| transformada fixa: G, R−G, B−G | +2,25% (máx. +13,7%) | — | +1,03% (máx. +22,0%) | +0,68% (máx. +1,0%) | +5,41% (máx. +18,9%) | — | +0,16% (máx. +0,4%) |
| mantissa com contexto | +1,34% (máx. +2,1%) | — | +1,74% (máx. +2,6%) | +2,17% (máx. +2,5%) | — | +1,16% (máx. +2,2%) | — |

Origem dos números citados no relatório: empacotamento até +30,7% em
`flower_small_depth10` (RAW 16 bits do conjunto separado; +19,9% na médica `693_UNCR`; nos 4 RAW
da cadeira no máximo +0,4%); escala de valores +64,8% no fotograma `X_6`; mantissa com contexto
+1,34% na cadeira e +1,74% no separado.

**Cortado** (removido do código):
- código de experiências: o mecanismo `IC_TUNE` com ~25 parâmetros, as variáveis de ambiente,
  a correção de viés, 3 preditores desligados (incluindo o MED), as transformadas YCoCg-R e
  G,R−G,B−(R+G)/2, os modos alternativos dos contextos (ganho 0);
- escala dos gradientes (`gshift`) (ganho 0);
- erro do canal 0 e desacordo dos preditores no contexto de atividade; atividade com 2 níveis
  por oitava (passa a 1) (ganho ≤ 0,14% cada);
- contador com duas velocidades (passa a uma: começa como média simples e estabiliza em 1/256);
- parte decimal da previsão no contexto do zero (fica só no do sinal);
- 2.º candidato e modelos de falha do modelo de repetição;
- 3.º modelo de contexto (gradientes com sinal, "modelo T");
- perfis `-fast`/`-fastest` e faixas em paralelo `-t n`.

Verificação: o codec cortado dá ficheiros **exatamente 10 bytes mais pequenos** (os campos de
cabeçalho removidos) do que a versão anterior com essas peças desligadas, em 73 ficheiros de
todos os tipos — o resto do ficheiro comprimido é idêntico. 126 testes passam (saíram os 23 dos
perfis e das faixas).

| bpp médio (nosso) | antes | depois | JPEG-XL e9 | JPEG-XL e7 |
|---|---|---|---|---|
| Cadeira (46), vs JPEG-LS | −54,4% | −54,2% | −48,8% | −45,3% |
| Separado (27), vs JPEG-LS | −27,5% | −27,0% | −27,5% | −26,0% |
| Sintéticas teste (15) | 1,576 | 1,618 (+2,7%) | 1,495 | 1,702 |
| Vindas de JPEG (8) | 6,033 | 6,110 (+1,3%) | 5,966 | 6,117 |
| Fotografias grandes (3) | 6,980 | 7,079 (+1,4%) | 6,788 | 7,054 |
| Médicas 16 bits (5) | 4,027 | 4,031 (+0,1%) | 4,141 | 4,189 |
| Cor 16 bits (4) | 25,712 | 25,683 (−0,1%) | 27,191 | 27,326 |

| Subconjunto de 10 imagens (mesma máquina, seguidas) | antes | depois |
|---|---|---|
| Tempo de CPU de codificação | 6,1 s | **3,7 s (−40%)** |
| Tempo de CPU de descodificação | 3,2 s | **2,1 s (−34%)** |
| Memória máxima | 24 MB | **15 MB** |

Resumo honesto: comprime 0,3–2,7% pior (mais nas sintéticas e nas vindas de JPEG), codifica 40%
e descodifica 34% mais depressa, gasta menos memória e tem muito menos para explicar. No conjunto
separado passa de empate com o JPEG-XL e9 para 0,5 pontos atrás dele (continua à frente do e7).

## 5. O que isto quer dizer para a avaliação

- Taxa de compressão: muito boa. Ao nível do JPEG-XL e7–e9 e muito acima do JPEG-LS, PNG
  e compressores genéricos. Em imagens desconhecidas, contar com algo **ligeiramente pior
  do que o JPEG-XL e9**, e não melhor.
- Velocidade: boa a codificar, **fraca a descodificar** face ao JPEG-XL/JPEG-LS.
- Memória: boa (depois do ponto 2): ~5 bytes/píxel, das mais baixas dos codecs medidos (abaixo do JPEG-LS e do JPEG-XL; o bzip2 usa menos).
