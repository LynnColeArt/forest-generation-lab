// Each root begins an independent plant. Parent indices are local to it.
const site = @import("site.zig");
const std = @import("std");
const V = @Vector(3, f64);
const Emit = *const fn (i32, f64, f64, f64, f64, f64, f64, u32, bool) callconv(.c) void;

fn polar(r: f64, a: f64, y: f64) V {
    return .{ r * @cos(a), y, r * @sin(a) };
}

fn point(emit: Emit, parent: i32, p: V, width: f64, height: f64, rgb: u32) void {
    emit(parent, p[0], p[1], p[2], width, height, width, rgb, false);
}

const Tree = struct {
    emit: Emit,
    rng: std.Random,
    detail: u32,
    ground: *const site.Ground,
    next: i32 = 0,

    fn add(self: *Tree, parent: i32, p: V, w: f64, h: f64, rgb: u32) i32 {
        return self.jointPoint(parent, p, w, h, rgb, false);
    }

    fn jointPoint(self: *Tree, parent: i32, p: V, w: f64, h: f64, rgb: u32, flex: bool) i32 {
        const width = @max(0.041, w);
        self.emit(parent, p[0], p[1], p[2], width, @max(0.041, h), width, rgb, flex);
        self.next += 1;
        return self.next - 1;
    }

    fn noise(self: *Tree) f64 {
        return self.rng.float(f64) * 2 - 1;
    }

    // Root flares split into shallow lateral roots, with the tips at grade.
    fn roots(self: *Tree, p: V, h: f64, oak_tree: bool) void {
        const w = h * (if (oak_tree) @as(f64, 0.088) else 0.057);
        const base = self.add(-1, p, w, w, 0x493326);
        for (0..6) |i| {
            const a = @as(f64, @floatFromInt(i)) * 1.047 + self.noise() * 0.34;
            const r = w * (1.15 + self.noise() * 0.34);
            var foot = p + polar(r * 0.4, a, 0);
            foot[1] = self.ground.height(foot) + w * 0.12;
            const flare = self.add(base, foot, w * 0.46, w * 0.51, 0x61432f);
            var tip = p + polar(r, a + self.noise() * 0.32, 0);
            tip[1] = self.ground.height(tip);
            _ = self.add(flare, tip, 0.044, 0.047, 0x70533b);
        }
    }

    fn detailedPine(self: *Tree, p: V, h: f64) void {
        self.roots(p, h, false);
        const phase = self.noise() * 3;
        var trunk: i32 = 0;
        const colors = [_]u32{ 0x123c33, 0x185142, 0x256149, 0x377655, 0x54875c, 0x80a669 };
        for (0..13) |i| {
            const t = @as(f64, @floatFromInt(i)) / 13;
            const stem = p + polar(h * 0.024 * t * t, phase + t, h * (0.225 + 0.755 * t + 0.014 * self.noise()));
            const w = h * 0.042 * (1 - t);
            trunk = self.add(trunk, stem, w, w, 0x77523a);
            const n = if (i < 9) @as(usize, 5) else 4;
            for (0..n) |j| {
                const a = phase + @as(f64, @floatFromInt(i)) * 2.4 + 6.283 * @as(f64, @floatFromInt(j)) / @as(f64, @floatFromInt(n)) + 0.27 * self.noise();
                const len = h * (0.226 - 0.19 * t) * (1 + 0.24 * self.noise());
                const slope = 0.58 * t - 0.38 + self.noise() * 0.15;
                var prev = trunk;
                const shade = @min(4, (i + j % 3) / 3);
                for (0..3) |k| {
                    const u = @as(f64, @floatFromInt(k + 1)) / 3;
                    const pos = stem + polar(len * u, a + 0.09 * self.noise(), len * u * (slope + 0.25 * u));
                    const width = len * (0.36 - 0.28 * u);
                    const joint = self.jointPoint(prev, pos, width, width * 0.82, colors[shade], k == 0 and j == 0);
                    prev = joint;
                    // Lateral sprays on an upturned, gravity-loaded bough.
                    for ([_]f64{ -1, 1 }) |side| {
                        const dist = len * (0.51 - 0.31 * u) * (1 + 0.22 * self.noise());
                        const angle = a + side * (1.1 - 0.32 * u);
                        const end = pos + polar(dist, angle, dist * (0.27 * self.noise() - 0.12 + t * 0.36));
                        if (self.detail == 1 and (k == 2 or (k == 1 and side < 0))) continue;
                        const spray = self.add(joint, end, dist * 0.37, dist * 0.31, colors[shade + 1]);
                        if (self.detail == 3) {
                            for ([_]f64{ -0.95, 0, 0.95 }) |offset| {
                                const needle = end + polar(dist * 0.51, angle + offset, dist * (0.15 + 0.19 * offset));
                                _ = self.add(spray, needle, 0.041, 0.041, colors[shade + 1]);
                            }
                        }
                    }
                }
            }
        }
        _ = self.add(trunk, p + polar(h * 0.024, phase + 1, h), 0.045, 0.06, 0x98b561);
    }

    fn forkOak(self: *Tree, p: V, h: f64) void {
        self.roots(p, h, true);
        const phase = self.noise() * 3;
        var trunk: i32 = 0;
        for (0..8) |i| {
            const t = @as(f64, @floatFromInt(i)) / 8;
            const a = phase + 2.4 * t * 8 + 0.27 * self.noise();
            const stem = p + polar(h * 0.041, phase + t * 2, h * (0.2 + 0.45 * t));
            const w = h * 0.024 * @sqrt(8 - 8 * t);
            trunk = self.add(trunk, stem, w, w, 0x644733);
            self.limb(trunk, stem, h, a, 0.27 + 0.86 * t, 0.20 - 0.081 * t, 0.024, 3);
        }
    }

    // The sum of squared daughter diameters equals the parent area factor
    // before taper and Stick Man's minimum width. Higher orders turn skyward.
    fn limb(self: *Tree, parent: i32, p: V, h: f64, a: f64, elevation: f64, len: f64, width: f64, depth: u32) void {
        const pitch = elevation + self.noise() * 0.19;
        const length = h * len * (1 + 0.23 * self.noise());
        const tip = p + polar(length * @cos(pitch), a, length * @sin(pitch));
        const w = width * h;
        const joint = self.jointPoint(parent, tip, w, w, if (depth > 1) 0x694832 else 0x846140, depth == 3);
        if (depth > 0) {
            const split = 0.5 + self.noise() * 0.155;
            for ([_]f64{ -1, 1 }) |side| {
                const ratio = if (side < 0) split else 1 - split;
                const az = a + side * (0.84 + 0.37 * self.noise());
                const up = pitch * 0.63 + 0.41 + side * 0.29;
                self.limb(joint, tip, h, az, up, len * 0.74, width * @sqrt(ratio) * 0.94, depth - 1);
            }
            return;
        }
        const palette = [_]u32{ 0x2e5427, 0x436d2e, 0x578133, 0x729634, 0x8aa63d, 0xa9b852 };
        const r = h * (0.084 + 0.022 * self.noise());
        const center = tip + polar(r * 0.22, a, r * 0.49);
        const light = std.math.clamp((tip[1] / h - 0.4) * 6 + 1 + self.noise(), 0, 4);
        const shade: usize = @intFromFloat(light);
        const mass = self.add(joint, center, r * 1.19, r * 0.91, palette[shade]);
        for (0..6) |j| {
            const az = a + 2.4 * @as(f64, @floatFromInt(j));
            const offset = r * (0.64 + 0.23 * self.noise());
            const leaf = center + polar(offset, az, r * (0.18 + 0.54 * self.noise()));
            const size = r * (0.72 + 0.16 * self.noise());
            if (self.detail == 1 and j >= 3) continue;
            const sun = @as(usize, @intFromBool(leaf[1] > center[1]));
            const cluster = self.add(mass, leaf, size, size * 0.71, palette[shade + sun]);
            if (self.detail == 3) {
                for ([_]f64{ -1.5, 0, 1.5 }) |turn| {
                    const direction = az + turn;
                    const edge = leaf + polar(size * 0.79, direction, size * (0.23 + 0.38 * @sin(direction * 5)));
                    const tint = shade + @as(usize, @intFromBool(edge[1] > leaf[1] and @cos(direction) > -0.5));
                    _ = self.add(cluster, edge, size * 0.52, size * 0.21, palette[tint]);
                }
            }
        }
    }

    fn pine(self: *Tree, p: V, h: f64) void {
        var trunk = self.add(-1, p, h * 0.065, h * 0.055, 0x644338);
        const phase = self.noise() * 3;
        const greens = [_]u32{ 0x153e34, 0x185241, 0x226249, 0x316e4c, 0x46835b, 0x6b995e };
        for (0..11) |i| {
            const t = @as(f64, @floatFromInt(i)) / 11;
            const stem = p + polar(h * 0.021 * t, phase, h * (0.28 + 0.72 * t));
            const w = h * 0.047 * (1 - t);
            trunk = self.add(trunk, stem, w, w, 0x795439);
            for (0..5) |j| {
                const a = phase + 2.4 * t * 11 + 1.257 * @as(f64, @floatFromInt(j)) + self.noise() * 0.24;
                const length = h * (0.21 - 0.165 * t) * (1 + self.noise() * 0.25);
                const droop = length * (0.30 - 0.65 * t + 0.17 * self.noise());
                const green = greens[(i + j % 2) / 2];
                const mid = self.add(trunk, stem + polar(length * 0.47, a, -droop * 0.48), length * 0.44, length * 0.36, green);
                _ = self.add(mid, stem + polar(length, a + 0.11 * self.noise(), -droop), length * 0.105, length * 0.12, green);
                for ([_]f64{ -1, 1 }) |side| {
                    const shoot = stem + polar(length * (0.77 + 0.18 * self.noise()), a + side * 0.43, -droop * 0.8 + length * 0.14 * self.noise());
                    _ = self.add(mid, shoot, length * 0.135, length * 0.095, green);
                }
            }
        }
        _ = self.add(trunk, p + polar(h * 0.021, phase, h), 0.05, 0.06, 0x92af67);
    }

    fn oak(self: *Tree, p: V, h: f64) void {
        const phase = self.noise() * 3;
        const root = self.add(-1, p, h * 0.103, h * 0.065, 0x503429);
        const knee = self.add(root, p + polar(h * 0.024, phase, h * 0.14), h * 0.067, h * 0.07, 0x62412f);
        const fork = p + polar(h * 0.036, phase + 0.52, h * 0.32);
        const base = self.add(knee, fork, h * 0.058, h * 0.06, 0x70503a);
        const greens = [_]u32{ 0x3b642c, 0x507b32, 0x628735, 0x79993a, 0x92aa46 };
        for (0..8) |i| {
            const t = @as(f64, @floatFromInt(i)) / 8;
            const a = phase + 2.4 * t * 8 + 0.28 * self.noise();
            const reach = h * (0.26 - 0.22 * t) * (0.96 + 0.23 * self.noise());
            const rise = h * (0.17 + 0.36 * t + 0.047 * self.noise());
            const joint = fork + polar(reach * 0.6, a + 0.32, rise * 0.4);
            const elbow = self.add(base, joint, h * 0.034, h * 0.034, 0x715038);
            const b = fork + polar(reach, a, rise);
            const end = self.add(elbow, b, h * 0.021, h * 0.021, 0x80563b);
            for (0..4) |j| {
                const az = a + 1.57 * @as(f64, @floatFromInt(j)) + 0.45 * self.noise();
                const crown = b + polar(h * (0.093 + 0.03 * self.noise()), az, h * (0.071 + 0.058 * self.noise()));
                const twig = self.add(end, crown, h * 0.011, h * 0.011, 0x74563b);
                const green = greens[(i + j % 3) / 2];
                const r = h * (0.131 + 0.036 * self.noise());
                const center = crown + polar(0.02, az, r * 0.42);
                const leaf = self.add(twig, center, r * 1.24, r, green);
                for (0..2) |k| {
                    const offset = az + (if (k == 0) @as(f64, 1) else -1);
                    const tip = center + polar(0.62 * r, offset, r * (0.21 + 0.4 * self.noise()));
                    _ = self.add(leaf, tip, r * 0.77, r * 0.65, greens[@min(4, (i + j % 3 + k) / 2)]);
                }
            }
        }
    }
};

