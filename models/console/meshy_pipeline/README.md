# Carcaça do SNES feita a partir do Meshy
Tarefa image-to-3d 01a258a6-71c0-7714-89bb-2f27856c39ee (meshy-t3-preview, sem textura, 10 créditos), entrada `foto_entrada.png`.
Rodar em meshy_output/: fill.py (voxeliza e preenche) -> shell.py (casca 2.4 mm, cavidade do dock 201x51.2, nervuras, passagem de cabos) -> dec.py no Blender (reduz malha) -> inverter normais se volume < 0.
