// Logo FATOR + traço, no plano X-Z, extrudado ao longo de Y (o script corta na frente do peito).
E = 1; XC = 29.4; ZC = 35.2; LARG = 17.5;
module logo2d() {
  translate([XC, ZC + 0.9]) resize([LARG, 0], auto = true)
    text("FATOR", size = 5, halign = "center", valign = "center", font = "Liberation Sans:style=Bold", $fn = 48);
  translate([XC, ZC - 3.0]) rotate(4) intersection() {
    translate([0, 40]) difference() { circle(41.4, $fn = 300); translate([0, 0.25]) circle(40.2, $fn = 300); }
    translate([-6.8, -5]) square([13.6, 10]);
  }
}
scale(E) rotate([90, 0, 0]) linear_extrude(80, center = true) logo2d();
