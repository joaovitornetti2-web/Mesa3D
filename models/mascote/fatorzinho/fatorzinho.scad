// Fatorzinho – mascote articulado da FATOR para a Bambu A1 (FDM, PLA).
// 8 peças, todas sem suporte, unidas por juntas de bola com encaixe de pressão:
//   cabeça (gira 360° e inclina), 2 mangas (ombro), 2 antebraços+mãos (giram na manga), 2 pernas (quadril).
// Uso no OpenSCAD:  PARTE = nome da peça ou "montado";  COR = "todas" (1 cor) ou uma das CORES.
// Para gerar tudo:  ./build.sh
include <../../../.claude/skills/mesa3d-print/lib/mesa3d.scad>

/* ---------- parâmetros (mude aqui) ---------- */
ALTURA = 100;        // altura total do boneco montado, mm. Abaixo de ~90 as juntas da mão ficam frágeis.
INTERF = 0.35;       // quanto a boca do encaixe é menor que a bola, por lado (mais = trava mais firme)
FOLGA_BOLA = 0.0;    // folga entre bola e cavidade, por lado (negativo = mais atrito para segurar a pose)
FENDA = 1.0;         // largura das fendas da bola (é o que deixa a bola fechar ao entrar)
PARTE = "montado";   // tronco | cabeca | manga_d | manga_e | mao_d | mao_e | perna_d | perna_e | montado
COR = "todas";       // todas | branco | azul | pele | marrom
ORIENT = "montado";  // montado (posição no boneco) | impressao (deitada na mesa, pronta para fatiar)

CORES = ["branco", "azul", "pele", "marrom"];   // = filamento 1..4 no AMS
RGB = [[0.96, 0.96, 0.96], [0.12, 0.23, 0.48], [0.95, 0.79, 0.63], [0.29, 0.17, 0.11]];
E = ALTURA / 100;    // o desenho é feito para 100 mm e escalado; folgas das juntas NÃO escalam
$fn = 48;

/* ---------- juntas (medidas do boneco de 100 mm) ---------- */
BRACO_X = 23;
J = [ // nome, centro, diâmetro da bola
  ["pescoco", [0, 0, 62],          10],
  ["ombro",   [13, 0, 51],          8],
  ["cotovelo",[BRACO_X, 0, 46.4],   7],
  ["quadril", [7.5, 0, 31.5],       9]];
function jc(n) = [for (j = J) if (j[0] == n) j[1]][0] * E;
function jd(n) = [for (j = J) if (j[0] == n) j[2]][0] * E;

function rot_para(v) = v == [0,0,1] ? [0,0,0] : v == [0,0,-1] ? [180,0,0] :
                       v == [1,0,0] ? [0,90,0] : v == [-1,0,0] ? [0,-90,0] : [0,0,0];

// Bola com fendas em cruz + haste. Aponta para "dir"; haste vai no sentido oposto por "haste" mm.
// Embaixo da bola há um cone de 45° para imprimir sem suporte com a bola para cima.
module bola(n, dir, haste) {
  r = jd(n) / 2; rh = r * 0.55;
  translate(jc(n)) rotate(rot_para(dir)) difference() {
    union() {
      sphere(r);
      translate([0, 0, -r * 0.707]) mirror([0, 0, 1]) cylinder(r1 = r * 0.707, r2 = rh, h = r * 0.707 - rh + 0.01);
      translate([0, 0, -haste]) cylinder(r = rh, h = haste);
    }
    for (a = [0, 90]) rotate([0, 0, a]) translate([-FENDA / 2, -r - 1, -0.2 * 2 * r]) cube([FENDA, 2 * r + 2, 2 * r]);
  }
}

// Cavidade da bola. "abre" = para onde fica a boca; "teto" = para cima NA IMPRESSÃO (teto em gota, sem suporte).
module encaixe(n, abre, teto) {
  r = jd(n) / 2 + FOLGA_BOLA; Do = jd(n) - 2 * INTERF; d0 = sqrt(max(r * r - Do * Do / 4, 0));
  translate(jc(n)) {
    hull() { sphere(r); rotate(rot_para(teto)) translate([0, 0, r * 1.1]) cylinder(r = r * 0.31, h = 0.01); }
    rotate(rot_para(abre)) {
      cylinder(d = Do, h = d0 + 0.01);
      translate([0, 0, d0]) cylinder(d1 = Do, d2 = Do + 40, h = 20);
    }
  }
}

/* ---------- formas básicas (unidades do boneco de 100 mm) ---------- */
module rbox(x0, x1, y0, y1, z0, z1, r, chao = false) {
  hull() for (x = [x0 + r, x1 - r], y = [y0 + r, y1 - r]) {
    translate([x, y, z1 - r]) sphere(r);
    if (chao) translate([x, y, z0]) cylinder(r = r, h = 0.01); else translate([x, y, z0 + r]) sphere(r);
  }
}
module faixa_z(z0, z1) { translate([-100, -100, z0]) cube([200, 200, z1 - z0]); }

