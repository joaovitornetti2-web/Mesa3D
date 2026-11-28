#!/usr/bin/env bash
# Prepara o ambiente do Mesa3D (sessão nova na nuvem ou máquina Linux):
#   ferramentas (OpenSCAD, Blender, xvfb), bibliotecas Python e as configurações que evitam
#   os travamentos já vistos ao esculpir peças grandes.
# Uso:  bash .claude/skills/mesa3d-print/scripts/setup_ambiente.sh        (pode rodar de novo, é idempotente)
#       source ~/.mesa3d_env                                              (ou abra um shell novo)
set -euo pipefail

say() { printf '\n== %s\n' "$*"; }

# ---------------------------------------------------------------- ferramentas do sistema
say "Ferramentas do sistema"
falta=()
command -v openscad >/dev/null || falta+=(openscad)
command -v blender  >/dev/null || falta+=(blender)
command -v xvfb-run >/dev/null || falta+=(xvfb)
if [ ${#falta[@]} -gt 0 ]; then
  SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
  $SUDO apt-get update -qq
  DEBIAN_FRONTEND=noninteractive $SUDO apt-get install -y -qq "${falta[@]}"
fi
echo "openscad: $(openscad --version 2>&1 | head -1)"
echo "blender:  $(blender --version 2>/dev/null | head -1)"

# ---------------------------------------------------------------- bibliotecas Python
# numpy/scipy/scikit-image: campos SDF e marching cubes; trimesh/manifold3d/fast-simplification: malhas e 3MF;
# pillow: montagem das fotos; shapely/potracer: contornos de texto e logos; py-spy: ver onde um processo travou.
say "Bibliotecas Python"
python3 -m pip install -q --disable-pip-version-check \
  numpy scipy scikit-image trimesh numpy-stl manifold3d fast-simplification \
  pillow shapely potracer lxml networkx rtree py-spy
python3 - <<'EOF'
import numpy, scipy, skimage, trimesh, PIL, manifold3d, shapely, fast_simplification
print("numpy", numpy.__version__, "| scipy", scipy.__version__, "| scikit-image", skimage.__version__,
      "| trimesh", trimesh.__version__, "| pillow", PIL.__version__)
EOF

# ---------------------------------------------------------------- configurações anti-travamento
# 1) BLAS/OpenMP com 1 thread: o motor já paraleliza por fatias (processos); threads extras em cada
#    processo disputam os núcleos e deixam tudo dezenas de vezes mais lento.
# 2) PROCS=3 processos de fatia: com 4 núcleos/16 GB, 4 processos estouram a memória.
# 3) VOX = voxels por fatia nas miniaturas (figura.py). 5e6 ~ 1,5 GB por processo; com fatias maiores
#    o sistema matava um processo por falta de memória e o Pool antigo ficava esperando para sempre.
#    (detalhe.esculpir agora detecta processo morto e refaz em série, mas fatia menor evita o problema.)
say "Configurações (~/.mesa3d_env)"
cat > "$HOME/.mesa3d_env" <<'EOF'
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export PROCS=3
export VOX=5e6
EOF
grep -q 'mesa3d_env' "$HOME/.bashrc" 2>/dev/null || echo '[ -f "$HOME/.mesa3d_env" ] && . "$HOME/.mesa3d_env"' >> "$HOME/.bashrc"
cat "$HOME/.mesa3d_env"

# ---------------------------------------------------------------- dicas de uso (não executa nada)
cat <<'EOF'

Pronto. Lembretes:
  - Gerações longas (coleções, miniaturas em 0.08 mm) passam de 2 h: rode em blocos menores
    (ex.: gerar.py <coleção> <peça> ...) para não estourar o limite de tarefa em segundo plano.
  - Processo parado sem usar CPU?  py-spy dump --pid <PID>   mostra onde ele está esperando.
  - Morte por memória aparece em:   dmesg | tail
EOF
