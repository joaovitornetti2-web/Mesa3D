// Gera uma linha de texto em relevo centrada na origem (usado pelo build_estojo.py)
T = "a² + b² = c²";
S = 7;
H = 0.8;      // relevo acima da parede
E = 0.4;      // quanto entra na parede
translate([0,0,-E]) linear_extrude(H+E)
  text(T, size=S, font="DejaVu Sans:style=Bold", halign="center", valign="center");
