#!/usr/bin/env bash
# Gera o controle com nomes (multicolor) e o plugue; copia a carcaça feita a partir do Meshy.
set -e
cd "$(dirname "$0")"
CHK=../../.claude/skills/mesa3d-print/scripts/check_mesh.py
mkdir -p saida
for p in corpo preto vermelho botoes plugue; do
  openscad -q -D "PARTE=\"$p\"" -o saida/controle_$p.stl controle_snes_nomes.scad
  python3 $CHK saida/controle_$p.stl | grep -E "Tamanho|AVISO|ERRO|RESULTADO" | sed "s/^/  $p: /"
done
openscad -q -D 'PARTE="plugue"' -o saida/controle_plugue.3mf controle_snes_nomes.scad
python3 - <<'PY'
import trimesh
cena = trimesh.Scene()
for p, cor in [("corpo", "cinza/branco"), ("preto", "preto"), ("vermelho", "vermelho"), ("botoes", "roxo")]:
    cena.add_geometry(trimesh.load(f"saida/controle_{p}.stl"), node_name=f"controle_{p}", geom_name=f"controle_{p}")
cena.export("saida/controle_nomes_4cores.3mf")
print("3mf controle:", len(trimesh.load("saida/controle_nomes_4cores.3mf").geometry), "objetos")
m = trimesh.load("../../meshy_output/casca.stl"); m.export("saida/snes_carcaca_meshy.3mf"); m.export("saida/snes_carcaca_meshy.stl")
PY
python3 $CHK saida/snes_carcaca_meshy.stl | grep -E "Tamanho|Volume|AVISO|ERRO|RESULTADO" | sed "s/^/  carcaça: /"
# 3MF no formato do Bambu, já com filamento por peça (1 cinza, 2 roxo, 3 preto, 4 vermelho)
cp ../../meshy_output/casca_cinza.stl saida/carcaca_cinza.stl
cp ../../meshy_output/casca_roxo.stl saida/carcaca_roxo.stl
python3 montar_bambu_3mf.py