fn tuft(emit: Emit, p: V, h: f64, phase: f64) void {
    point(emit, -1, p, 0.11, 0.08, 0x577730);
    for (0..5) |i| {
        const t: f64 = @floatFromInt(i);
        const a = phase + t * 2.4;
        point(emit, 0, p + polar(h * 0.12 * t, a, h * (1 - 0.12 * t)), 0.041, 0.05, if (i % 2 == 0) 0xb4cc52 else 0x87ad36);
    }
}

export fn grow(emit: Emit, seed: u32, count: u32, species: u32, height: f64, grass: u32, blade: f64, detail: u32, minimum: f64, relief: f64, continuous: bool) void {
    if (count > 16 or grass > 128) return;
    var prng = std.Random.DefaultPrng.init(seed);
    const rng = prng.random();
    var layout = std.Random.DefaultPrng.init(seed ^ 0x31aca);
    var terrain = std.Random.DefaultPrng.init(seed ^ 0xb1d5);
    var plan = site.Plan{};
    var ground = site.Ground{};
    var heights: [16]f64 = undefined;
    var seeds: [16]u64 = undefined;
    const n: u32 = @intFromFloat(@ceil(@sqrt(@as(f64, @floatFromInt(@max(count, 1))))));
    const spacing = @max(3.2, height * 0.79);
    const side = @as(f64, @floatFromInt(n)) * spacing;
    for (0..count) |i| {
        // Keep the original random stream so spacing changes only placement.
        const x = (@as(f64, @floatFromInt(i % n)) + 0.32 + 0.36 * rng.float(f64)) * spacing - side / 2;
        const z = (@as(f64, @floatFromInt(i / n)) + 0.32 + 0.36 * rng.float(f64)) * spacing - side / 2;
        heights[i] = height * (0.83 + 0.31 * rng.float(f64));
        seeds[i] = rng.int(u64);
        const pine = species == 1 or (species == 0 and i % 2 == 0);
        if (minimum > 0) {
            plan.plant(layout.random(), heights[i] * (if (pine) @as(f64, 0.24) else 0.38), minimum);
        } else {
            plan.roots[i] = .{ x, 0, z };
            plan.half = side * 0.71 + 1;
            plan.count += 1;
        }
    }
    if (continuous and relief > 0) ground.spline(plan.half, relief) else ground.build(terrain.random(), plan.half, relief);
    for (plan.roots[0..count], 0..) |*root, i| {
        root[1] = ground.height(root.*);
        var local = std.Random.DefaultPrng.init(seeds[i]);
        var tree = Tree{ .emit = emit, .rng = local.random(), .detail = detail, .ground = &ground };
        const conifer = species == 1 or (species == 0 and i % 2 == 0);
        if (detail > 0) {
            if (conifer) tree.detailedPine(root.*, heights[i]) else tree.forkOak(root.*, heights[i]);
        } else if (conifer) tree.pine(root.*, heights[i]) else tree.oak(root.*, heights[i]);
    }
    var made: usize = 0;
    var tufts: [128]V = undefined;
    for (0..grass * 8) |_| {
        if (made == grass) break;
        var p: V = if (minimum > 0) plan.grass(layout.random(), tufts[0..made]) else .{ (rng.float(f64) - 0.5) * side, 0, (rng.float(f64) - 0.5) * side };
        for (plan.roots[0..count]) |root| {
            const d = p - root;
            if (d[0] * d[0] + d[2] * d[2] < 0.36) break;
        } else {
            p[1] = ground.height(p);
            tufts[made] = p;
            tuft(emit, p, blade * (0.65 + 0.6 * rng.float(f64)), rng.float(f64) * 6.28);
            made += 1;
        }
    }
    ground.emit(emit);
}
