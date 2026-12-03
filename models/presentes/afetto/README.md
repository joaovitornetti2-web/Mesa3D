# Porta-canetas xícara – Afetto Café (3 cores)

Xícara com pires e alça (porta-canetas, Ø96 × 110 mm, pires Ø128) e um emblema com a logo
colado na frente. São **duas impressões**:

| Arquivo (`saida/`) | O que é | Cores |
|---|---|---|
| `xicara.3mf` | corpo + alça + pires, com rebaixo curvo na frente | 1 cor (preto sugerido – é o fundo da logo) |
| `emblema_2cores.3mf` | emblema Ø80 × 1 mm, **já virado com a face para baixo** | 2 objetos: `emblema_creme` e `emblema_verde` |
| `montagem_vistas.png` | prévia de como fica montado | – |

O desenho original (`desenho_afetto.png`) e a pasta `saida/` ficam fora do git, como nos outros presentes.
Para regerar tudo: `python3 gerar.py` (precisa de OpenSCAD + BOSL2: `.claude/skills/mesa3d-print/scripts/setup_ambiente.sh`).

## Por que o emblema é separado
Pintar a logo direto na parede da xícara faria o AMS trocar de cor 2 vezes em cada uma das ~400 camadas
da logo: mais de 800 trocas, mais de 100 g de purga e muitas horas a mais. O emblema impresso deitado
tem as cores só nas 2 primeiras camadas (poucas trocas), a face sai lisa contra a mesa e os traços
finos ficam nítidos. Com 1 mm de espessura ele curva fácil no Ø96 da xícara.

## Imprimir
**Xícara** – PLA, camada 0.2, **sem suporte**, em pé (pires na mesa).
- A parte de cima da alça é uma ponte curta (~12 mm) até a parede; a A1 faz sem suporte.
- Paredes de 3 mm: sai pesada e estável (bom para porta-canetas). O Bambu Studio dá o peso real
  (estimativa grosseira ~170 g).

**Emblema** – PLA, camada 0.2, sem suporte, como está no arquivo (face para baixo).
1. Ao abrir, o Bambu Studio pergunta se carrega como **um objeto com várias partes**: responda **Sim**.
2. Atribua filamento: `emblema_creme` → branco (ou creme), `emblema_verde` → verde.
3. Use a placa lisa (PEI liso ou vidro texturizado dá textura na face – escolha o acabamento que preferir).
4. Primeira camada: limpe a mesa; é a face que aparece.

## Cores
Você tem preto, branco e vermelho, e um slot livre no AMS:
- **Fiel à logo:** xícara preta, disco branco, traços **verde** (precisa comprar um verde oliva/musgo para o slot livre).
- **Só com o que tem:** xícara preta, disco branco, traços vermelhos (ou xícara branca, disco branco, traços pretos).

## Montar
1. Teste o encaixe a seco: a **nervura atrás do emblema** entra no canal vertical do rebaixo, então ele só
   encaixa reto e centralizado.
2. Se o emblema resistir a curvar, aqueça 10 s com secador (não soprador térmico) e ele amolece.
3. Cole com **cola de contato ou epóxi** (dá tempo de posicionar). Cianoacrilato (Super Bonder) funciona,
   mas pode deixar marca branca na borda.
4. Segure com elástico/fita em volta da xícara até a cola curar.

## Não testado ainda
- Folga do emblema no rebaixo (0.2 mm por lado, não calibrada) e a curvatura na prática.
- Emblema 2 cores no Bambu Studio (primeira peça multicor do projeto com AMS).
