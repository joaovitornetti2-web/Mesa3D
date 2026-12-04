// Logo FATOR + traço no plano X-Z, extrudado ao longo de Y (o script corta só a frente do peito).
// XC = centro, ZTOPO = topo das letras, LARG = largura do texto (mm, já na escala do boneco).
E = 1; XC = 29.4; ZTOPO = 39.0; LARG = 17.5;
ALT = LARG * 0.235;          // altura das letras de "FATOR" em Liberation Sans Bold
module logo2d() {
  translate([XC, ZTOPO - ALT / 2]) resize([LARG, 0], auto = true)
    text("FATOR", size = 5, halign = "center", valign = "center", font = "Liberation Sans:style=Bold", $fn = 48);
  k = LARG / 17.5;
  translate([XC, ZTOPO - ALT - 2.2 * k]) rotate(4) intersection() {
    translate([0, 40 * k]) difference() { circle(41.4 * k, $fn = 300); translate([0, 0.25 * k]) circle(40.2 * k, $fn = 300); }
    translate([-6.8 * k, -5 * k]) square([13.6 * k, 10 * k]);
  }
}
rotate([90, 0, 0]) linear_extrude(80, center = true) logo2d();
