---
name: mesa3d-modelagem
description: Como MODELAR formas 3D no projeto Mesa3D – escolher a ferramenta (OpenSCAD+BOSL2, build123d, SDF em Python, Blender, Meshy), receitas testadas (rocha, toco com raízes, bandeja, base de miniatura, relevo de imagem, símbolo de PNG) e o ciclo ver-comparar-corrigir com vistas.py. Use sempre que for criar ou mudar a FORMA de uma peça: terreno, pedra, árvore, ruína, criatura, base, caixa, relevo, símbolo, ou quando o usuário mandar foto/desenho de referência ou reclamar da aparência de um modelo. Para medidas da impressora, folgas e checagem de impressão, use junto a skill mesa3d-print.
---

# Mesa3D – modelagem

Você modela escrevendo código e só enxerga o resultado em imagem. Então o método é:
**gerar → olhar as vistas → comparar → corrigir**, várias vezes, antes de mostrar ao usuário.
Imprimibilidade (paredes, folgas, mesa) é da skill `mesa3d-print`; leia o `printer-profile.json` dela.

## 0. Ferramentas instaladas?
`openscad`, `blender`, BOSL2, `build123d`, `skimage` vêm de
`.claude/skills/mesa3d-print/scripts/setup_ambiente.sh`. Se algo faltar, rode-o antes (leva ~3 min do zero).

## 1. Escolha a ferramenta pela forma
| A peça é… | Use | Por quê |
|---|---|---|
| geométrica com medidas/encaixes (tile, caixa, conector) | **OpenSCAD + BOSL2** (`include <BOSL2/std.scad>`) | paramétrica; BOSL2 dá arredondamento, chanfro, `attach`, `diff()`/`tag`, `grid_copies`, roscas, texturas |
| geométrica que precisa de fillet/chanfro **depois** de booleanas, ou STEP | **build123d** (Python) | kernel CAD real; seleciona arestas por posição (`edges().group_by(Axis.Z)[-1]`) |
| orgânica: pedra, raiz, tronco, osso, caverna, gosma, terreno | **SDF** (`lib/sdf_mesa.py`) | uniões suaves e ruído; sempre sai malha fechada |
| personagem/criatura com rosto, roupa, pose | **Meshy** (gera a malha) + `models/kit/preparar_mini.py` | modelar figura por código fica ruim; foque em escala, base, limpeza |
| baixo-relevo de figura/personagem | `models/decoracao/relevo/` (profundidade no Blender → placa) | |
| símbolo/logo de imagem | `models/decoracao/simbolos/trace_png.py` (PNG → SVG → `import()` no OpenSCAD) | |
| logo colorida em peça curva (copo, caneca) | emblema plano multicor + rebaixo curvo: `models/presentes/afetto/gerar.py` | curvar malha: subdividir e mapear (u, prof) → (R−prof)·(sen, −cos) |
| desenho em linha → placa 2 cores | `models/presentes/quadro_professor/quadro.py` | |
| malha quebrada (furos, auto-interseção) | voxelizar e preencher: padrão de `models/torre/caveira_scripts/cav_vox.py` | |

Formas mistas: faça cada parte na ferramenta certa e una (STL + `import()` no OpenSCAD, ou `trimesh` / `manifold3d`).

## 2. Receitas testadas (`receitas/`)
Rode com `--help`; todas passaram no `check_mesh.py` e foram conferidas no `vistas.py`.
- `rocha.py` – SDF: elipsoide achatado + **facetas** (interseção com planos inclinados) + ruído suave + ruído com crista fraco + chão plano.
- `tronco.py` – SDF: cápsulas fundidas com união suave (raízes), ruído **esticado em Z** (veio de casca), topo serrado com anéis.
- `bandeja_bosl2.scad` – BOSL2: cantos arredondados internos/externos, chanfro anti pé-de-elefante, ímãs por baixo com `diff()`.
- `base_mini_build123d.py` – build123d: base de 25 mm com chanfro só no topo, lajotas em relevo, rebaixo de ímã, exporta STEP.

`lib/sdf_mesa.py` (doc no topo do arquivo): `esfera elipsoide caixa cilindro capsula toro semiespaco`,
operadores `| & -`, `.suave(o,k) .cavar(o,k) .mover .girar .escalar .deslocar(ruido(...), amp) .casca(e) .chao(z)`,
`ruido(escala, oitavas, semente, crista)` e `malha(forma, passo=0.4)`. `passo` 0.4 mm basta para FDM;
0.25 só para detalhe fino (8× mais lento). Ruído anisotrópico: `lambda p: n(p * [1, 1, 0.25])`.

