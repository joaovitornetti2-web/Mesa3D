#!/usr/bin/env python3
"""Analisa e corrige um 3MF do Bambu Studio pintado por triângulo (paint_color, AMS).

  pintura_3mf.py projeto.3mf                     # relatório: cores, trocas por camada, purga estimada
  pintura_3mf.py projeto.3mf --limpar 3 -o novo.3mf [--suporte] [--purga-no-preenchimento]
  pintura_3mf.py projeto.3mf --separar pasta/    # um STL por cor + 3mf de prévia (para vistas.py --cores)

--limpar A    recolore ilhas de cor com área < A mm² com a cor vizinha dominante (pintura de IA
              deixa pontinhos soltos; cada um força uma troca de cor naquela camada).
--suporte     liga suporte em árvore (tree(auto)), não só na mesa.
--purga-no-preenchimento  flush_into_infill + flush_into_support (menos desperdício na rampa).

Trocas são estimadas por camada (cores presentes na faixa de z de cada camada); a purga usa a
flush_volumes_matrix do próprio projeto. É estimativa – o Bambu Studio dá o número real ao fatiar.
"""
import argparse, json, re, zipfile
from pathlib import Path
import numpy as np, trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

COD = {"4": 1, "8": 2, "0C": 3, "1C": 4, "2C": 5, "3C": 6, "4C": 7, "5C": 8}
COD_INV = {v: k for k, v in COD.items()}


def objeto(z):
    return next(n for n in z.namelist() if n.startswith("3D/Objects/") and n.endswith(".model"))


def ler(caminho):
    z = zipfile.ZipFile(caminho)
    o = z.read(objeto(z)).decode()
    V = np.array(re.findall(r'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', o), float)
    T = re.findall(r'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"([^/]*)/>', o)
    F = np.array([t[:3] for t in T], int)
    C = np.array([COD.get((re.search(r'paint_color="([0-9A-Fa-f]+)"', t[3]) or [None, "?"])[1], 0) for t in T])
    cfg = json.loads(z.read("Metadata/project_settings.config"))
    return V, F, C, cfg


def trocas(V, F, C, L):
    z0 = V[:, 2].min(); zt = V[F][:, :, 2]
    lo, hi = zt.min(1) - z0, zt.max(1) - z0
    n = int(np.ceil((V[:, 2].max() - z0) / L)); k_max = int(C.max())
    pres = np.zeros((n, k_max + 1), bool)
    for k in range(1, k_max + 1):
        a = np.floor(lo[C == k] / L).astype(int); b = np.floor(hi[C == k] / L).astype(int)
        d = np.zeros(n + 1, int); np.add.at(d, a, 1); np.add.at(d, b + 1, -1)
        pres[:, k] = np.cumsum(d)[:n] > 0
    nc = pres[:, 1:].sum(1)
    return int(np.maximum(nc - 1, 0).sum() + (nc > 1).sum()), int((nc > 1).sum()), n


def limpar(V, F, C, area_min, voltas=6):
    m = trimesh.Trimesh(V, F, process=False)
    adj, A, C = m.face_adjacency, m.area_faces, C.copy()
    total = 0
    for _ in range(voltas):
        mesma = C[adj[:, 0]] == C[adj[:, 1]]
        e = adj[mesma]
        g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(F), len(F)))
        _, lab = connected_components(g, directed=False)
        peq = np.bincount(lab, weights=A)[lab] < area_min
        votos = {}
        for a, b in adj[~mesma]:
            for x, y in ((a, b), (b, a)):
                if peq[x] and not peq[y]:
                    votos.setdefault(lab[x], np.zeros(9))[C[y]] += 1
        mudou = 0
        for comp, d in votos.items():
            nova = int(np.argmax(d)); sel = lab == comp
            if nova and (C[sel] != nova).any():
                C[sel] = nova; mudou += int(sel.sum())
        total += mudou
        if not mudou:
            break
    return C, total


