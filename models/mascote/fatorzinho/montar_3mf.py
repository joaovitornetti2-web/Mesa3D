#!/usr/bin/env python3
"""Monta as saídas do Fatorzinho a partir dos STL gerados pelo build.sh:
- checa cada peça (malha fechada, colisões na montagem, balanços acima de 45°);
- distribui as 8 peças na mesa da A1;
- grava fatorzinho_colorido.3mf (formato do Bambu Studio: 1 objeto por peça, 1 parte por cor,
  cada parte já com o filamento 1-4 do AMS) e fatorzinho_teste_1cor.stl (mesa inteira, 1 cor);
- gera as prévias PNG.
"""
import json
import subprocess
import uuid
import zipfile
from pathlib import Path

import numpy as np
import trimesh

AQUI = Path(__file__).resolve().parent
import sys
S = (AQUI / sys.argv[1]) if len(sys.argv) > 1 else AQUI / "saida"
ORDEM = ["cabeca", "tronco", "manga_d", "manga_e", "braco_d", "braco_e", "mao_d", "mao_e", "perna_d", "perna_e"]
PECAS = [p for p in ORDEM if any((S / "partes").glob(f"{p}_*.stl"))]
CORES = ["branco", "azul", "pele", "marrom"]          # filamento 1, 2, 3, 4
HEX = {"branco": "#FFFFFF", "azul": "#1B3A6B", "pele": "#F2C8A0", "marrom": "#4A2A1E"}
HEX = {"branco": "#F4F4F4", "azul": "#1F3A7A", "pele": "#F2C9A0", "marrom": "#4A2C1D"}
RGB = {"branco": [0.96, 0.96, 0.96], "azul": [0.12, 0.23, 0.48], "pele": [0.95, 0.79, 0.63], "marrom": [0.29, 0.17, 0.11]}
MESA, MARGEM, ESPACO = 256.0, 8.0, 6.0


def carrega(pasta, p, c):
    f = S / pasta / f"{p}_{c}.stl"
    return trimesh.load(f, force="mesh") if f.exists() else None


def checa():
    print("== Peças (posição de impressão)")
    ok = True
    for p in PECAS:
        partes = {c: m for c in CORES if (m := carrega("partes", p, c)) is not None}
        tudo = trimesh.util.concatenate(list(partes.values()))
        abertas = [c for c, m in partes.items() if not m.is_watertight]
        # balanço: faces viradas para baixo mais que 45°, fora da 1ª camada
        n = tudo.face_normals
        z = tudo.triangles_center[:, 2]
        ruim = (n[:, 2] < -0.7072) & (z > 0.4)
        area = tudo.area_faces[ruim].sum()
        vol = sum(m.volume for m in partes.values())
        ext = tudo.extents
        print(f"  {p:8s} {ext[0]:5.1f}×{ext[1]:5.1f}×{ext[2]:5.1f} mm  ~{vol / 1000 * 1.24 * 0.45:4.1f} g (15% preench.)"
              f"  cores: {'+'.join(partes)}  balanço>45°: {area:5.1f} mm²"
              + (f"  ERRO malha aberta: {abertas}" if abertas else ""))
        ok &= not abertas
    print("== Colisões na montagem (peças diferentes não podem se sobrepor)")
    corpos = {}
    for p in PECAS:
        ms = [m for c in CORES if (m := carrega("montado", p, c)) is not None]
        corpos[p] = trimesh.util.concatenate(ms)
    pior = 0
    for i, a in enumerate(PECAS):
        for b in PECAS[i + 1:]:
            try:
                inter = trimesh.boolean.intersection([corpos[a], corpos[b]], engine="manifold")
                v = inter.volume if len(inter.faces) else 0.0
            except Exception as e:  # noqa: BLE001
                v = -1
            if abs(v) > 0.5:
                print(f"  AVISO {a} × {b}: {v:.1f} mm³ sobrepostos")
                pior = max(pior, v)
    if pior == 0:
        print("  nenhuma sobreposição")
    return ok


def layout():
    """Prateleiras simples: peças maiores primeiro, 6 mm entre elas, centradas na mesa."""
    caixas = {}
    for p in PECAS:
        ms = [m for c in CORES if (m := carrega("partes", p, c)) is not None]
        caixas[p] = trimesh.util.concatenate(ms).bounds
    ordem = sorted(PECAS, key=lambda p: -(caixas[p][1][1] - caixas[p][0][1]))
    pos, x, y, linha = {}, 0.0, 0.0, 0.0
    for p in ordem:
        w, d = caixas[p][1][:2] - caixas[p][0][:2]
        if x + w > MESA - 2 * MARGEM:
            x, y, linha = 0.0, y + linha + ESPACO, 0.0
        pos[p] = np.array([x, y]) - caixas[p][0][:2]
        x += w + ESPACO
        linha = max(linha, d)
    tot = np.array([max(pos[p][0] + caixas[p][1][0] for p in PECAS), max(pos[p][1] + caixas[p][1][1] for p in PECAS)])
    centro = (MESA - tot) / 2
    return {p: np.array([*(pos[p] + centro), -caixas[p][0][2]]) for p in PECAS}


