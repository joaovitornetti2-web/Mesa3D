// Insert (régua) personalizado do "Pencil Case" (BK-Projects) – tema matemática.
// Gera só a parte em relevo (texto + escala) no sistema de coordenadas
// da peça "text_shape" do 3MF original; o script substitui a malha.
// Face da régua: 130.8 x 18.5 mm. Relevo 0.6 mm.

NOME      = "Ana Luiza Berwanger";
TURMA     = "3º ano • 2026";
SIMBOLOS  = ["π", "+", "−", "×", "÷", "=", "√", "∑", "∞", "%"];
FONTE     = "DejaVu Sans:style=Bold";
RELEVO    = 0.6;
L = 130.8;  W = 18.5;           // face da régua
TAM_NOME  = 5.6;                 // altura de fonte (mm)
TAM_TURMA = 4.2;
TAM_SIMB  = 3.6;

$fn = 24;
module texto(t, s, h="center") text(t, size=s, font=FONTE, halign=h, valign="baseline");

translate([-0.46, -0.45, -0.01])      // centro da face no sistema da peça
linear_extrude(RELEVO + 0.01) {
  // escala de régua 0–12 cm na borda de baixo
  for (i = [0:120]) {
    comp = (i % 10 == 0) ? 3.4 : (i % 5 == 0) ? 2.4 : 1.5;
    translate([-60 + i - 0.25, -W/2 + 0.3]) square([0.5, comp]);
  }
  // nome
  translate([0, -2.6]) texto(NOME, TAM_NOME);
  // turma no centro do topo, símbolos dos dois lados
  translate([0, 4.3]) texto(TURMA, TAM_TURMA);
  for (k = [0:len(SIMBOLOS)-1]) {
    lado = k % 2 == 0 ? -1 : 1;
    j = floor(k/2);
    translate([lado * (26.5 + j * 8.2), 4.6]) texto(SIMBOLOS[k], TAM_SIMB);
  }
}
