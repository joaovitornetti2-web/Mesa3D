#!/usr/bin/env python3
"""Folha de vistas de um modelo — o "olho" do Claude para conferir e iterar.

Uso:
  vistas.py MODELO [-o saida.png] [--tam 560] [--bonito]
            [--corte y|x|z[:mm]] [--ref imagem.png[:vista]]... [--antes MODELO_ANTIGO]

MODELO: .scad .stl .obj .3mf .glb/.gltf .ply
  Arquivos com várias peças (3mf/glb/obj com objetos separados) saem coloridos,
  uma cor por peça.

Folha principal (3×2): FRENTE, LADO, TOPO / BAIXO, 3/4, CORTE — com régua em mm.
  --corte   plano do corte: y (padrão, visto de frente), x (visto de lado) ou
            z (visto de cima). ":mm" = posição medida a partir do mínimo daquele
            eixo; sem ela, corta no meio. Ex.: --corte z:1.5 (fatia rente ao fundo).
  --ref     imagem de referência (foto, desenho, render) comparada com a silhueta
            de uma vista (frente por padrão; aceita frente, lado, topo, baixo,
            tras, esquerda). Fundo liso ou PNG transparente funcionam melhor.
            Acrescenta uma linha: referência | modelo | sobreposição, com IoU e
            diferença de proporção. Pode repetir --ref para várias vistas.
  --antes   versão anterior do modelo: gera também <saida>_antes_depois.png com
            antes | depois | diferença (verde = adicionado, vermelho = removido,
            amarelo = superfície mudou), no mesmo enquadramento e escala.
  --vista   só uma vista (frente, lado, topo, baixo, iso…) numa imagem grande; com
            --tam 1000+ para enxergar detalhe fino (traço de logo, texto).
  --cores   cor de cada peça na ordem (#hex ou nome: preto, branco, creme, verde…),
            para a prévia sair com as cores de filamento reais.
  --bonito  Cycles com luz de estúdio (~20 s): para mostrar ao usuário.
            Padrão: Workbench com cavity e contorno (~5 s), melhor para conferir forma.

Falta openscad/blender? rode scripts/setup_ambiente.sh.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image, ImageChops, ImageDraw, ImageFont

AQUI = Path(__file__).resolve().parent
FUNDO = (236, 236, 240)
ROTULOS = {"frente": "FRENTE (de -Y)", "lado": "LADO DIREITO (de +X)", "topo": "TOPO (de cima)",
           "baixo": "BAIXO (peça virada de lado)", "iso": "3/4", "tras": "TRÁS (de +Y)",
           "esquerda": "LADO ESQUERDO (de -X)"}
# eixos de tela (direita, cima) de cada vista ortográfica: índice do eixo e sinal
EIXOS_TELA = {"frente": ((0, 1), (2, 1)), "tras": ((0, -1), (2, 1)),
              "lado": ((1, 1), (2, 1)), "esquerda": ((1, -1), (2, 1)),
              "topo": ((0, 1), (1, 1)), "baixo": ((0, -1), (1, 1))}


NOMES_COR = {"preto": "#262626", "branco": "#f0f0f0", "vermelho": "#c0282d", "verde": "#556b2f",
             "creme": "#f2efe0", "cinza": "#8a8a8f", "azul": "#2f5fa8", "amarelo": "#e8c030"}


def cor_rgb(c):
    """'#rrggbb' ou nome -> (r, g, b) linear 0-1 para o Blender."""
    h = NOMES_COR.get(c.strip().lower(), c.strip()).lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in srgb]


def fonte(px):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, px)
    return ImageFont.load_default()


# ---------------------------------------------------------------- malhas
def carregar_pecas(entrada: Path, tmp: Path, prefixo: str):
    """Converte qualquer entrada em uma lista de STLs (uma por peça) + malha unida."""
    ext = entrada.suffix.lower()
    if ext == ".scad":
        stl = tmp / f"{prefixo}.stl"
        r = subprocess.run(["openscad", "-o", str(stl), str(entrada)],
                           capture_output=True, text=True)
        if r.returncode != 0 or not stl.exists():
            sys.exit("OpenSCAD falhou:\n" + r.stderr[-2000:])
        pecas = [trimesh.load(stl, force="mesh")]
    else:
        obj = trimesh.load(entrada)
        if isinstance(obj, trimesh.Scene):
            # ordem estável por nome (o 3mf não guarda a ordem de inserção): --cores segue esta ordem
            nomes = sorted(obj.graph.nodes_geometry)
            pecas = []
            for n in nomes:
                tf, g = obj.graph[n]
                geo = obj.geometry[g]
                if isinstance(geo, trimesh.Trimesh) and len(geo.faces):
                    pecas.append(geo.copy().apply_transform(tf))
                    print(f"  peça {len(pecas)}: {n}")
        else:
            pecas = [obj]
        if ext in (".glb", ".gltf"):  # glTF é Y-para-cima; impressão é Z-para-cima
            rot = trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0])
            for p in pecas:
                p.apply_transform(rot)
    if not pecas:
        sys.exit(f"nenhuma malha em {entrada}")
    caminhos = []
    for i, p in enumerate(pecas):
        c = tmp / f"{prefixo}_{i}.stl"
        p.export(c)
        caminhos.append(str(c))
    return caminhos, trimesh.util.concatenate(pecas), pecas


def renderizar(malhas, pasta: Path, vistas, tam, motor, centro, raio, ortho, cores=None):
    pasta.mkdir(exist_ok=True)
    cfg = pasta / "cfg.json"
    cfg.write_text(json.dumps({"malhas": malhas, "saida": str(pasta), "tam": tam,
                               "motor": motor, "centro": list(centro), "raio": raio,
                               "ortho": ortho, "vistas": vistas, "cores": cores}))
    cmd = ["blender", "-b", "--factory-startup", "-P", str(AQUI / "_blender_vistas.py"),
           "--", str(cfg)]
    if motor == "WORKBENCH" and shutil.which("xvfb-run"):
        cmd = ["xvfb-run", "-a"] + cmd
    r = subprocess.run(cmd, capture_output=True, text=True)
    falta = [v for v in vistas if not (pasta / f"{v}.png").exists()]
    if r.returncode != 0 or falta:
        sys.exit("Blender falhou:\n" + (r.stdout + r.stderr)[-3000:])
    return {v: Image.open(pasta / f"{v}.png").convert("RGBA") for v in vistas}


# ---------------------------------------------------------------- desenho
def sobre_fundo(img_rgba, cor=FUNDO):
    base = Image.new("RGBA", img_rgba.size, (*cor, 255))
    return Image.alpha_composite(base, img_rgba).convert("RGB")


def mascara(img_rgba):
    return np.array(img_rgba.split()[-1]) > 127


def regua(d, x, y, mm_px, largura, f):
    alvo = 1
    for mm in (1, 2, 5, 10, 20, 25, 50, 100, 200):
        if mm / mm_px > largura / 3:
            break
        alvo = mm
    px = alvo / mm_px
    d.line([(x, y), (x + px, y)], fill=(30, 30, 30), width=3)
    for xx in (x, x + px):
        d.line([(xx, y - 6), (xx, y + 6)], fill=(30, 30, 30), width=3)
    d.text((x + px + 8, y - 9), f"{alvo:g} mm", fill=(30, 30, 30), font=f)


def painel(folha, img, x, y, T, titulo, f, mm_px=None, linhas=()):
    folha.paste(img, (x, y))
    d = ImageDraw.Draw(folha)
    d.rectangle([x, y, x + T - 1, y + T - 1], outline=(180, 180, 185), width=2)
    d.text((x + 12, y + 10), titulo, fill=(40, 40, 40), font=f)
    for i, t in enumerate(linhas):
        d.text((x + 12, y + 36 + 24 * i), t, fill=(40, 40, 40), font=f)
    if mm_px:
        regua(d, x + 16, y + T - 24, mm_px, T, f)


def corte(malha, pecas, eixo, pos_mm, centro, mm_px, T, fundo_vista):
    """Seção exata por um plano, peça por peça (peças encostadas confundem a montagem dos
    polígonos se cortadas juntas), desenhada na mesma escala da vista."""
    i = "xyz".index(eixo)
    vista = {"y": "frente", "x": "lado", "z": "topo"}[eixo]
    origem = np.array(centro, float)
    if pos_mm is not None:
        origem[i] = malha.bounds[0][i] + pos_mm
    normal = np.zeros(3)
    normal[i] = 1
    img = sobre_fundo(fundo_vista)
    # silhueta da vista bem clara, só para contexto
    img = Image.blend(img, Image.new("RGB", img.size, FUNDO), 0.75)
    (ex, sx), (ey, sy) = EIXOS_TELA[vista]
    polys = []
    for peca in pecas:
        # desloca 1 µm: plano passando exatamente sobre vértices gera seção degenerada
        secao = peca.section(plane_origin=origem + normal * 1e-3, plane_normal=normal)
        if secao is None:
            continue
        # projeta no plano da tela e deixa o trimesh/shapely montar polígonos com furos
        v2 = np.column_stack([sx * (secao.vertices[:, ex] - centro[ex]),
                              sy * (secao.vertices[:, ey] - centro[ey])])
        plano = trimesh.path.Path2D(entities=[e.copy() for e in secao.entities], vertices=v2)
        # par-ímpar com todos os laços fechados (furos ficam vazios). O polygons_full do trimesh
        # perdia laços em silêncio em malhas complexas (amazona: 1 de 4 regiões) – não use.
        from shapely.geometry import Polygon
        from shapely.ops import unary_union
        acc = None
        for laco in plano.discrete:
            if len(laco) >= 3:
                pg = Polygon(laco).buffer(0)
                if pg.area > 0:
                    acc = pg if acc is None else acc.symmetric_difference(pg)
        if acc is not None:
            acc = unary_union(acc)
            polys += [g for g in getattr(acc, "geoms", [acc]) if g.area > 0]
    area = 0.0
    if polys:
        def px(coords):
            return [(T / 2 + u / mm_px, T / 2 - w / mm_px) for u, w in coords]

        acum = Image.new("L", (T, T), 0)
        dm = ImageDraw.Draw(acum)
        for pg in polys:
            dm.polygon(px(pg.exterior.coords), fill=255)
            for furo in pg.interiors:
                dm.polygon(px(furo.coords), fill=0)
        cheio = np.array(acum) > 127
        area = sum(pg.area for pg in polys)
        arr = np.array(img)
        arr[cheio] = (205, 70, 60)
        yy, xx = np.mgrid[0:T, 0:T]
        arr[cheio & (((xx + yy) // 4) % 3 == 0)] = (150, 40, 35)  # hachura
        img = Image.fromarray(arr)
        d = ImageDraw.Draw(img)
        for pg in polys:
            for anel in [pg.exterior, *pg.interiors]:
                d.line(px(anel.coords), fill=(60, 15, 10), width=2)
    pos = origem[i] - malha.bounds[0][i]
    return img, vista, f"plano {eixo.upper()} = {pos:.1f} mm (do mínimo)", f"área {area:.0f} mm²"


def mascara_referencia(caminho):
    ref = Image.open(caminho)
    if ref.mode in ("RGBA", "LA") or "transparency" in ref.info:
        a = np.array(ref.convert("RGBA"))[..., 3]
        if a.min() < 128:
            return ref.convert("RGBA"), a > 127
    g = np.array(ref.convert("L")).astype(float)
    borda = np.concatenate([g[0], g[-1], g[:, 0], g[:, -1]])
    fundo = np.median(borda)
    m = np.abs(g - fundo) > max(25, 2.5 * borda.std())
    return ref.convert("RGBA"), m


def caixa(m):
    ys, xs = np.nonzero(m)
    if len(xs) == 0:
        return None
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def comparar_ref(ref_path, img_vista, T):
    ref_rgba, m_ref = mascara_referencia(ref_path)
    m_mod = mascara(img_vista)
    cr, cm = caixa(m_ref), caixa(m_mod)
    if cr is None or cm is None:
        return None
    # escala a silhueta da referência para a altura da do modelo e centraliza
    rw, rh = cr[2] - cr[0], cr[3] - cr[1]
    mw, mh = cm[2] - cm[0], cm[3] - cm[1]
    esc = mh / rh
    nw, nh = max(1, round(rw * esc)), mh
    recorte = Image.fromarray(m_ref[cr[1]:cr[3], cr[0]:cr[2]].astype(np.uint8) * 255)
    recorte = recorte.resize((nw, nh), Image.NEAREST)
    alinhada = Image.new("L", (T, T), 0)
    cx = (cm[0] + cm[2]) // 2
    alinhada.paste(recorte, (cx - nw // 2, cm[1]))
    m_ref_al = np.array(alinhada) > 127
    inter = (m_ref_al & m_mod).sum()
    uniao = (m_ref_al | m_mod).sum()
    iou = inter / uniao if uniao else 0
    prop = (mw / mh) / (rw / rh)
    arr = np.full((T, T, 3), 250, np.uint8)
    arr[m_mod & ~m_ref_al] = (220, 70, 60)    # só no modelo
    arr[m_ref_al & ~m_mod] = (60, 110, 220)   # só na referência
    arr[m_ref_al & m_mod] = (175, 175, 180)   # coincide
    sobre = Image.fromarray(arr)
    # referência original, cabendo no painel
    ref_img = sobre_fundo(ref_rgba, (255, 255, 255))
    ref_img.thumbnail((T - 20, T - 60))
    painel_ref = Image.new("RGB", (T, T), (255, 255, 255))
    painel_ref.paste(ref_img, ((T - ref_img.width) // 2, 50 + (T - 60 - ref_img.height) // 2))
    if prop > 1.03:
        txt_prop = f"modelo {100 * (prop - 1):.0f}% mais largo que a ref."
    elif prop < 0.97:
        txt_prop = f"modelo {100 * (1 / prop - 1):.0f}% mais estreito que a ref."
    else:
        txt_prop = "proporção larg/alt confere (±3%)"
    return painel_ref, sobre, iou, txt_prop


def diferenca(antes, depois):
    ma, md = mascara(antes), mascara(depois)
    ga = np.array(sobre_fundo(antes).convert("L")).astype(int)
    gd = np.array(sobre_fundo(depois).convert("L")).astype(int)
    arr = np.array(sobre_fundo(depois))
    arr = (arr * 0.35 + 255 * 0.65).astype(np.uint8)  # depois, desbotado
    mudou = ma & md & (np.abs(ga - gd) > 30)
    arr[mudou] = (235, 190, 30)
    arr[md & ~ma] = (50, 170, 70)
    arr[ma & ~md] = (215, 50, 45)
    n = int(mudou.sum() + (md & ~ma).sum() + (ma & ~md).sum())
    return Image.fromarray(arr), n


# ---------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("entrada")
    ap.add_argument("-o", "--saida")
    ap.add_argument("--tam", type=int, default=560)
    ap.add_argument("--bonito", action="store_true")
    ap.add_argument("--corte", default="y")
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--antes")
    ap.add_argument("--vista", choices=list(ROTULOS), help="só esta vista, numa imagem grande (use --tam 1000+)")
    ap.add_argument("--cores", help="cor de cada peça, na ordem do arquivo: #222222,#f2efe2,#556b2f "
                    "ou nomes preto,branco,vermelho,verde,creme,cinza,azul,amarelo")
    a = ap.parse_args()
    cores = [cor_rgb(c) for c in a.cores.split(",")] if a.cores else None

    faltam = [p for p in ("blender",) + (("openscad",) if a.entrada.endswith(".scad") else ())
              if not shutil.which(p)]
    if faltam:
        sys.exit(f"Falta instalar: {', '.join(faltam)}. Rode: bash {AQUI / 'setup_ambiente.sh'}")

    entrada = Path(a.entrada).resolve()
    saida = Path(a.saida) if a.saida else entrada.with_name(entrada.stem + "_vistas.png")
    motor = "CYCLES" if a.bonito else "WORKBENCH"
    T = a.tam
    eixo, _, pos = a.corte.lower().partition(":")
    if eixo not in "xyz" or len(eixo) != 1:
        sys.exit("--corte deve ser x, y ou z (ex.: z:1.5)")
    pos_mm = float(pos) if pos else None

    refs = []
    for r in a.ref:
        caminho, _, vista = r.rpartition(":") if r.rsplit(":", 1)[-1] in EIXOS_TELA else (r, "", "frente")
        refs.append((Path(caminho or r), vista or "frente"))

    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        malhas, unida, pecas = carregar_pecas(entrada, tmp, "novo")
        caixas = [unida.bounds]
        if a.antes:
            malhas_antes, unida_antes, _ = carregar_pecas(Path(a.antes).resolve(), tmp, "antigo")
            caixas.append(unida_antes.bounds)
        mn = np.min([c[0] for c in caixas], axis=0)
        mx = np.max([c[1] for c in caixas], axis=0)
        centro = (mn + mx) / 2
        raio = float(np.linalg.norm(mx - mn) / 2) or 1.0
        ortho = raio * 2.15
        mm_px = ortho / T

        if a.vista:  # imagem única e grande de uma vista (para ver detalhe: logo, texto, textura)
            img = renderizar(malhas, tmp / "novo", [a.vista], T, motor, centro, raio, ortho, cores)[a.vista]
            folha = Image.new("RGB", (T, T + 50), (255, 255, 255))
            painel(folha, sobre_fundo(img), 0, 50, T, ROTULOS[a.vista], fonte(22),
                   None if a.vista == "iso" else mm_px)
            ImageDraw.Draw(folha).text((14, 12), entrada.name, fill=(20, 20, 20), font=fonte(24))
            folha.save(saida)
            print(saida)
            return
        vistas = ["frente", "lado", "topo", "baixo", "iso"]
        vistas += [v for _, v in refs if v not in vistas]
        imgs = renderizar(malhas, tmp / "novo", vistas, T, motor, centro, raio, ortho, cores)

        dx, dy, dz = unida.extents
        linhas_ref = len(refs)
        topo_h = 60
        folha = Image.new("RGB", (3 * T, topo_h + (2 + linhas_ref) * T), (255, 255, 255))
        d = ImageDraw.Draw(folha)
        f_tit, f_txt = fonte(24), fonte(18)
        extra = f"   ·   {len(malhas)} peças" if len(malhas) > 1 else ""
        d.text((16, 16), f"{entrada.name}   —   X {dx:.1f} × Y {dy:.1f} × Z {dz:.1f} mm{extra}",
               fill=(20, 20, 20), font=f_tit)

        for i, nome in enumerate(["frente", "lado", "topo", "baixo", "iso"]):
            x, y = (i % 3) * T, topo_h + (i // 3) * T
            painel(folha, sobre_fundo(imgs[nome]), x, y, T, ROTULOS[nome], f_txt,
                   None if nome == "iso" else mm_px)
        img_c, vista_c, l1, l2 = corte(unida, pecas, eixo, pos_mm, centro, mm_px, T,
                                       imgs[{"y": "frente", "x": "lado", "z": "topo"}[eixo]])
        painel(folha, img_c, 2 * T, topo_h + T, T, f"CORTE (visto como {vista_c})", f_txt,
               mm_px, [l1, l2])

        resumo = []
        for k, (ref, vista) in enumerate(refs):
            y = topo_h + (2 + k) * T
            res = comparar_ref(ref, imgs[vista], T)
            if res is None:
                d.text((16, y + 16), f"Não achei silhueta em {ref.name} (fundo liso ajuda).",
                       fill=(180, 30, 30), font=f_txt)
                continue
            p_ref, sobre, iou, txt = res
            painel(folha, p_ref, 0, y, T, f"REFERÊNCIA: {ref.name}", f_txt)
            painel(folha, sobre_fundo(imgs[vista]), T, y, T, f"MODELO ({vista})", f_txt, mm_px)
            painel(folha, sobre, 2 * T, y, T, f"SOBREPOSIÇÃO  IoU {iou:.0%}", f_txt, None,
                   [txt, "vermelho = só no modelo", "azul = só na referência"])
            resumo.append(f"ref {ref.name} ({vista}): IoU {iou:.0%}, {txt}")
        folha.save(saida)
        print(saida)
        for r in resumo:
            print(r)

        if a.antes:
            ad = ["frente", "lado", "topo", "baixo", "iso"]
            imgs_a = renderizar(malhas_antes, tmp / "antigo", ad, T, motor, centro, raio, ortho, cores)
            comp = Image.new("RGB", (3 * T, topo_h + len(ad) * T), (255, 255, 255))
            dc = ImageDraw.Draw(comp)
            dc.text((16, 16), f"{Path(a.antes).name}  →  {entrada.name}   (mesma escala)",
                    fill=(20, 20, 20), font=f_tit)
            total = 0
            for k, nome in enumerate(ad):
                y = topo_h + k * T
                dif, n = diferenca(imgs_a[nome], imgs[nome])
                total += n
                m = None if nome == "iso" else mm_px
                painel(comp, sobre_fundo(imgs_a[nome]), 0, y, T, f"ANTES · {ROTULOS[nome]}", f_txt, m)
                painel(comp, sobre_fundo(imgs[nome]), T, y, T, f"DEPOIS · {ROTULOS[nome]}", f_txt, m)
                painel(comp, dif, 2 * T, y, T, "DIFERENÇA", f_txt, None,
                       ["verde = adicionado", "vermelho = removido", "amarelo = superfície mudou"]
                       if k == 0 else [f"{n} px mudaram"])
            saida2 = saida.with_name(saida.stem + "_antes_depois.png")
            comp.save(saida2)
            print(saida2)
            print("sem diferença visível" if total == 0 else f"{total} px mudaram no total")


if __name__ == "__main__":
    main()
