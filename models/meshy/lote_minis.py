#!/usr/bin/env python3
"""Miniaturas de classe (28–32 mm, uma cor) no Meshy: texto -> malha (preview, 20 créditos cada).
Baixa o GLB, gira para Z-up, apoia na mesa, escala para ALTURA mm e grava o STL em
models/colecoes/miniaturas/<sistema>/stl/<classe>_<m|f>.stl. Retomável (estado_minis.json + operation-id fixo).
Uso: python3 models/meshy/lote_minis.py [sistema/classe_sexo ...]"""
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import trimesh

AQUI = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.join(AQUI, "20261204_225238_melhorias-meshy_4333")
ESTADO = os.path.join(AQUI, "estado_minis.json")
WS = os.path.dirname(os.path.dirname(AQUI))
MINI = os.path.join(WS, "models", "colecoes", "miniaturas")
MESHY = ["npm", "exec", "--yes", "--package=meshy-cli@0.4.0", "--", "meshy"]
COMUM = ["--workspace", WS, "--output-schema", "v1", "--format", "json", "--no-update-check"]
TRAVA = threading.Lock()
BASE = 25.0   # mm, diâmetro da base redonda (escala heroica 28–32 mm)

ESTILO = ("Highly detailed 28mm heroic scale tabletop RPG miniature, original character design, realistic heroic "
          "proportions, dynamic but stable standing pose, crisp sculpted details, one solid piece, weapons and props held "
          "close to the body with no thin floating parts, standing on a round flat 25mm base with a little ground texture. ")
SEXO = {"m": "A man", "f": "A woman"}

SISTEMAS = {
    "ordem": {   # Ordem Paranormal: agentes que investigam o sobrenatural (mundo atual)
        "combatente": "agent of a secret order fighting paranormal creatures in the modern day, tactical vest over street clothes, holding a machete and a pump shotgun, determined expression",
        "especialista": "agent and investigator of a secret paranormal order in the modern day, field jacket with many pockets, holding a flashlight and a tablet, utility belt with gadgets and a toolkit",
        "ocultista": "occultist agent of a secret paranormal order in the modern day, long coat, holding an open grimoire with glowing sigils and a ritual candle, small ritual circle engraved on the base",
    },
    "dnd": {     # Dungeons & Dragons 5e: as 12 classes
        "barbaro": "barbarian warrior with fur cloak, bare muscular arms with tribal tattoos, raging pose holding a huge greataxe",
        "bardo": "bard adventurer in a feathered hat and fancy doublet, playing a lute, rapier at the hip, charming smile",
        "bruxo": "warlock in a hooded dark cloak with eldritch patterns, holding a pact tome, one hand casting crackling magic, mysterious amulet",
        "clerigo": "cleric in chainmail and tabard with a sun symbol, holding a mace and a round shield with a holy emblem",
        "druida": "druid in leaf and bark robes, antler headdress, holding a gnarled wooden staff with vines, small fox at the feet",
        "feiticeiro": "sorcerer with flowing robes and draconic scales on the cheeks, swirling arcane energy in both hands",
        "guerreiro": "fighter in plate armor with a longsword and a kite shield, battle-ready stance",
        "ladino": "rogue in a hooded leather armor with a short cape, twin daggers, crouched sneaky pose",
        "mago": "wizard in long robes with a pointed hat, holding a tall staff with a crystal and a spellbook",
        "monge": "monk in simple wrapped martial arts clothes and a sash, barefoot, dynamic kick-ready fighting stance",
        "paladino": "paladin in ornate plate armor with a cape, holding a warhammer and a shield with a radiant emblem",
        "patrulheiro": "ranger in a hooded green cloak with a longbow drawn, quiver of arrows and a short sword",
    },
    "tormenta": {   # Tormenta 20: as 14 classes
        "arcanista": "arcanist mage in rich robes covered in runes, a floating magic tome beside the hand, wand in the other hand",
        "barbaro": "savage barbarian with bone ornaments and fur, wielding a massive two-handed club, wild hair",
        "bardo": "traveling bard with a mandolin and a feathered cap, colorful clothes, short sword on the belt",
        "bucaneiro": "buccaneer swashbuckler with tricorn hat, long coat, cutlass in one hand and a flintlock pistol in the other",
        "cacador": "hunter tracker with a hooded cloak made of beast pelts, crossbow and a hunting knife, trophy teeth necklace",
        "cavaleiro": "knight in full heavy plate armor with a great helm under the arm, longsword and a large heater shield",
        "clerigo": "priest cleric in vestments over scale armor, holding a holy symbol staff and a censer",
        "druida": "nature druid with a cloak of leaves, wooden staff topped with a bird skull, mushrooms and roots on the base",
        "guerreiro": "veteran warrior in mixed chain and plate armor, holding a bastard sword with both hands",
        "inventor": "inventor engineer with goggles, leather apron full of tools, mechanical gauntlet and a small clockwork gadget",
        "ladino": "thief rogue in a dark hood and mask, short blade and a pouch of stolen coins, light agile pose",
        "lutador": "brawler fighter with wrapped fists, sleeveless martial clothes and a belt, powerful boxing stance",
        "nobre": "noble aristocrat in elegant embroidered clothes with a cape, holding a decorated rapier and a scroll",
        "paladino": "holy paladin in shining armor with a winged helm, two-handed sword pointed down in front",
    },
    "kids": {   # Kids on Bikes (anos 80): um por arquétipo
        "genio_m": "a 12 year old nerdy math genius kid from the 1980s with big glasses, sweater vest and backpack, holding a walkie-talkie and a notebook",
        "aventureira_f": "a 12 year old fearless adventurer kid from the 1980s with a bandana and denim jacket, holding a flashlight and a baseball bat",
        "popular_m": "a 13 year old popular kid from the 1980s in a varsity jacket, confident pose, holding a skateboard",
        "excentrica_f": "a 12 year old loner weirdo kid from the 1980s with oversized hoodie and band patches, holding a camera and a strange crystal",
        "pequeno_m": "a 7 year old little kid from the 1980s in striped shirt and shorts, hugging a stuffed toy, curious face",
        "escoteira_f": "a 12 year old scout kid from the 1980s in a scout uniform with badges and a neckerchief, holding a compass and a coil of rope",
    },
}