## 3. O ciclo (obrigatório antes de entregar)
```
python3 .claude/skills/mesa3d-print/scripts/vistas.py PECA [--ref ref.png:frente] [--antes v_anterior] [--corte z:1.5]
python3 .claude/skills/mesa3d-print/scripts/check_mesh.py PECA.stl
```
1. Abra a folha com Read. Pergunte: a silhueta de frente/lado/topo é a pretendida? O BAIXO é plano e apoia?
   O CORTE mostra paredes cheias, sem túneis ou bolhas escondidas?
2. Com referência do usuário: `--ref`. IoU < ~85% contra referência ortográfica = proporção errada;
   a frase "modelo X% mais largo" diz o que mexer. Ajuste e repita.
3. Ao corrigir algo que o usuário apontou: gere com `--antes` e mostre a folha de diferença.
4. `check_mesh` com aviso de parede fina: **localize** antes de ignorar (amostre pontos finos e veja z/raio);
   hoje todo aviso desses era defeito real.
5. Para mostrar ao usuário: `--bonito`.

## 4. Lições (erros que já aconteceram – não repita)
- **Detalhe enterrado**: toro/sulco subtraído abaixo da superfície vira túnel oculto com pele de 0.25 mm. Centre
  o recorte NA superfície real naquele ponto (calcule a altura se ela é curva).
- **Ímã**: fundo = altura do ímã + ≥0.8 mm (ideal 1.0). Derive a espessura da constante (`IMA_H + COBRE`), nunca fixe.
- **Pontas no chão**: partes que descem abaixo de z=0 e são cortadas pelo chão viram lâminas finas. Termine-as acima do chão.
- **Ruído alto vira pétala/flor**; ruído só, sem facetas, vira batata. Pedra = facetas + ruído baixo.
- **Ruído isotrópico parece pedra**; madeira/casca precisa de ruído esticado numa direção.
- **SDF + chão em z exato** gera faces duplicadas: `malha()` já desloca a grade; não remova isso.
- **Fragmentos soltos** do ruído: `malha()` descarta < 1% do volume; se a peça "sumir", aumente a amplitude com cuidado.
- **Corte/booleana exatamente sobre vértices** é degenerado: desloque 1 µm.
- Texto/símbolo para ler por BAIXO deve estar espelhado no modelo; confira na vista BAIXO.
- **Multicor em parede vertical** (logo na lateral de copo/caixa) = 2 trocas de cor POR CAMADA: centenas de trocas
  e muita purga. Faça um emblema plano impresso de face para baixo (cores só nas 2 primeiras camadas) e cole.
  Emblema de ~1 mm curva em cilindros (deformação = espessura / diâmetro; PLA aguenta ~3%). Ex.: `models/presentes/afetto/`.
- **Engrossar traço fino** de logo/desenho: não use abertura/dilatação com elemento em cruz (marca todo canto
  como "fino" e cria dentes em losango). Meça a largura no esqueleto (`skeletonize` + `distance_transform_edt`)
  e cresça com disco só onde 2×distância < traço mínimo. Suavize a imagem antes do limiar (webp tem blocos).
- **Regiões 2D que se tocam num ponto** viram arestas com 4+ faces no STL relido ("malha aberta" no check_mesh):
  abra o CrossSection (offset −0.02 / +0.02) e recorte pelo círculo/contorno externo **uma vez só**.
- **Rebaixo decorativo embaixo de outra parte** (ex.: pires) deixa a parte de cima flutuando: o check_mesh mostra
  "Corpos separados: 2". Afunde uma na outra.
- **3MF não guarda a ordem das peças**: nomeie com prefixo (`1_xicara`, `2_emblema_creme`…); o `vistas.py --cores`
  usa a ordem alfabética e imprime a lista.

## 5. Referências e retorno do usuário
O guia para o usuário é `docs/como-pedir-modelos.md`. Quando o pedido for de forma (não de medida):
- Peça **foto/desenho de frente e de lado** (fundo liso) e uma **medida real**; com isso use `--ref`.
- Sem referência, descreva em uma frase o que vai fazer e mostre as vistas cedo, antes de detalhar.
- Feedback vago ("ficou estranho"): mostre a folha e pergunte *qual vista* e *o quê* (mais alto/fino/curvo), ou
  peça para circular na imagem. Registre aqui em "Lições" o que aprender que valha para outras peças.
