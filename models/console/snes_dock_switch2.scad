// Carcaça estilo "Super Nintendo americano" (cinza + botões roxos) para o dock do Nintendo Switch 2.
// A carcaça desce por cima do dock (fundo aberto). O topo do dock sobra para fora,
// como um cartucho encaixado, e o Switch entra normalmente por cima.
// Visual inspirado no console; sem logos nem marcas.
//
// PARTE: "preview" (tudo montado, colorido) | "corpo" | "botoes"
//   corpo  -> imprime em pé, fundo aberto na mesa, sem suporte.
//   botoes -> os 2 deslizadores roxos, impressos deitados; encaixam (e colam) nos rebaixos do tampo.
include <../../.claude/skills/mesa3d-print/lib/mesa3d.scad>

PARTE = "preview";
$fn = 48;

// ---- medidas do SEU dock (mm) ----
DOCK_LARG = 201;    // largura
DOCK_ESP  = 51.2;   // espessura (frente-trás)
DOCK_ALT  = 115;    // altura com os pés
FOLGA_DOCK = 1.0;   // folga por lado (medidas foram "cerca de"; aumente se ficar justo)

// ---- forma da carcaça ----
PAREDE   = 2.0;     // paredes (5 perímetros de 0.4)
TAMPO    = 4;       // espessura do tampo da frente (onde ficam os botões)
R_CANTO  = 6;       // raio dos cantos verticais
ALT_TAMPO = 72;     // altura do tampo da frente (igual ao SNES real)
// Altura da parte de trás (a que abraça o dock). NÃO pode passar da altura da
// FRENTE do dock, senão tampa a tela/atrapalha o encaixe do Switch.
// Meça a frente do seu dock e, se quiser, suba até (altura da frente - 2).
ALT_TORRE = 85;
PROF_FRENTE = 95;   // profundidade do tampo da frente
ABERTURA_CABOS = [140, 55];  // recorte atrás para cabos (largura, altura)

// ---- derivadas ----
CAV_L = DOCK_LARG + 2 * FOLGA_DOCK;
CAV_P = DOCK_ESP + 2 * FOLGA_DOCK;
L = CAV_L + 2 * PAREDE;                 // largura total
PROF_TORRE = CAV_P + 2 * PAREDE + 19;   // 19 mm de "aba" na frente do dock
P = PROF_FRENTE + PROF_TORRE;           // profundidade total
YF = PROF_FRENTE;                       // onde começa a torre
YC = P - PAREDE - CAV_P;                // frente da cavidade do dock

// botões deslizantes (roxos)
BOT = [48, 18, 2.5];    // parte que entra no rebaixo
BOT_ALT = 3;            // quanto sobe acima do tampo
BOT_Y = YF * 0.52;
BOT_X = [42, L - 42];
REB = [BOT[0] + 2 * FOLGA_JUSTA, BOT[1] + 2 * FOLGA_JUSTA, BOT[2]];

echo(str("Carcaça: ", L, " x ", P, " x ", ALT_TORRE, " mm"));
assert(L <= 244 && P <= 244, "não cabe na mesa da A1");

module bloco(x0, y0, x1, y1, z0, z1, r) {
  hull() for (x = [x0 + r, x1 - r], y = [y0 + r, y1 - r])
    translate([x, y, z0]) cylinder(r = r, h = z1 - z0);
}

module externo() {
  bloco(0, 0, L, YF + 20, 0, ALT_TAMPO, R_CANTO);
  bloco(0, YF, L, P, 0, ALT_TORRE, R_CANTO);
}

module interno() {
  ri = R_CANTO - PAREDE;
  bloco(PAREDE, PAREDE, L - PAREDE, YF, -1, ALT_TAMPO - TAMPO, ri);
  bloco(PAREDE, YF + PAREDE, L - PAREDE, P - PAREDE, -1, ALT_TORRE - PAREDE, ri);
}

// friso horizontal em volta (frente e laterais), como a linha do console
module friso(z, h = 1.5, fundo = 1.0) {
  intersection() {
    translate([-1, -1, z]) cube([L + 2, P - 15, h]);
    difference() {
      externo();
      bloco(fundo, fundo, L - fundo, P - fundo, -1, ALT_TORRE + 1, R_CANTO - fundo);
    }
  }
}

