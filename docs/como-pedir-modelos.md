# Como pedir um modelo 3D ao Claude (e receber algo bom)

O Claude modela escrevendo código e confere o resultado em imagens de vários ângulos.
Quanto mais concreto o pedido, menos voltas até ficar certo.

## 1. O que mandar junto com o pedido

**Sempre ajuda:**
- **Uma medida real.** "A base tem 25 mm", "cabe um dado de 16 mm", "a caixa tem 12 cm".
  Uma medida vale mais que dez adjetivos.
- **Para que serve e como fica na mesa.** "Pedra para cenário, a miniatura se esconde atrás",
  "tampa que encaixa nesta caixa".

**Para formas (pedra, árvore, criatura, estátua):**
- **Foto ou desenho de FRENTE e de LADO**, mesmo à mão no papel. O Claude sobrepõe a silhueta
  do modelo na sua imagem e mede o quanto bate (ex.: "modelo 19% mais estreito que a referência").
- **Fundo liso** (folha branca, parede) ou PNG com fundo transparente. Fundo bagunçado atrapalha.
- Foto **reta**, não em perspectiva. Celular na altura do objeto, de longe, com zoom.
- Se não tiver desenho, uma imagem da internet "no estilo que eu quero" também serve como inspiração.

**Para algo que encaixa em outra peça:**
- A medida da outra peça com régua ou paquímetro (diâmetro, largura, profundidade).

## 2. Como dar retorno ("feedback")

O Claude te mostra uma folha com as vistas FRENTE, LADO, TOPO, BAIXO, 3/4 e CORTE.

| Em vez de… | Diga… |
|---|---|
| "ficou estranho" | "na vista de LADO, a pedra está alta demais" |
| "melhora o tronco" | "as raízes estão finas; quero mais grossas e menos" |
| "não gostei" | "parece batata; queria com mais quinas, tipo pedra quebrada" |
| "tá quase" | "aumenta 2 mm na altura e arredonda mais os cantos" |

Mais dicas:
- **Diga em qual vista** está o problema. Pode até circular na imagem e mandar de volta.
- **Uma coisa de cada vez** funciona melhor que dez mudanças juntas.
- Peça **"mostra o antes e depois"**: o Claude gera uma comparação com o que mudou em cores
  (verde = adicionado, vermelho = removido).
- Peça **"versão bonita"** para ver com luz realista antes de imprimir.

## 3. Depois de imprimir

Conte o que aconteceu, com foto se puder: encaixou apertado/solto, empenou, detalhe sumiu,
precisou de suporte. O Claude registra isso nas skills e o erro não se repete.

## 4. O que o Claude faz bem e o que não faz

- **Bem:** peças com medida e encaixe (tiles, caixas, bases, suportes), pedras, troncos, ruínas,
  terreno, relevos a partir de imagem, símbolos e logos.
- **Médio:** formas orgânicas complexas (raízes retorcidas, cavernas, gosma). Funciona, mas leva
  algumas voltas com referência.
- **Fraco:** rostos, personagens, roupas, poses. Para isso, gere a figura no **Meshy** (por imagem
  ou texto) e peça ao Claude para preparar: escala, base, conserto da malha, divisão em partes,
  cores para o AMS.
