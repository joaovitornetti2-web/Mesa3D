#!/usr/bin/env bash
# Instala as ferramentas de modelagem/visualização da skill mesa3d-print.
# Idempotente: pula o que já está instalado. Usado pelo setup script do ambiente de nuvem:
#   bash Mesa3D/.claude/skills/mesa3d-print/scripts/setup_ambiente.sh
set -e
if ! command -v openscad >/dev/null || ! command -v blender >/dev/null || ! command -v xvfb-run >/dev/null; then
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq openscad blender xvfb fonts-dejavu-core
fi
python3 -m pip install -q --disable-pip-version-check \
  trimesh manifold3d numpy scipy pillow matplotlib rtree shapely networkx lxml \
  scikit-image build123d
# BOSL2 (biblioteca OpenSCAD: arredondamentos, chanfros, roscas, texturas), versão fixa testada
BOSL2_DIR="$HOME/.local/share/OpenSCAD/libraries/BOSL2"
BOSL2_REV=1351a9f7e5f30a95228e580d167fd4f2e184ad2c
if [ "$(git -C "$BOSL2_DIR" rev-parse HEAD 2>/dev/null)" != "$BOSL2_REV" ]; then
  rm -rf "$BOSL2_DIR"
  git clone -q --filter=blob:none https://github.com/BelfrySCAD/BOSL2.git "$BOSL2_DIR"
  git -C "$BOSL2_DIR" checkout -q "$BOSL2_REV"
fi
echo "mesa3d-print: ferramentas prontas ($(openscad --version 2>&1 | head -1); $(blender -b --version 2>/dev/null | head -1))"