module porta_controle(x) {   // entrada de controle decorativa na frente
  translate([x, -0.01, 30]) rotate([-90, 0, 0]) linear_extrude(1.2)
    hull() {
      translate([-14, -6]) square([28, 6]);
      translate([-11, 0]) square([22, 6]);
    }
}

module corpo() {
  difference() {
    union() {
      difference() { externo(); interno(); }
      // parede da frente da cavidade do dock
      translate([PAREDE, YC - PAREDE, 0]) cube([L - 2 * PAREDE, PAREDE, ALT_TORRE - 0.01]);
      // nervuras sob o tampo (pontes curtas, sem suporte)
      for (f = [1 / 3, 2 / 3]) translate([PAREDE, YF * f - 0.8, 0])
        cube([L - 2 * PAREDE, 1.6, ALT_TAMPO - 0.01]);
      // morrinho central (região da ejeção), encostado na torre
      translate([L / 2, 0, ALT_TAMPO - 0.01]) hull() {
        translate([-30, YF - 22, 0]) cube([60, 22, 0.01]);
        translate([-27, YF - 14, 0]) cube([54, 14, 6]);
      }
    }
    // cavidade do dock (aberta em cima e embaixo)
    translate([PAREDE, YC, -1]) cube([CAV_L, CAV_P, ALT_TORRE + 2]);
    // rebaixos dos botões roxos
    for (x = BOT_X) translate([x - REB[0] / 2, BOT_Y - REB[1] / 2, ALT_TAMPO - REB[2]])
      cube([REB[0], REB[1], REB[2] + 1]);
    // trilhos rasos ao redor dos botões (o "caminho" do deslizador)
    for (x = BOT_X) translate([x - REB[0] / 2 - 4, BOT_Y - 1, ALT_TAMPO - 0.6])
      cube([REB[0] + 8, 2, 1]);
    // frisos
    friso(ALT_TAMPO - 16);
    // sulcos no topo da torre
    for (dy = [6, 12]) translate([R_CANTO, YF + dy, ALT_TORRE - 0.8]) cube([L - 2 * R_CANTO, 1.2, 1]);
    // sulcos no morrinho
    for (dx = [-18, -9, 0, 9, 18]) translate([L / 2 + dx - 0.6, YF - 13, ALT_TAMPO + 5.2]) cube([1.2, 14, 1]);
    // frente: 2 entradas de controle + luz de power
    porta_controle(L / 2 - 62);
    porta_controle(L / 2 - 26);
    translate([L / 2 + 8, -0.01, 34]) cube([8, 1.2, 3]);
    // atrás: passagem dos cabos + ventilação
    translate([L / 2, P + 1, -1]) rotate([90, 0, 0]) linear_extrude(PAREDE + 2)
      hull() {
        translate([-ABERTURA_CABOS[0] / 2, 0]) square([ABERTURA_CABOS[0], 1]);
        for (s = [-1, 1]) translate([s * (ABERTURA_CABOS[0] / 2 - 10), ABERTURA_CABOS[1] - 10]) circle(10);
      }
    for (i = [-3:3]) translate([L / 2 + i * 14 - 2, P - PAREDE - 1, ABERTURA_CABOS[1] + 6])
      cube([4, PAREDE + 2, ALT_TORRE - ABERTURA_CABOS[1] - 14]);
  }
}

module botao() {   // deslizador roxo, impresso com a face de baixo na mesa
  cube([BOT[0], BOT[1], BOT[2]]);
  difference() {
    translate([0, 0, BOT[2]]) bloco(1, 1, BOT[0] - 1, BOT[1] - 1, 0, BOT_ALT, 3);
    for (i = [-2:2]) translate([BOT[0] / 2 + i * 5 - 0.6, -1, BOT[2] + BOT_ALT - 0.8])
      cube([1.2, BOT[1] + 2, 1]);
  }
}

if (PARTE == "corpo") corpo();
else if (PARTE == "botoes") for (i = [0, 1]) translate([0, i * (BOT[1] + 6), 0]) botao();
else {
  color("#c9c9cf") corpo();
  for (x = BOT_X) color("#5b4b9b")
    translate([x - BOT[0] / 2, BOT_Y - BOT[1] / 2, ALT_TAMPO - BOT[2]]) botao();
  // dock (fantasma) para conferir
  %translate([PAREDE + FOLGA_DOCK, YC + FOLGA_DOCK, 0]) cube([DOCK_LARG, DOCK_ESP, DOCK_ALT]);
}
