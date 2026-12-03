// Porta-canetas em forma de xícara com pires (1 cor). O emblema com a logo é impresso à parte,
// fino e plano, e colado curvado no rebaixo da frente (o rebaixo é recortado por gerar.py).
// Imprime em pé, sem suporte: pires na mesa, alça com o lado de baixo a 45°.
include <BOSL2/std.scad>

R       = 48;    // raio externo do corpo (Ø96)
ALTURA  = 110;   // topo da borda, medido da mesa
PAREDE  = 3.0;   // 1.0 mm de rebaixo do emblema + 2.0 mm atrás
FUNDO   = 3.0;   // fundo interno acima do pires
PIRES_R = 64;    // Ø128
PIRES_H = 4.5;
R_BOJO  = 12;    // arredondado da base do corpo (curva de xícara)
ALCA_R  = 5.5;   // raio do "tubo" da alça

$fn = 160;

// perfil (x = raio, y = altura) em largura total, para o offset não deixar pino no centro
// o corpo afunda 1.2 mm no pires: o rebaixo decorativo do pires (0.8 mm) fica embaixo dele
// e, sem isso, a xícara saía como corpo solto flutuando 0.8 mm acima do pires
AFUNDA = 1.2;
module perfil_externo()
    translate([0, PIRES_H - AFUNDA])
        rect([2 * R, ALTURA - PIRES_H + AFUNDA], rounding = [1.4, 1.4, R_BOJO, R_BOJO], anchor = FWD);

module perfil_cavidade()
    union() {
        offset(r = -PAREDE) translate([0, FUNDO]) perfil_externo();
        translate([0, ALTURA - 2]) rect([2 * (R - PAREDE), 10], anchor = FWD);   // abre o topo
    }

module corpo_solido()
    rotate_extrude() intersection() { perfil_externo(); translate([0, 0]) rect([R + 1, ALTURA + 1], anchor = FWD + LEFT); }

module cavidade()
    rotate_extrude() intersection() { perfil_cavidade(); rect([R, ALTURA + 20], anchor = FWD + LEFT); }

module pires()
    // disco com borda arredondada e leve rebaixo no topo (cara de pires)
    difference() {
        cyl(r = PIRES_R, h = PIRES_H, rounding2 = 1.8, rounding1 = 0.6, anchor = BOT);
        up(PIRES_H - 0.8) cyl(r1 = PIRES_R - 10, r2 = PIRES_R - 6, h = 0.81, anchor = BOT);
    }

// alça: círculo varrido ao longo de um caminho suavizado no plano XZ, lado +X.
// Trecho de baixo sobe a ~45° (imprime sem suporte); trecho de cima é ponte curta até a parede.
ALCA = [[R - 3, 0, 34], [R + 10, 0, 46], [R + 21, 0, 60], [R + 24, 0, 74], [R + 21, 0, 88], [R + 11, 0, 97], [R - 3, 0, 102]];
module alca()
    path_sweep(circle(r = ALCA_R, $fn = 40), smooth_path(ALCA, size = 6, splinesteps = 12));

difference() {
    union() { corpo_solido(); pires(); alca(); }
    cavidade();
}
