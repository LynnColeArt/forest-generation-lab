"""Convert the geometry stream into a self-contained Stick Man edit batch."""
import ctypes as C
from dataclasses import dataclass
from math import sin, tau
from pathlib import Path

Emit = C.CFUNCTYPE(None, C.c_int, *([C.c_double] * 6), C.c_uint)
grow = C.CDLL(str(Path(__file__).with_name('libgrove.so').resolve())).grow
grow.argtypes = [Emit, C.c_uint, C.c_uint, C.c_uint, C.c_double, C.c_uint, C.c_double]
grow.restype = None


@dataclass(frozen=True)
class Plot:
    seed: int = 42
    trees: int = 9
    species: int = 0
    height: float = 5
    grass: int = 64
    blade: float = .68
    wind: float = 0

    def operations(self):
        if not (0 <= self.trees <= 16 and 0 <= self.grass <= 128 and
                2 <= self.height <= 10 and .1 <= self.blade <= 1.5 and
                0 <= self.wind <= 1 and self.species in (0, 1, 2) and
                0 <= self.seed < 2**32):
            raise ValueError("Plot parameters outside supported range")
        plants = []

        @Emit
        def collect(parent, x, y, z, w, h, d, color):
            if parent < 0:
                plants.append([])
            plants[-1].append((parent, [round(v, 4) for v in (x, y, z)],
                               [round(v, 4) for v in (w, h, d)], color))

        grow(collect, self.seed, self.trees, self.species, self.height, self.grass, self.blade)
        ops = []
        for i, plant in enumerate(plants):
            grass = i >= self.trees
            kind = 'Grass' if grass else ('Pine' if self.species == 1 or (self.species == 0 and i % 2 == 0) else 'Oak')
            refs = []
            for j, (parent, position, size, color) in enumerate(plant):
                name = f'p{i}_{j}'
                ref = '@' + name
                ops.append({'op': 'add_point', 'as': name, 'position': position, 'size': size})
                rgb = [round(((color >> shift) & 255) / 255, 4) for shift in (16, 8, 0)]
                ops.append(dict(op='set_object_color', id=ref, rgb=rgb))
                if parent >= 0:
                    ops.append(dict(op='connect', endpoints=[refs[parent], ref]))
                refs.append(ref)
            root = plant[0][1]
            group = f'g{i}'
            ops.append({'op': 'create_group', 'as': group, 'points': refs,
                        'name': f'{kind} {i+1}', 'pivot': root})
            if self.wind:
                for step in range(9):
                    wave = sin(tau * step / 8 - .55 * root[0] - .15 * root[2])
                    bend = self.wind * (.32 if grass else .055) * wave
                    ops.append(dict(op='set_group_key', group='@'+group, frame=1+step*12,
                                    radians=[0, 0, round(bend, 6)]))
        return ops
