#!/usr/bin/env python3
"""Gera as criaturas do site no Meshy (texto -> 3D, textura, separação em 4 cores para o AMS).
Cada peça: preview (20 cr) -> refine (10 cr) -> multi-color-print (10 cr) -> baixa model.glb e model.3mf.
Retomável: o estado fica em estado.json e cada envio tem operation-id fixo (repetir não cobra de novo).
Uso: python3 models/meshy/lote_criaturas.py [peça ...]"""
import json
import os
import subprocess
import sys
import time
import threading
from concurrent.futures import ThreadPoolExecutor

TRAVA = threading.Lock()

AQUI = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(AQUI, "20261204_225238_melhorias-meshy_4333")
ESTADO = os.path.join(AQUI, "estado.json")
WS = os.path.dirname(os.path.dirname(AQUI))
MESHY = ["npm", "exec", "--yes", "--package=meshy-cli@0.4.0", "--", "meshy"]
COMUM = ["--workspace", WS, "--output-schema", "v1", "--format", "json", "--no-update-check"]

ESTILO = ("Cute stylized collectible figurine, hand-sculpted vinyl toy look, smooth clean surfaces, chunky solid "
          "shapes with no thin fragile parts, designed for FDM 3D printing. ")
BASE = "Standing on a round flat display base. "
TEX = "Flat solid toy colors with crisp borders, no gradients, no texture noise, only these 4 colors: "

PECAS = {
    "fantasminha": (ESTILO + BASE + "A chubby little ghost with a wavy blob body and a curly smoke tail, an oversized crooked "
                    "wizard hat, one hand waving and the other holding a d20 die, one eyebrow raised, big round eyes, "
                    "open happy mouth with the tongue sticking out.",
                    TEX + "pastel pink body, glossy black eyes and mouth, white eye highlights, red wizard hat, red d20 and red cheeks."),
    "gosminha": (ESTILO + "A round jelly slime blob melting onto the ground with drips around its sides, a six-sided die stuck "
                 "on top of its head, a curly cowlick, bubbles trapped inside, big eyes and tongue licking the corner of its mouth.",
                 TEX + "pastel pink slime body, black eyes and mouth, white highlights and bubbles, red die and red tongue."),
    "olhinho": (ESTILO + "A single big cartoon eyeball creature with a sleepy half-closed eyelid, two small curved horns, "
                "little bat wings spread to the sides, standing on short legs on a small rock, glancing sideways.",
                TEX + "pink eyelid, horns, wings and rock, white eyeball, black pupil, red iris and thin red veins."),
    "caveirinha": (ESTILO + "A cute little cartoon skull sitting on two crossed bones, deep round eye sockets, heart-shaped "
                   "nose hole, small square teeth, a tiny crack on the cranium and a crown of five little flowers on top.",
                   TEX + "white bone, black eye sockets and nose, red flower petals, white flower centers."),
    "morceguinho": (ESTILO + "A round chubby baby bat wearing a floppy night cap with a pompom, huge ears, one tiny fang, "
                    "wings open wide for a hug, standing on top of a crescent moon.",
                    TEX + "pastel pink bat body, black eyes and mouth, white fang and white pompom, red night cap and red moon."),
    "agentinho": (ESTILO + BASE + "A chibi kid paranormal investigator wearing a hoodie with the hood up and a long scarf, "
                  "holding a flashlight with both hands, big determined eyes, ready to go down to the basement.",
                  TEX + "black hoodie and pants, white scarf and white flashlight beam lens, skin pink face and hands, red scarf stripes and shoes."),
    "criaturinha": (ESTILO + BASE + "A small sitting chibi monster with one huge eye, two tiny fangs, stubby horns, a round "
                    "belly and little claws, friendly face that scares no one.",
                    TEX + "orange body, white eye and fangs, black pupil and mouth, red horns and claws."),
    "pedra": ("Smooth palm-sized worry stone fidget toy shaped as a sleepy round pebble character tucked in a little blanket, "
              "wearing a beanie with a pompom, closed eyes, a small floating letter Z attached to the beanie, and a smooth "
              "thumb-sized dimple on top. Flat bottom, compact rounded shape with no thin parts, for FDM 3D printing.",
              TEX + "grey stone body, red blanket, white beanie and white Z, black closed eyes."),
    "dragaozinho": (ESTILO + "A baby dragon sitting on top of a giant d20 die and hugging it like treasure, little horns, "
                    "small open wings, striped belly and the tail curled around the die.",
                    TEX + "red dragon, orange belly stripes and wings, white d20 die, black eyes and number engravings."),
    "corujurso": (ESTILO + BASE + "A chibi baby owlbear: fluffy bear body, owl face with a facial disc, small beak and huge "
                  "eyes, round bear ears with feather tufts, little arms with claws and small wings on its back.",
                  TEX + "orange-brown fur body, white facial disc, black eyes and claws, red beak."),
    "entidade": (ESTILO + BASE + "A hooded spectral entity in a tattered cloak floating above a swirl of mist, an empty dark "
                 "face with two glowing eyes, long clawed hands coming out of the sleeves, wisps of shadow rising.",
                 TEX + "black cloak, white mist and base, red glowing eyes and runes, dark grey hands."),
    "mascara": ("Decorative wall mask, front relief only with a completely flat back: a smooth serene face with hollow cut-out "
                "eyes, raised ritual markings (arcs and dots on the forehead and cheekbones), a few cracks and red tears "
                "running down. Solid, no thin parts, for FDM 3D printing.",
                TEX + "white face, black eye holes and cracks, red ritual markings and tears."),
    "minotauro": (ESTILO + BASE + "A stocky chibi minotaur warrior with big curved horns, a nose ring, a metal shoulder pad, "
                  "a leather loincloth and a double-bladed axe resting on its shoulder, base with small rocks.",
                  TEX + "brown fur, white horns and axe blades, black hooves and eyes, red loincloth and nose ring."),
    "goblin": (ESTILO + BASE + "A chibi goblin tinkerer with huge ears, a pointy nose and a toothy grin, goggles on the "
               "forehead, a leather apron, a giant wrench in one hand and a gear backpack with a small chimney.",
               TEX + "green skin, brown apron and backpack, white goggles lenses and teeth, red gear details."),
    "aberracao": (ESTILO + "A chibi insect-like storm aberration with armored carapace plates, six eyes, mandibles, four thin "
                  "but sturdy legs and red crystals growing from its back, on a round cracked ground base.",
                  TEX + "black carapace, red crystals and eyes, white mandibles, grey cracked base."),
    "gargula": ("A dragon gargoyle statue crouching on a stone pedestal, wings half open, horns swept back, claws gripping "
                "the edge, tail curled along the side, glowing eyes. Solid chunky sculpture with no thin fragile parts, "
                "designed for FDM 3D printing.",
                TEX + "grey stone dragon, dark grey pedestal, red glowing eyes, black claws and horns."),
}