def relatorio(V, F, C, cfg):
    m = trimesh.Trimesh(V, F, process=False)
    L = float(cfg.get("layer_height", 0.2))
    cores = cfg.get("filament_colour", [])
    print(f"tamanho {m.extents.round(1)} mm, {len(F)} triângulos, fechada={trimesh.Trimesh(V, F).is_watertight}")
    for k in range(1, int(C.max()) + 1):
        print(f"  filamento {k} {cores[k - 1] if k <= len(cores) else ''}: {100 * (C == k).mean():.1f}% dos triângulos")
    fm = [float(x) for x in cfg.get("flush_volumes_matrix", [])]
    media = np.mean([x for x in fm if x > 0]) * float(cfg.get("flush_multiplier", ["1"])[0]) if fm else 0
    for camada in sorted({L, 0.2}):
        t, multi, n = trocas(V, F, C, camada)
        g = t * media / 1000 * 1.24
        print(f"  camada {camada}: {n} camadas, {multi} com 2+ cores -> ~{t} trocas, purga ~{g:.0f} g"
              f" (matriz do projeto: ~{media:.0f} mm³/troca){'  <- do projeto' if camada == L else ''}")
    print(f"  suporte: {'ligado ' + cfg.get('support_type', '') if cfg.get('enable_support') == '1' else 'DESLIGADO'}"
          f" | purga no preenchimento: {cfg.get('flush_into_infill')} | no suporte: {cfg.get('flush_into_support')}")


def escrever(orig, C, saida, ajustes):
    zin = zipfile.ZipFile(orig); obj = objeto(zin)
    zout = zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED)
    for info in zin.infolist():
        dados = zin.read(info.filename)
        if info.filename == obj:
            it = iter(C.tolist()); n = [0]

            def troca(_):
                n[0] += 1
                return f'paint_color="{COD_INV[next(it)]}"'
            dados = re.sub(r'paint_color="[0-9A-Fa-f]+"', troca, dados.decode()).encode()
            assert n[0] == len(C)
        elif info.filename == "Metadata/project_settings.config" and ajustes:
            c = json.loads(dados); c.update(ajustes)
            dados = json.dumps(c, indent=4, ensure_ascii=False).encode()
        zout.writestr(info, dados)
    zout.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("projeto")
    ap.add_argument("--limpar", type=float)
    ap.add_argument("-o", "--saida")
    ap.add_argument("--suporte", action="store_true")
    ap.add_argument("--purga-no-preenchimento", action="store_true")
    ap.add_argument("--separar")
    a = ap.parse_args()
    V, F, C, cfg = ler(a.projeto)
    if (C == 0).any():
        print(f"aviso: {(C == 0).sum()} triângulos sem pintura (ficam com o filamento do objeto)")
    print("== original"); relatorio(V, F, C, cfg)
    if a.limpar:
        C, n = limpar(V, F, C, a.limpar)
        print(f"== ilhas < {a.limpar} mm² recoloridas: {n} triângulos ({100 * n / len(F):.1f}%)")
        relatorio(V, F, C, cfg)
    if a.separar:
        p = Path(a.separar); p.mkdir(parents=True, exist_ok=True); cena = trimesh.Scene()
        for k in range(1, int(C.max()) + 1):
            s = trimesh.Trimesh(V, F[C == k], process=False); s.remove_unreferenced_vertices()
            s.export(p / f"cor{k}.stl"); cena.add_geometry(s, node_name=f"{k}_cor", geom_name=f"{k}_cor")
        cena.export(p / "cores.3mf")
        print("prévia:", p / "cores.3mf", "| cores p/ vistas.py:", ",".join(cfg.get("filament_colour", [])))
    if a.saida:
        ajustes = {}
        if a.suporte:
            ajustes.update(enable_support="1", support_type="tree(auto)", support_on_build_plate_only="0")
        if a.purga_no_preenchimento:
            ajustes.update(flush_into_infill="1", flush_into_support="1")
        escrever(a.projeto, C, a.saida, ajustes)
        print("gravado", a.saida)


if __name__ == "__main__":
    main()
