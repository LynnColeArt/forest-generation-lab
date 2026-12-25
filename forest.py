"""Convert the geometry stream into a self-contained Stick Man edit batch."""
import ctypes as C
from dataclasses import dataclass
from math import sin, tau
from pathlib import Path

Emit = C.CFUNCTYPE(None, C.c_int, *([C.c_double] * 6), C.c_uint, C.c_bool)
grow = C.CDLL(str(Path(__file__).with_name('libgrove.so').resolve())).grow
grow.argtypes = [Emit, C.c_uint, C.c_uint, C.c_uint, C.c_double, C.c_uint, C.c_double, C.c_uint]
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
    detail: int = 0

    def operations(self):
        if not (0 <= self.trees <= 16 and 0 <= self.grass <= 128 and
                2 <= self.height <= 10 and .1 <= self.blade <= 1.5 and
                0 <= self.wind <= 1 and self.species in (0, 1, 2) and
                self.detail in (0, 1, 2, 3) and 0 <= self.seed < 2**32):
            raise ValueError("Plot parameters outside supported range")
        plants = []

        @Emit
        def collect(parent, x, y, z, w, h, d, color, flex):
            if parent < 0:
                plants.append([])
            plants[-1].append((parent, [round(v, 4) for v in (x, y, z)],
                               [round(v, 4) for v in (w, h, d)], color, flex))

        grow(collect, self.seed, self.trees, self.species, self.height, self.grass, self.blade, self.detail)
        count = sum(map(len, plants))
        if count > 4096:
            raise ValueError(f'{count:,} points exceed the 4,096-point skeleton limit. '
                             'Reduce detail or plant count.')
        ops = []
        for i, plant in enumerate(plants):
            grass = i >= self.trees
            kind = 'Grass' if grass else ('Pine' if self.species == 1 or (self.species == 0 and i % 2 == 0) else 'Oak')
            refs = []
            limbs = []
            for j, (parent, position, size, color, flex) in enumerate(plant):
                name = f'p{i}_{j}'
                ref = '@' + name
                ops.append({'op': 'add_point', 'as': name, 'position': position, 'size': size})
                rgb = [round(((color >> shift) & 255) / 255, 4) for shift in (16, 8, 0)]
                ops.append(dict(op='set_object_color', id=ref, rgb=rgb))
                if parent >= 0:
                    ops.append(dict(op='connect', endpoints=[refs[parent], ref]))
                if flex:
                    limbs.append(([refs[parent], ref], position))
                refs.append(ref)
            root = plant[0][1]
            group = f'g{i}'
            ops.append({'op': 'create_group', 'as': group, 'points': refs,
                        'name': f'{kind} {i+1}', 'pivot': root})
            if self.wind:
                for edge, (x, y, z) in limbs:
                    for step in range(9):
                        phase = tau * step / 8 - .55*x - .15*z - .4*y
                        arc = self.wind * (.09*sin(phase) + .035*sin(2*phase))
                        ops.append(dict(op='set_bend_key', edge=edge, frame=1+step*12,
                                        radians=[round(arc*.3, 6), 0, round(arc, 6)]))
                for step in range(9):
                    wave = sin(tau * step / 8 - .55 * root[0] - .15 * root[2])
                    bend = self.wind * (.32 if grass else (.015 if limbs else .055)) * wave
                    ops.append(dict(op='set_group_key', group='@'+group, frame=1+step*12,
                                    radians=[0, 0, round(bend, 6)]))
        return ops