def meshy(*args, timeout=300):
    for tent in range(4):
        r = subprocess.run(MESHY + list(args) + COMUM, capture_output=True, text=True, timeout=timeout, cwd=WS)
        try:
            return json.loads(r.stdout)
        except json.JSONDecodeError:
            time.sleep(10 * (tent + 1))
    raise RuntimeError(f"saída inválida: {r.stdout[-300:]} {r.stderr[-300:]}")


def carrega():
    return json.load(open(ESTADO)) if os.path.exists(ESTADO) else {}


def salva(e):
    tmp = ESTADO + ".tmp"
    json.dump(e, open(tmp, "w"), indent=1)
    os.replace(tmp, ESTADO)


def espera(recurso, tid, nome):
    while True:
        d = meshy(recurso, "get", tid)
        t = (d.get("result") or {}).get("task") or {}
        st = t.get("status")
        if st == "SUCCEEDED":
            return t
        if st in ("FAILED", "CANCELED", "EXPIRED"):
            raise RuntimeError(f"{nome}: {recurso} {st} {t.get('task_error')}")
        time.sleep(20)


def grava(nome, **campos):
    with TRAVA:
        e = carrega()
        e.setdefault(nome, {}).update(campos)
        salva(e)


def etapa(nome, chave, recurso, args, op):
    with TRAVA:
        tid = carrega().get(nome, {}).get(chave)
    if not tid:
        d = meshy(recurso, "create", *args, "--async", "--operation-id", op, "--project", PROJ, "--stage", f"{nome}-{chave}")
        if not d.get("ok"):
            raise RuntimeError(f"{nome}: {recurso} create falhou: {d.get('error')}")
        tid = d["result"]["task_id"]
        grava(nome, **{chave: tid})
    t = espera(recurso, tid, nome)
    grava(nome, **{chave + "_cr": t.get("consumed_credits")})
    return tid


def roda(nome):
    prompt, tex = PECAS[nome]
    pre = etapa(nome, "preview", "text-to-3d", ["--mode", "preview", "--prompt", prompt, "--target-formats", "glb"], f"{nome}-pre")
    ref = etapa(nome, "refine", "text-to-3d", ["--mode", "refine", "--preview-task-id", pre, "--texture-prompt", tex,
                                                   "--enable-pbr", "false", "--texture-resolution", "2k", "--target-formats", "glb"], f"{nome}-ref")
    mc = etapa(nome, "mc", "multi-color-print", ["--input-task-id", ref, "--max-colors", "4", "--max-depth", "5"], f"{nome}-mc")
    pasta = os.path.join(PROJ, nome)
    if not os.path.exists(os.path.join(pasta, "model.glb")):
        meshy("download", "--resource", "text-to-3d", "--task-id", ref, "--model-format", "glb", "--output-dir", pasta,
              "--project", PROJ, "--stage", nome)
    if not os.path.exists(os.path.join(pasta, "model.3mf")):
        meshy("download", "--resource", "multi-color-print", "--task-id", mc, "--model-format", "3mf", "--output-dir", pasta,
              "--project", PROJ, "--stage", nome)
    grava(nome, pronto=True)
    print("ok", nome, flush=True)


if __name__ == "__main__":
    alvo = sys.argv[1:] or list(PECAS)
    with ThreadPoolExecutor(4) as ex:
        for nome, f in [(n, ex.submit(roda, n)) for n in alvo]:
            try:
                f.result()
            except Exception as err:   # uma peça com erro não para as outras
                print("ERRO", nome, err, flush=True)
