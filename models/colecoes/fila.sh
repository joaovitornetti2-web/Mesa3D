#!/usr/bin/env bash
# Gera as peças das coleções cujo 3MF está mais velho que o script, uma por vez, parando antes de LIMITE segundos
# (para caber no limite de tarefa em segundo plano). Rode de novo para continuar de onde parou.
# Uso: bash fila.sh [coleção ...]      (padrão: paranormal tempestade bicicleta masmorra)
cd "$(dirname "$0")"
[ -f "$HOME/.mesa3d_env" ] && . "$HOME/.mesa3d_env"
LIMITE=${LIMITE:-5400}
SECONDS=0
for c in ${@:-paranormal tempestade bicicleta masmorra}; do
  for n in $(python3 -c "import gerar; print(' '.join(p[0] for p in gerar.PECAS['$c']))"); do
    s=$(stat -c %Y "$c/$n.py")
    m=$(ls -t "$c/$n.3mf" "$c/$n"-*.3mf 2>/dev/null | head -1)
    [ -n "$m" ] && [ "$(stat -c %Y "$m")" -gt "$s" ] && continue
    [ $SECONDS -gt $LIMITE ] && { echo "PARADA: tempo; rode de novo"; exit 0; }
    t=$SECONDS; python3 -u gerar.py "$c" "$n" 2>&1 | grep -E "AVISO|3mf|rro" | tail -4; echo "$c/$n $((SECONDS - t))s"
  done
done
echo "FILA COMPLETA"
