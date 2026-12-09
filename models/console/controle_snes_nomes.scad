// Controle decorativo estilo SNES americano, com os nomes da família no centro,
// + plugue que cola na frente da carcaça. O "fio" é um cordão/cabo preto de 3 mm de verdade.
//
// PARTE: "preview" | "corpo" | "preto" (cruz + nomes) | "vermelho" (corações) | "botoes" (ABXY)
//        | "plugue"
// corpo/preto/vermelho/botoes juntos formam o controle multicolor (mesma origem: carregue
// os 4 STL como partes de um objeto no Bambu Studio, ou use o 3MF pronto).
include <../../.claude/skills/mesa3d-print/lib/mesa3d.scad>

PARTE = "preview";
$fn = 72;

NOMES = ["Jadiel", "Bruna", "Alfredo"];
FONTE = "DejaVu Serif:style=Bold Italic";
TAM_TXT = 5.6;      // altura das letras (mín. 5 mm)
RELEVO = 0.8;       // quanto texto/corações sobem do tampo

// ---- corpo ----
R_LOBO = 29;        // raio das "pontas" redondas
DIST = 44;          // distância do centro a cada lobo
ALT = 14;           // espessura
BORDA = 4;          // arredondado da borda de cima
FIO_D = 3.6;        // furo do cordão (fio de 3 mm)

module silhueta(o = 0) {
  hull() for (s = [-1, 1]) translate([s * DIST, 0]) circle(r = R_LOBO + o);
}

module corpo_base() {
  hull() {
    linear_extrude(ALT - BORDA) silhueta();
    translate([0, 0, ALT - BORDA]) linear_extrude(BORDA) silhueta(-BORDA * 0.6);
  }
}

module coracao(t = 4.6) {   // coração desenhado (largura ~t)
  r = t / 4;
  translate([0, -t * 0.32]) rotate(45) {
    square(2 * r);
    translate([r, 2 * r]) circle(r);
    translate([2 * r, r]) circle(r);
  }
}

// ---- detalhes (posição no tampo) ----
DPAD_X = -DIST; BOT_X = DIST;
module cruz() {
  for (a = [0, 90]) rotate(a) translate([-4, -12]) offset(r = 0.8) offset(delta = -0.8) square([8, 24]);
}
// bordas esquerda/direita de cada nome (medidas exportando o texto); se trocar nomes
// ou fonte, meça de novo para o coração ficar colado ao nome
BORDAS = [[-13.44, 12.09], [-13.38, 12.76], [-16.24, 15.5]];
ESPACO = 2;  CORACAO = 4.6;  CENTRO_X = -1;
function meio(i) = (BORDAS[i][0] + BORDAS[i][1] + ESPACO + CORACAO) / 2;
module nomes_2d() {
  for (i = [0:len(NOMES) - 1]) translate([CENTRO_X - meio(i), (1 - i) * (TAM_TXT + 3.4)])
    text(NOMES[i], size = TAM_TXT, font = FONTE, halign = "center", valign = "center");
}
module coracoes_2d() {
  for (i = [0:len(NOMES) - 1])
    translate([CENTRO_X - meio(i) + BORDAS[i][1] + ESPACO + CORACAO / 2, (1 - i) * (TAM_TXT + 3.4)]) coracao(CORACAO);
}
module botoes_pos() {
  for (a = [0, 90, 180, 270]) translate([BOT_X, 0]) rotate(a) translate([10.5, 0]) children();
}

module corpo() {
  difference() {
    corpo_base();
    // bacia dos botões e da cruz (rebaixo raso, como no original)
    translate([BOT_X, 0, ALT - 0.8]) cylinder(r = 19, h = 1);
    translate([DPAD_X, 0, ALT - 0.8]) cylinder(r = 17, h = 1);
    // furos onde entram a cruz e os botões (peças coloridas)
    translate([DPAD_X, 0, ALT - 2.8]) linear_extrude(3) offset(delta = FOLGA_JUSTA) cruz();
    botoes_pos() translate([0, 0, ALT - 2.8]) cylinder(r = 4.6 + FOLGA_JUSTA, h = 3);
    // furo do cordão (topo do controle)
    translate([0, R_LOBO + 1, ALT / 2]) rotate([90, 0, 0]) cylinder(d = FIO_D, h = 14);
  }
}

module preto() {   // cruz + nomes
  translate([DPAD_X, 0, ALT - 2.8]) linear_extrude(2.8 + 1.4) cruz();
  translate([0, 0, ALT - 0.01]) linear_extrude(RELEVO + 0.01) nomes_2d();
}
module vermelho() { translate([0, 0, ALT - 0.01]) linear_extrude(RELEVO + 0.01) coracoes_2d(); }
module botoes() {
  botoes_pos() translate([0, 0, ALT - 2.8]) {
    cylinder(r = 4.6, h = 2.8 + 0.6);
    translate([0, 0, 3.4]) scale([1, 1, 0.35]) sphere(r = 4.6);
  }
}

// plugue: cola na frente da carcaça; o cordão entra por baixo
module plugue() {
  difference() {
    union() {
      translate([-11, 0, 0]) cube([22, 13, 26]);                 // corpo (deitado: face de colar na mesa)
      translate([-8, 2, 26]) cube([16, 9, 6]);                   // pescoço
    }
    translate([0, 6.5, -1]) cylinder(d = FIO_D, h = 34);          // passagem do cordão (sai pelo pescoço)
    for (z = [5:4:21]) translate([-12, -1, z]) cube([24, 1.6, 1.2]);   // frisos
  }
}

if (PARTE == "corpo") corpo();
else if (PARTE == "preto") preto();
else if (PARTE == "vermelho") vermelho();
else if (PARTE == "botoes") botoes();
else if (PARTE == "plugue") rotate([-90, 0, 0]) translate([0, -13, 0]) plugue();
else {
  color("#cfcfd4") corpo();
  color("#222") preto();
  color("#d0202a") vermelho();
  color("#6a55b0") botoes();
  color("#555") translate([0, 70, 0]) plugue();
}
