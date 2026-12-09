#!/usr/bin/env python3
"""Monta 3MF no formato do Bambu Studio: cada peça já com o filamento (cor) certo.

Filamentos (iguais nos dois arquivos, para não trocar carretel no AMS lite):
  1 cinza claro · 2 roxo · 3 preto · 4 vermelho
"""
import json, uuid, zipfile, sys, numpy as np, trimesh

FILAMENTOS = [("Cinza claro", "#C9C9CEFF"), ("Roxo", "#5E4AA8FF"), ("Preto", "#1A1A1AFF"), ("Vermelho", "#C8102EFF")]
MESA = 256


def uid():
    return str(uuid.uuid4())


def malha_xml(oid, m):
    vs = "".join(f'<vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in m.vertices)
    fs = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
    return (f' <object id="{oid}" p:UUID="{uid()}" type="model"><mesh><vertices>{vs}</vertices>'
            f'<triangles>{fs}</triangles></mesh></object>\n')


def montar(saida, objetos, camada=0.2, nome_placa=""):
    """objetos: [{nome, pos:(x,y), camada:opcional, partes:[(stl, nome, filamento)]}]"""
    sub, top, cfg, build, inst = [], [], [], [], []
    oid = 1
    for k, ob in enumerate(objetos):
        malhas = [trimesh.load(p) for p, _, _ in ob["partes"]]
        lo = np.min([m.bounds[0] for m in malhas], axis=0)
        hi = np.max([m.bounds[1] for m in malhas], axis=0)
        centro = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
        comps, partes_cfg = [], []
        for m, (_, nome, fil) in zip(malhas, ob["partes"]):
            m = m.copy(); m.apply_translation(-centro)
            sub.append(malha_xml(oid, m))
            comps.append(f'<component p:path="/3D/Objects/object_1.model" objectid="{oid}" p:UUID="{uid()}" '
                         f'transform="1 0 0 0 1 0 0 0 1 0 0 0"/>')
            partes_cfg.append(f'''    <part id="{oid}" subtype="normal_part">
      <metadata key="name" value="{nome}"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
      <metadata key="extruder" value="{fil}"/>
      <mesh_stat face_count="{len(m.faces)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>
    </part>''')
            oid += 1
        pid = 100 + k
        top.append(f' <object id="{pid}" p:UUID="{uid()}" type="model"><components>{"".join(comps)}</components></object>\n')
        x, y = ob["pos"]
        build.append(f'  <item objectid="{pid}" p:UUID="{uid()}" transform="1 0 0 0 1 0 0 0 1 {x} {y} 0" printable="1"/>\n')
        extra = f'\n    <metadata key="layer_height" value="{ob["camada"]}"/>' if ob.get("camada") else ""
        cfg.append(f'''  <object id="{pid}">
    <metadata key="name" value="{ob["nome"]}"/>
    <metadata key="extruder" value="{ob["partes"][0][2]}"/>{extra}
{chr(10).join(partes_cfg)}
  </object>''')
        inst.append(f'''    <model_instance>
      <metadata key="object_id" value="{pid}"/>
      <metadata key="instance_id" value="0"/>
      <metadata key="identify_id" value="{200 + k}"/>
    </model_instance>''')

    NS = ('xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
          'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
          'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p"')
    modelo = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
              ' <metadata name="Application">BambuStudio-01.09.07.52</metadata>\n'
              ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
              f' <metadata name="Title">{nome_placa}</metadata>\n'
              f' <resources>\n{"".join(top)} </resources>\n <build p:UUID="{uid()}">\n{"".join(build)} </build>\n</model>\n')
    objs = (f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" {NS}>\n'
            ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
            f' <resources>\n{"".join(sub)} </resources>\n <build/>\n</model>\n')
    model_cfg = (f'<?xml version="1.0" encoding="UTF-8"?>\n<config>\n{chr(10).join(cfg)}\n  <plate>\n'
                 '    <metadata key="plater_id" value="1"/>\n'
                 f'    <metadata key="plater_name" value="{nome_placa}"/>\n'
                 '    <metadata key="locked" value="false"/>\n'
                 f'{chr(10).join(inst)}\n  </plate>\n</config>\n')
    n = len(FILAMENTOS)
    proj = {
        "name": "project_settings", "from": "project", "version": "01.09.07.52",
        "printer_settings_id": "Bambu Lab A1 0.4 nozzle", "printer_model": "Bambu Lab A1",
        "print_settings_id": "0.20mm Standard @BBL A1",
        "inherits_group": [""] + ["Bambu PLA Basic @BBL A1"] * n + [""],
        "nozzle_diameter": ["0.4"], "layer_height": str(camada),
        "filament_settings_id": ["Bambu PLA Basic @BBL A1"] * n,
        "filament_ids": ["GFA00"] * n, "filament_type": ["PLA"] * n, "filament_vendor": ["Bambu Lab"] * n,
        "filament_colour": [c for _, c in FILAMENTOS],
        "flush_volumes_matrix": [("0" if i == j else "280") for i in range(n) for j in range(n)],
        "flush_volumes_vector": ["140", "140"] * n, "flush_multiplier": "1",
        "brim_type": "auto_brim", "enable_support": "0", "sparse_infill_density": "15%",
        "sparse_infill_pattern": "gyroid", "wall_loops": "3",
    }
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
            ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    mrels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
             ' <Relationship Target="/3D/Objects/object_1.model" Id="rel-1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    ctypes = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
              ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
              ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
              ' <Default Extension="png" ContentType="image/png"/>\n'
              ' <Default Extension="config" ContentType="text/xml"/>\n</Types>\n')
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ctypes)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", modelo)
        z.writestr("3D/_rels/3dmodel.model.rels", mrels)
        z.writestr("3D/Objects/object_1.model", objs)
        z.writestr("Metadata/model_settings.config", model_cfg)
        z.writestr("Metadata/project_settings.config", json.dumps(proj, indent=4))
    print("ok", saida)


if __name__ == "__main__":
    S = "saida/"
    C = MESA / 2
    montar(S + "snes_carcaca_colorida.3mf", [
        {"nome": "Carcaca SNES (dock Switch 2)", "pos": (C, C),
         "partes": [(S + "carcaca_cinza.stl", "Corpo cinza", 1), (S + "carcaca_roxo.stl", "Botoes roxos", 2)]},
    ], camada=0.2, nome_placa="Carcaca SNES")
    montar(S + "controle_colorido.3mf", [
        {"nome": "Controle Jadiel Bruna Alfredo", "pos": (C, C - 25), "camada": 0.12,
         "partes": [(S + "controle_corpo.stl", "Corpo", 1), (S + "controle_botoes.stl", "Botoes ABXY", 2),
                    (S + "controle_preto.stl", "Cruz e nomes", 3), (S + "controle_vermelho.stl", "Coracoes", 4)]},
        {"nome": "Plugue do cabo", "pos": (C, C + 40), "camada": 0.12,
         "partes": [(S + "controle_plugue.stl", "Plugue", 3)]},
    ], camada=0.12, nome_placa="Controle + plugue")