def lista():
    out = []
    for sis, classes in SISTEMAS.items():
        for cl, desc in classes.items():
            if sis == "kids":
                sx = cl[-1]
                quem = "" if sis == "kids" else SEXO[sx] + " "
                out.append((f"{sis}/{cl}", ESTILO + "1980s kids adventure, " + desc + "."))
            else:
                for sx in ("m", "f"):
                    out.append((f"{sis}/{cl}_{sx}", ESTILO + SEXO[sx] + " " + desc + "."))
    return out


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


def grava(nome, **campos):
    with TRAVA:
        e = carrega()
        e.setdefault(nome, {}).update(campos)
        tmp = ESTADO + ".tmp"
        json.dump(e, open(tmp, "w"), indent=1)
        os.replace(tmp, ESTADO)


def stl_final(glb, destino):
    """Z-up, base redonda com BASE mm de diâmetro, apoiada na mesa, malha reduzida para ~400 mil triângulos."""
    import fast_simplification
    s = trimesh.load(glb)
    m = trimesh.util.concatenate(list(s.geometry.values())) if hasattr(s, "geometry") else s
    v = m.vertices @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float).T   # Y-up -> Z-up
    v[:, 2] -= v[:, 2].min()
    h = v[:, 2].max()
    pe = v[v[:, 2] < 0.04 * h]                       # a base: fatia de baixo
    diam = max(np.ptp(pe[:, 0]), np.ptp(pe[:, 1]))
    v *= BASE / diam
    v[:, :2] -= (pe[:, :2].max(0) + pe[:, :2].min(0)) / 2 * (BASE / diam)
    f = m.faces
    if len(f) > 400_000:
        v, f = fast_simplification.simplify(v.astype("float32"), f, 1 - 400_000 / len(f))
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    trimesh.Trimesh(v, f, process=True).export(destino)


def roda(nome, prompt):
    op = "mini-" + nome.replace("/", "-")
    with TRAVA:
        tid = carrega().get(nome, {}).get("preview")
    if not tid:
        d = meshy("text-to-3d", "create", "--mode", "preview", "--prompt", prompt[:600], "--target-formats", "glb",
                  "--async", "--operation-id", op, "--project", PROJ, "--stage", op)
        if not d.get("ok"):
            raise RuntimeError(f"{nome}: create falhou: {d.get('error')}")
        tid = d["result"]["task_id"]
        grava(nome, preview=tid)
    while True:
        t = (meshy("text-to-3d", "get", tid).get("result") or {}).get("task") or {}
        if t.get("status") == "SUCCEEDED":
            break
        if t.get("status") in ("FAILED", "CANCELED", "EXPIRED"):
            raise RuntimeError(f"{nome}: {t.get('status')} {t.get('task_error')}")
        time.sleep(20)
    grava(nome, preview_cr=t.get("consumed_credits"))
    pasta = os.path.join(PROJ, "minis", nome.replace("/", "_"))
    glb = os.path.join(pasta, "model.glb")
    if not os.path.exists(glb):
        meshy("download", "--resource", "text-to-3d", "--task-id", tid, "--model-format", "glb", "--output-dir", pasta,
              "--project", PROJ, "--stage", op)
    sis, arq = nome.split("/")
    stl_final(glb, os.path.join(MINI, sis, "stl", arq + ".stl"))
    grava(nome, pronto=True)
    print("ok", nome, flush=True)


if __name__ == "__main__":
    todos = dict(lista())
    alvo = sys.argv[1:] or list(todos)
    # renova o login uma vez antes de abrir as threads (evita a corrida de renovação do token)
    meshy("balance")
    with ThreadPoolExecutor(4) as ex:
        fut = [(n, ex.submit(roda, n, todos[n])) for n in alvo]
        for n, f in fut:
            try:
                f.result()
            except Exception as err:
                print("ERRO", n, err, flush=True)