def xml_mesh(m):
    v = "\n".join(f'<vertex x="{a:.4f}" y="{b:.4f}" z="{c:.4f}"/>' for a, b, c in m.vertices)
    t = "\n".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
    return f"<mesh><vertices>\n{v}\n</vertices><triangles>\n{t}\n</triangles></mesh>"


NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
      'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
      'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')
I4 = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"
SUPORTE = "".join(f'    <metadata key="{k}" value="{v}"/>\n' for k, v in [
    ("enable_support", "1"), ("support_type", "tree(auto)"), ("support_style", "default"),
    ("support_on_build_plate_only", "1"), ("support_threshold_angle", "30"),
    ("brim_type", "outer_only"), ("brim_width", "3")])   # suporte em árvore só da mesa, em cada objeto


def grava_3mf(pos, destino):
    """3MF no formato de projeto do Bambu Studio: cada peça é um objeto com uma parte por cor,
    e cada parte já aponta para o filamento (1 branco, 2 azul, 3 pele, 4 marrom)."""
    u = lambda: str(uuid.uuid4())  # noqa: E731
    arquivos, comps, cfg, inst, rels = {}, [], [], [], []
    prox = 1
    for n, p in enumerate(PECAS, start=1):
        partes = [(c, m) for c in CORES if (m := carrega("partes", p, c)) is not None]
        caixa = trimesh.util.concatenate([m for _, m in partes]).bounds
        centro = np.array([(caixa[0][0] + caixa[1][0]) / 2, (caixa[0][1] + caixa[1][1]) / 2, caixa[0][2]])
        sub, comp_xml, part_cfg = [], [], []
        for c, m in partes:
            mm = m.copy()
            mm.apply_translation(-centro)
            sub.append(f'<object id="{prox}" p:UUID="{u()}" type="model">{xml_mesh(mm)}</object>')
            comp_xml.append(f'<component p:path="/3D/Objects/object_{n}.model" objectid="{prox}" p:UUID="{u()}" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>')
            part_cfg.append(f'''    <part id="{prox}" subtype="normal_part">
      <metadata key="name" value="{p}_{c}"/>
      <metadata key="matrix" value="{I4}"/>
      <metadata key="extruder" value="{CORES.index(c) + 1}"/>
    </part>''')
            prox += 1
        pai = prox
        prox += 1
        arquivos[f"3D/Objects/object_{n}.model"] = (
            f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
            f'<metadata name="BambuStudio:3mfVersion">1</metadata>\n<resources>\n' + "\n".join(sub) +
            "\n</resources>\n<build/>\n</model>\n")
        rels.append(f'<Relationship Target="/3D/Objects/object_{n}.model" Id="rel-{n}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        dest = centro + pos[p]
        comps.append((pai, "\n".join(comp_xml), dest))
        cfg.append(f'''  <object id="{pai}">
    <metadata key="name" value="{p}"/>
    <metadata key="extruder" value="{CORES.index(partes[0][0]) + 1}"/>
{SUPORTE}{chr(10).join(part_cfg)}
  </object>''')
        inst.append(f'''    <model_instance>
      <metadata key="object_id" value="{pai}"/>
      <metadata key="instance_id" value="0"/>
      <metadata key="identify_id" value="{100 + n}"/>
    </model_instance>''')
    res = "\n".join(f'<object id="{pai}" p:UUID="{u()}" type="model"><components>\n{cx}\n</components></object>' for pai, cx, _ in comps)
    build = "\n".join(f'<item objectid="{pai}" p:UUID="{u()}" transform="1 0 0 0 1 0 0 0 1 {d[0]:.3f} {d[1]:.3f} {d[2]:.3f}" printable="1"/>' for pai, _, d in comps)
    arquivos["3D/3dmodel.model"] = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
        '<metadata name="Application">BambuStudio-01.09.00.70</metadata>\n'
        '<metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        '<metadata name="Title">Fatorzinho</metadata>\n'
        f'<resources>\n{res}\n</resources>\n<build p:UUID="{u()}">\n{build}\n</build>\n</model>\n')
    arquivos["3D/_rels/3dmodel.model.rels"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        + "\n".join(rels) + "\n</Relationships>\n")
    arquivos["Metadata/model_settings.config"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(cfg) +
        '\n  <plate>\n    <metadata key="plater_id" value="1"/>\n    <metadata key="plater_name" value="Fatorzinho"/>\n'
        '    <metadata key="locked" value="false"/>\n' + "\n".join(inst) + "\n  </plate>\n</config>\n")
    # lista de filamentos do projeto: sem ela o Bambu Studio abre com 1 filamento e pinta tudo de branco
    n_f = len(CORES)
    arquivos["Metadata/project_settings.config"] = json.dumps({
        "from": "project", "name": "project_settings", "version": "01.09.00.70",
        "printer_settings_id": "Bambu Lab A1 0.4 nozzle", "printer_model": "Bambu Lab A1",
        "nozzle_diameter": ["0.4"], "print_settings_id": "0.12mm Fine @BBL A1", "layer_height": "0.12",
        "filament_colour": [HEX[c] for c in CORES],
        "filament_type": ["PLA"] * n_f,
        "filament_settings_id": ["Bambu PLA Basic @BBL A1"] * n_f,
        "filament_ids": ["GFA00"] * n_f,
        "filament_vendor": ["Bambu Lab"] * n_f,
        "filament_density": ["1.26"] * n_f, "filament_diameter": ["1.75"] * n_f, "filament_cost": ["24.99"] * n_f,
        "default_filament_profile": ["Bambu PLA Basic @BBL A1"],
        "brim_type": "outer_only", "brim_width": "3", "sparse_infill_density": "15%",
        "enable_support": "1", "support_type": "tree(auto)", "support_on_build_plate_only": "1",
    }, indent=4)
    arquivos["[Content_Types].xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        ' <Default Extension="png" ContentType="image/png"/>\n</Types>\n')
    arquivos["_rels/.rels"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        '</Relationships>\n')
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for nome in ["[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model", "3D/_rels/3dmodel.model.rels"] + \
                [k for k in arquivos if k.startswith("3D/Objects")] + ["Metadata/model_settings.config", "Metadata/project_settings.config"]:
            z.writestr(nome, arquivos[nome])
    # relê para conferir
    cena = trimesh.load(destino)
    print(f"  {destino.name}: {len(cena.geometry)} partes coloridas em {len(PECAS)} objetos")


def render(scad, png, camera, size="1000,1100", extra=()):
    f = S / "_prev.scad"
    f.write_text(scad)
    subprocess.run(["xvfb-run", "-a", "openscad", "-q", "-o", str(png), f"--imgsize={size}", "--colorscheme=Tomorrow",
                    f"--camera={camera}", "--projection=p", *extra, str(f)], check=True, stderr=subprocess.DEVNULL)
    f.unlink()


def previas(pos):
    linhas = []
    for p in PECAS:
        for c in CORES:
            if (S / "montado" / f"{p}_{c}.stl").exists():
                linhas.append(f'color({RGB[c]}) import("montado/{p}_{c}.stl");')
    mont = "\n".join(linhas)
    va = ("--viewall", "--autocenter")
    render(mont, S / "fatorzinho_frente.png", "0,0,0,90,0,0,0", extra=va)
    render(mont, S / "fatorzinho_3-4.png", "0,0,0,78,0,35,0", extra=va)
    render(mont, S / "fatorzinho_costas.png", "0,0,0,90,0,180,0", extra=va)
    mesa = []
    for p in PECAS:
        for c in CORES:
            if (S / "partes" / f"{p}_{c}.stl").exists():
                d = pos[p]
                mesa.append(f'translate([{d[0]},{d[1]},{d[2]}]) color({RGB[c]}) import("partes/{p}_{c}.stl");')
    mesa.append("color([0.85,0.85,0.88]) translate([0,0,-1]) cube([256,256,1]);")
    mesa[-1] = ""
    render("\n".join(mesa), S / "mesa_impressao.png", "0,0,0,50,0,20,0", size="1200,700", extra=("--viewall", "--autocenter"))
    from PIL import Image
    ims = [Image.open(S / f) for f in ["fatorzinho_frente.png", "fatorzinho_3-4.png", "fatorzinho_costas.png"]]
    w, h = ims[0].size
    folha = Image.new("RGB", (w * 3, h), "white")
    for i, im in enumerate(ims):
        folha.paste(im, (i * w, 0))
    folha.save(S / "fatorzinho_vistas.png")


def main():
    ok = checa()
    pos = layout()
    print("== Saídas")
    grava_3mf(pos, S / "fatorzinho_colorido.3mf")
    mesa = []
    for p in PECAS:
        f = S / "teste_1cor" / f"{p}_todas.stl"
        if not f.exists():  # une as cores da peça numa malha só
            f.parent.mkdir(exist_ok=True)
            ms = [m for c in CORES if (m := carrega("partes", p, c)) is not None]
            trimesh.boolean.union(ms, engine="manifold").export(f)
        m = trimesh.load(f, force="mesh")
        m.apply_translation(pos[p])
        mesa.append(m)
    t = trimesh.util.concatenate(mesa)
    t.export(S / "fatorzinho_teste_1cor.stl")
    print(f"  fatorzinho_teste_1cor.stl: {len(mesa)} peças, ocupa {t.extents[0]:.0f}×{t.extents[1]:.0f} mm da mesa")
    previas(pos)
    print("RESULTADO:", "OK" if ok else "CORRIGIR")


if __name__ == "__main__":
    main()
