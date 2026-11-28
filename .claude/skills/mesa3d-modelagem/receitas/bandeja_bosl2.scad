// Receita BOSL2: bandeja de dados com cantos arredondados, chanfro anti-"pé de elefante"
// e furos de ímã por baixo. Mostra os idiomas do BOSL2 que mais ajudam em peças de mesa:
//   cuboid(rounding=, edges=)      arredonda só as arestas escolhidas
//   chamfer + edges=BOT            chanfro na base (a 1ª camada espalha ~0.3 mm)
//   diff() + tag("remove")         subtrações sem difference() aninhado
//   attach()/position()            posiciona relativo a faces, não por coordenadas
//   grid_copies()                  repete furos em grade
//
// openscad -o bandeja.stl bandeja_bosl2.scad   (precisa do BOSL2: scripts/setup_ambiente.sh)
include <BOSL2/std.scad>
include <../../mesa3d-print/lib/mesa3d.scad>

LARG   = 120;   // externo X (mm)
PROF   = 90;    // externo Y
ALT    = 22;    // altura total
PAREDE = 3;
COBRE  = 0.8;   // plástico acima do ímã (4 camadas de 0.2): menos que isso o furo vaza
FUNDO  = IMA_H + COBRE;  // fundo derivado do ímã – fixo em 3 mm o furo de 3.2 atravessava
R_EXT  = 8;     // raio dos cantos verticais externos
R_INT  = 4;     // arredondado entre parede e fundo: dado não prende no canto
IMAS   = true;  // 4 ímãs 6x3 por baixo (prender numa chapa / no tampo)

$fn = 64;

diff()
cuboid([LARG, PROF, ALT], rounding = R_EXT, edges = "Z", anchor = BOT) {
    // chanfro de 0.6 mm na aresta de baixo: compensa o "pé de elefante"
    edge_profile(BOT) mask2d_chamfer(0.6);
    // cavidade: caixa arredondada nas verticais E no fundo
    tag("remove") position(TOP)
        cuboid([LARG - 2 * PAREDE, PROF - 2 * PAREDE, ALT - FUNDO + 0.01],
               rounding = R_INT, edges = [BOT, "Z"], except = TOP, anchor = TOP);
    // borda de cima levemente arredondada (conforto na mão)
    edge_profile(TOP) mask2d_roundover(1.2);
    // ímãs: furos abertos por baixo, cola o ímã depois (polaridade igual em todas!)
    if (IMAS)
        tag("remove") position(BOT)
            grid_copies(spacing = [LARG - 30, PROF - 30], n = [2, 2])
                down(0.01) cyl(d = IMA_D, h = IMA_H + 0.01, anchor = BOT);
}
