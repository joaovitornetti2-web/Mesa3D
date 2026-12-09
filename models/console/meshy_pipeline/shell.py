import numpy as np, trimesh
from scipy import ndimage as nd
from skimage import measure
P = 0.4
f = np.load('solid.npy')
X, Y, Z = f.shape
mm = lambda v: int(round(v / P))
# fundo reto: abaixo de 27 mm repete a seção de 27 mm (laterais verticais, cabe o dock)
zb = mm(27)
f[:, :, :zb] = f[:, :, zb:zb+1]
f[:, :, 0] = False           # z=0 vazio -> base começa em 0.4
# cavidade do dock
DOCK_L, DOCK_P, FOLGA = 201, 51.2, 1.0
cx = X * P / 2; cy = 138.0
cav = np.zeros_like(f)
x0, x1 = mm(cx - DOCK_L/2 - FOLGA), mm(cx + DOCK_L/2 + FOLGA)
y0, y1 = mm(cy - DOCK_P/2 - FOLGA), mm(cy + DOCK_P/2 + FOLGA)
cav[x0:x1, y0:y1, :] = True
xs = np.where(f.any(axis=(1, 2)))[0]
print('largura externa', (xs[-1]-xs[0]+1)*P, 'cavidade', (x1-x0)*P, 'x', x0, x1, xs[0], xs[-1])
# interior oco (aberto embaixo): erosão com o fundo estendido para baixo
W = 6  # 2.4 mm
pad = np.concatenate([np.repeat(f[:, :, 1:2], W + 2, axis=2), f[:, :, 1:]], axis=2)
inner = nd.binary_erosion(pad, iterations=W)[:, :, W + 2 - 1:]
inner = np.concatenate([inner, np.zeros((X, Y, Z - inner.shape[2]), bool)], axis=2)[:, :, :Z]
inner[:, :, 0] = True
inner &= ~nd.binary_dilation(cav, iterations=W)          # paredes em volta do dock
for yr in (37, 73, 202):                                   # nervuras (pontes curtas)
    inner[:, mm(yr) - 2:mm(yr) + 2, :] = False
# passagem de cabos atrás (da cavidade até a traseira), 140 x 40 mm
cab = np.zeros_like(f); cab[mm(cx - 70):mm(cx + 70), y1 - 2:, :mm(40)] = True
# friso decorativo a 26 mm
band = np.zeros_like(f); band[:, :, mm(25.2):mm(26.8)] = True
groove = band & f & ~nd.binary_erosion(f, iterations=2)
shell = f & ~inner & ~cav & ~cab & ~groove
shell = nd.binary_opening(shell, iterations=1) | (shell & nd.binary_erosion(f, iterations=1))
lab, n = nd.label(shell); sizes = nd.sum(shell, lab, range(1, n + 1))
shell = lab == (np.argmax(sizes) + 1); print('componentes', n, 'mantido', sizes.max())
v, fa, _, _ = measure.marching_cubes(np.pad(shell, 1).astype(np.float32), 0.5, spacing=(P, P, P))
mesh = trimesh.Trimesh(v - P, fa); trimesh.smoothing.filter_taubin(mesh, iterations=6)
mesh.apply_translation([-mesh.bounds[0][0], -mesh.bounds[0][1], -mesh.bounds[0][2]])
print('faces', len(mesh.faces), 'watertight', mesh.is_watertight, mesh.extents)
mesh.export('casca_hi.stl')
