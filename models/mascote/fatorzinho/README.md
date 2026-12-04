# Fatorzinho – mascote articulado da FATOR

## Versão fiel à foto (principal) – pasta `foto/`

![vistas](foto/saida/fatorzinho_vistas.png)

Modelo 3D gerado no **Meshy** a partir das 3 vistas da imagem (frente, lateral, costas), com textura.
As cores vêm da textura do Meshy (4 filamentos), o logo FATOR é vetorial e fica alinhado onde o Meshy o colocou,
e o boneco é cortado em 8 peças com juntas de bola de encaixe.
A casca de fora é a **superfície lisa original** do Meshy (os voxels só decidem onde fica cada cor);
`--superficie voxel` volta ao modo antigo, com marching cubes.
(Alternativa sem créditos: `--fonte hunyuan` usa a malha do Hunyuan3D-2 e projeta a foto para colorir.)

| Junta | Movimento |
|---|---|
| Pescoço (bola 10 mm) | cabeça gira 360° e inclina um pouco |
| Ombros (bola 8 mm) | braço gira 360° para frente/trás |
| Pulsos (bola 6.5 mm) | mão gira 360° |
| Quadril (bola 9 mm) | perna gira e balança um pouco |

| Arquivo (`foto/saida/`) | Para quê |
|---|---|
| `fatorzinho_teste_1cor.stl` | teste: as 8 peças na posição de impressão, 1 cor |
| `fatorzinho_colorido.3mf` | final: 8 objetos, cada cor já ligada ao filamento (1 branco, 2 azul-marinho, 3 pele, 4 marrom) |
| `partes/<peça>_<cor>.stl` | reserva para montar as cores à mão (gerados pelo script, fora do git) |

Impressão (100 mm de altura, ~57 g): PLA, camada 0.12 mm, 15% de preenchimento, brim 3 mm.
**Precisa de suporte em árvore (só da mesa)** na cabeça (queixo e orelhas), nos braços e nas mãos: são formas
arredondadas da foto. Tronco e pernas imprimem sem suporte. As bolas sempre ficam para cima.

**Versão de 5 cm** (`foto/saida_5cm/`, ~7 g): mão colada no braço (a bola do pulso ficaria com 3 mm e parede de 0,5 mm),
cabeça, ombros e quadril continuam girando. Juntas reforçadas: haste grossa (`--haste 0.72`), uma fenda só (`--fendas 1 --fenda 0.6`) e encaixe mais justo (`--interf 0.25`). O logo FATOR fica com letras de ~2 mm.
Gerar: `cd foto && python3 foto_para_pecas.py --altura 50 --voxel 0.15 --interf 0.25 --fenda 0.6 --fendas 1 --haste 0.72 --vao 0.6 --sem-pulso --d-quadril 8 --saida saida_5cm`
e `python3 ../montar_3mf.py foto/saida_5cm`.

**Mesa cheia de 5 cm** (`foto/saida_5cm/fatorzinho_mesa_cheia_x20.3mf`): 20 bonecos (120 peças) numa mesa (cabem até 29 com 3 mm),
6 mm entre peças, canto de trás à direita (62 mm) livre para a torre de purga. Gerar: `python3 mesa_cheia.py foto/saida_5cm --n 20 --folga 6` (sem `--n`: o máximo).

Regerar: `cd foto && python3 foto_para_pecas.py [--altura 120] [--interf 0.25]` e depois
`python3 ../montar_3mf.py foto/saida`. As malhas brutas (`foto/meshy/meshy.glb`, `foto/hunyuan_bruto.glb`) e as fotos ficam na pasta.

---

## Versão 1 (geométrica, OpenSCAD)

![vistas](saida/fatorzinho_vistas.png)

Boneco de **100 mm** (parâmetro `ALTURA` no `.scad`) em 8 peças, unidas por juntas de bola com encaixe de pressão:

| Junta | Movimento |
|---|---|
| Pescoço (bola 10 mm) | cabeça gira 360° e inclina |
| Ombros (bola 8 mm) | manga gira 360° e levanta/abaixa |
| Manga → antebraço+mão (bola 7 mm) | mão gira 360° e inclina |
| Quadril (bola 9 mm) | perna gira e vai para frente/trás (~25°) |

As bolas têm fendas em cruz: elas fecham um pouco ao entrar e depois seguram a pose.

## Arquivos (`saida/`)
| Arquivo | Para quê |
|---|---|
| `fatorzinho_teste_1cor.stl` | **teste**: as 8 peças já deitadas na mesa, numa cor só |
| `teste_1cor/<peça>_todas.stl` | as mesmas peças, uma por arquivo |
| `fatorzinho_colorido.3mf` | **final**: 8 objetos, cada um com as partes de cor já ligadas ao filamento do AMS |
| `partes/<peça>_<cor>.stl` | reserva: se o 3MF não abrir com as cores, importe as cores de uma peça juntas e responda "Sim" para "carregar como um objeto com várias partes" |

## Cores (AMS lite)
| Filamento | Cor | Onde |
|---|---|---|
| 1 | branco | camisa, mangas, tênis, olhos |
| 2 | azul-marinho | bermuda, calça, gola, logo FATOR, punhos, faixa do tênis |
| 3 | pele (bege) | rosto, pescoço, mãos |
| 4 | marrom-escuro | cabelo, íris, sobrancelhas, boca (preto também funciona) |

## Impressão
- PLA, camada 0.12 (cabeça/rosto) ou 0.16, 15% de preenchimento, **sem suporte**: todas as peças já vêm na posição certa (bolas para cima, faces planas na mesa).
- Use borda (brim) de 3 mm: as peças são pequenas e altas.
- Peso total ~34 g + purga das trocas de cor.
- Montagem: encaixe primeiro as mãos nas mangas, depois mangas e pernas no tronco, e por último a cabeça. Empurre reto, com firmeza.

## Ainda não testado (é a 1ª versão)
- Folga das juntas (`INTERF = 0.35`, `FOLGA_BOLA = 0`) não está calibrada. Imprima o STL de teste primeiro:
  se não encaixar ou quebrar a bola, mude `INTERF` para 0.25; se ficar frouxo, use 0.45 ou `FOLGA_BOLA = -0.1`.
- O 3MF colorido foi escrito no formato de projeto do Bambu Studio, mas não deu para abrir no Bambu Studio aqui. Confira as cores antes de fatiar.

Para mudar algo: edite o topo de `fatorzinho.scad` e rode `./build.sh` (precisa de OpenSCAD e Python com trimesh).
