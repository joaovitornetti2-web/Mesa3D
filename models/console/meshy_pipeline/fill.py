import trimesh, numpy as np
from scipy import ndimage as nd
SX, SY, SZ, P = 0.2562, 0.2381, 0.2562, 0.4
m = trimesh.load('snes_meshy_raw.stl'); m.merge_vertices()
m.apply_transform(np.diag([SX, SY, SZ, 1])); m.apply_translation(-m.bounds[0] + 2 * P)
shape = np.ceil((m.bounds[1] + 2 * P) / P).astype(int) + 1
g = np.zeros(shape, bool); print('grid', shape)
T = m.triangles
for t in T:
    L = max(np.linalg.norm(t[1]-t[0]), np.linalg.norm(t[2]-t[0]), np.linalg.norm(t[2]-t[1]))
    n = int(np.ceil(L / (P * 0.5))) + 1
    a, b = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n)); k = a + b <= 1
    a, b = a[k], b[k]
    pts = t[0] + np.outer(a, t[1]-t[0]) + np.outer(b, t[2]-t[0])
    i = np.floor(pts / P).astype(int); g[i[:,0], i[:,1], i[:,2]] = True
print('surface voxels', g.sum())
for it in (1, 2, 3, 4):
    d = nd.binary_dilation(g, iterations=it); f = nd.binary_fill_holes(d)
    gain = f.sum() / d.sum(); print('dilate', it, 'gain', round(gain, 2))
    if gain > 3: break
f = nd.binary_erosion(f, iterations=it) | g
np.save('solid.npy', f); print('solid mm3', f.sum() * P**3)