/* ---------- tronco: camisa branca, bermuda e gola azuis, logo FATOR ---------- */
module tronco_forma() {
  hull() { rbox(-15, 15, -10, 10, 28.5, 54, 3, chao = true); rbox(-12.5, 12.5, -8.5, 8.5, 50, 58, 3); }
}
module gola() {
  difference() {
    translate([0, 0, 56.3]) cylinder(r1 = 9.6, r2 = 8.4, h = 2.8);
    translate([0, 0, 55]) cylinder(r = 5.6, h = 6);
    translate([0, -9, 55]) rotate([0, 0, 45]) cube([4, 4, 6], center = true);
  }
}
module logo2d() {
  translate([0, 46.3]) text("FATOR", size = 5.3, halign = "center", valign = "center", font = "Liberation Sans:style=Bold");
  intersection() { translate([0, 72.3]) difference() { circle(31, $fn = 160); circle(30, $fn = 160); } translate([-9.5, 0]) square([19, 60]); }
}
module logo() { translate([0, -9.4, 0]) rotate([90, 0, 0]) linear_extrude(0.9) logo2d(); }
module tronco_raw(c) {
  if (c == "azul") { intersection() { tronco_forma(); faixa_z(0, 39); } gola(); logo(); }
  if (c == "branco") tronco_forma();
}

/* ---------- cabeça: pele, cabelo/olhos/boca marrom, branco dos olhos ---------- */
HC = [0, 0, 79]; HR = [19.5, 16.5, 18];
module cabeca_forma(o = 0) {
  hull() {
    translate(HC) scale(HR + [o, o, o]) sphere(1, $fn = 72);
    translate([0, 0, 59.3]) scale([11 + o, 9.5 + o, 1]) cylinder(r = 1, h = 0.01, $fn = 72);
  }
}
module regiao_cabelo() { translate([0, 0, 79]) rotate([-24.2, 0, 0]) translate([-50, -50, 0]) cube([100, 100, 40]); }
module topete() {
  hull() { translate([-7, -7.5, 92.5]) sphere(4.2); translate([3, -8.5, 95.5]) sphere(4); translate([10, -4, 95]) sphere(3.4); translate([0, 0, 94]) sphere(4); }
  hull() { translate([-4, 6, 95]) sphere(3); translate([-8, 10, 93]) sphere(2.2); }
}
module cabelo() { intersection() { cabeca_forma(1.2); regiao_cabelo(); } topete(); }
module orelhas() {
  for (s = [-1, 1]) hull() { translate([s * 18.8, 1.5, 75]) scale([0.55, 0.42, 1]) sphere(4.6); translate([s * 16, 1.5, 69.5]) sphere(1); }
}
module olho_branco2d(s) { translate([s * 7.5, 75.5]) scale([3.9, 4.6]) circle(1); }
module iris2d(s) { translate([s * 7.1, 74.6]) scale([2.9, 3.6]) circle(1); }
module brilho2d(s) { translate([s * 7.1 + 1.1, 76.1]) circle(1.0); }
module sobrancelha2d(s) {
  translate([s * 7.5, 79]) intersection() { difference() { circle(5.1); circle(3.6); } translate([-6, 2.2]) square([12, 6]); }
}
module boca2d() { translate([0, 67.2]) intersection() { scale([4.8, 4.2]) circle(1); translate([-6, -6]) square([12, 6]); } }
module lingua2d() { intersection() { boca2d(); translate([0, 63.4]) scale([2.7, 1.7]) circle(1); } }
module feicao_branca2d() { for (s = [-1, 1]) { difference() { olho_branco2d(s); iris2d(s); } brilho2d(s); } }
module feicao_marrom2d() {
  for (s = [-1, 1]) { difference() { iris2d(s); brilho2d(s); } sobrancelha2d(s); }
  difference() { boca2d(); lingua2d(); }
}
module na_face() {  // projeta um desenho 2D (plano X-Z) na frente do rosto, em relevo de 0.4 mm
  intersection() {
    rotate([90, 0, 0]) linear_extrude(40) children();
    difference() { cabeca_forma(0.4); cabeca_forma(-1.2); }
  }
}
module cabeca_raw(c) {
  if (c == "branco") na_face() feicao_branca2d();
  if (c == "marrom") { cabelo(); na_face() feicao_marrom2d(); }
  if (c == "pele") { cabeca_forma(); orelhas(); translate([0, -14.7, 71]) sphere(1.6); }
}

/* ---------- manga (lado direito): branca com punho azul ---------- */
module manga_forma() { rbox(BRACO_X - 5.5, BRACO_X + 5.5, -6, 6, 44, 57, 2.5); }
module manga_raw(c) {
  if (c == "azul") intersection() { manga_forma(); faixa_z(0, 46.2); }
  if (c == "branco") manga_forma();
}

