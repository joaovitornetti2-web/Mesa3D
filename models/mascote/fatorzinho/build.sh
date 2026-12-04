#!/usr/bin/env bash
# Gera o Fatorzinho: STL de cada peça/cor, STL de teste (1 cor), 3MF colorido, prévias e checagem.
# Uso: ./build.sh            (ALTURA padrão do .scad)
#      ALTURA=120 ./build.sh (outro tamanho)
set -e
cd "$(dirname "$0")"
A=${ALTURA:-100}
PECAS="tronco cabeca manga_d manga_e mao_d mao_e perna_d perna_e"
CORES="branco azul pele marrom"
mkdir -p saida/partes saida/montado saida/teste_1cor
gera() { # $1 pasta  $2 peça  $3 cor  $4 orientação
  openscad -q -o "saida/$1/$2_$3.stl" -D "ALTURA=$A" -D "PARTE=\"$2\"" -D "COR=\"$3\"" -D "ORIENT=\"$4\"" fatorzinho.scad 2>/dev/null || true
}
jobs=0
for p in $PECAS; do
  for c in $CORES; do
    gera partes "$p" "$c" impressao & gera montado "$p" "$c" montado &
    jobs=$((jobs + 2)); [ $jobs -ge 4 ] && { wait; jobs=0; }
  done
  gera teste_1cor "$p" todas impressao &
  jobs=$((jobs + 1)); [ $jobs -ge 4 ] && { wait; jobs=0; }
done
wait
# peças sem uma das cores geram arquivo vazio/inválido: remove
find saida -name '*.stl' -size -200c -delete
python3 montar_3mf.py