/* ---------- antebraço + mão (lado direito): pele ---------- */
module mao_raw(c) {
  if (c == "pele") difference() {
    union() {
      translate([BRACO_X, 0, 37]) cylinder(d = 6.8, h = 6.1);
      rbox(BRACO_X - 4.5, BRACO_X + 4.5, -4.8, 4.8, 29.5, 38.5, 3, chao = true);
      translate([BRACO_X - 3.3, -4.2, 36]) sphere(2);   // polegar
    }
    translate([BRACO_X, 0, 33.8]) rotate([90, 0, 0]) cylinder(d = 3.2, h = 20, center = true); // furo p/ segurar acessório
  }
}

/* ---------- perna (lado direito): calça azul, tênis branco com faixa azul ---------- */
module tenis() { rbox(0.75, 14.25, -11.5, 7, 0, 10, 3, chao = true); }
module perna_raw(c) {
  if (c == "azul") { rbox(1.25, 13.75, -6.5, 6.5, 8.5, 27.5, 3.5); intersection() { tenis(); faixa_z(3, 4.2); } }
  if (c == "branco") tenis();
}

/* ---------- montagem das cores ---------- */
// ordem = prioridade: onde dois corpos se sobrepõem, fica a cor que vem primeiro
function ordem(p) = p == "tronco" ? ["pele", "azul", "branco"] : p == "cabeca" ? ["branco", "marrom", "pele"] :
                    p == "manga" ? ["azul", "branco"] : p == "mao" ? ["pele"] : ["azul", "branco"];
module raw(p, c) {
  if (p == "tronco") { scale(E) tronco_raw(c); if (c == "pele") bola("pescoco", [0, 0, 1], 7 * E); }
  if (p == "cabeca") scale(E) cabeca_raw(c);
  if (p == "manga") { scale(E) manga_raw(c); if (c == "branco") bola("ombro", [-1, 0, 0], (BRACO_X - 5.5 - 13 + 1.5) * E); }
  if (p == "mao") { scale(E) mao_raw(c); if (c == "pele") bola("cotovelo", [0, 0, 1], 5.4 * E); }
  if (p == "perna") { scale(E) perna_raw(c); if (c == "azul") bola("quadril", [0, 0, 1], 6 * E); }
}
module encaixes(p) {
  if (p == "tronco") {
    encaixe("ombro", [1, 0, 0], [0, 0, 1]);
    mirror([1, 0, 0]) encaixe("ombro", [1, 0, 0], [0, 0, 1]);
    encaixe("quadril", [0, 0, -1], [0, 0, 1]);
    mirror([1, 0, 0]) encaixe("quadril", [0, 0, -1], [0, 0, 1]);
  }
  if (p == "cabeca") encaixe("pescoco", [0, 0, -1], [0, 0, 1]);
  if (p == "manga") encaixe("cotovelo", [0, 0, -1], [-1, 0, 0]);   // manga imprime deitada, lado de dentro para cima
}
module corpo(p, c) {
  o = ordem(p);
  i = [for (k = [0:len(o) - 1]) if (o[k] == c) k];
  if (len(i) > 0) difference() {
    raw(p, c);
    if (i[0] > 0) for (k = [0:i[0] - 1]) raw(p, o[k]);
    encaixes(p);
  }
}
module corpo_cor(p, c) { if (c == "todas") for (cc = CORES) corpo(p, cc); else corpo(p, c); }

module peca(nome, c) {
  b = nome == "manga_d" || nome == "manga_e" ? "manga" : nome == "mao_d" || nome == "mao_e" ? "mao" :
      nome == "perna_d" || nome == "perna_e" ? "perna" : nome;
  esq = nome == "manga_e" || nome == "mao_e" || nome == "perna_e";
  if (ORIENT == "impressao") {
    if (esq) mirror([1, 0, 0]) na_mesa(b) corpo_cor(b, c);
    else na_mesa(b) corpo_cor(b, c);
  } else {
    if (esq) mirror([1, 0, 0]) corpo_cor(b, c); else corpo_cor(b, c);
  }
}
// Posição de impressão: face plana na mesa, bolas apontando para cima.
module na_mesa(b) {
  if (b == "tronco") translate([0, 0, -28.5 * E]) children();
  if (b == "cabeca") translate([0, 0, -59.3 * E]) children();
  if (b == "perna") translate([-7.5 * E, 0, 0]) children();
  if (b == "mao") translate([-BRACO_X * E, 0, -29.5 * E]) children();
  if (b == "manga") translate([-50.5 * E, 0, (BRACO_X + 5.5) * E]) rotate([0, 90, 0]) children();
}

PECAS = ["tronco", "cabeca", "manga_d", "manga_e", "mao_d", "mao_e", "perna_d", "perna_e"];
if (PARTE == "montado") {
  for (p = PECAS) for (k = [0:3]) if (COR == "todas" || COR == CORES[k]) color(RGB[k]) peca(p, CORES[k]);
} else {
  if (COR == "todas") for (k = [0:3]) color(RGB[k]) peca(PARTE, CORES[k]);
  else peca(PARTE, COR);
}
