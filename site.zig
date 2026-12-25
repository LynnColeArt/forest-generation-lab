// Horizontal distances only. Elevation never changes the planting plan.
const std = @import("std");
const V = @Vector(3, f64);
const Random = std.Random;

fn distance(a: V, b: V) f64 {
    const d = a - b;
    return @sqrt(d[0] * d[0] + d[2] * d[2]);
}

pub const Plan = struct {
    roots: [16]V = undefined,
    radii: [16]f64 = undefined,
    count: usize = 0,
    half: f64 = 2,

    pub fn plant(self: *Plan, rng: Random, radius: f64, spacing: f64) void {
        const origin: V = @splat(0);
        var chosen = origin;
        var best = std.math.inf(f64);
        // Each ray intersects the exclusion disks in intervals. A candidate
        // beyond the outermost exit is always feasible, even in dense stands.
        if (self.count != 0) {
            for (0..32) |_| {
                const angle = 2 * std.math.pi * rng.float(f64);
                const direction: V = .{ @cos(angle), 0, @sin(angle) };
                var reach: f64 = 0;
                for (self.roots[0..self.count], 0..) |root, i| {
                    const limit = @max(spacing, radius + self.radii[i]);
                    const along = @reduce(.Add, direction * root);
                    const cross = direction[0] * root[2] - direction[2] * root[0];
                    if (@abs(cross) < limit) reach = @max(reach, along + @sqrt(limit * limit - cross * cross));
                }
                reach += 0.001 + spacing * 0.33 * rng.float(f64);
                const score = reach * (1 + 0.38 * rng.float(f64));
                if (score < best) {
                    chosen = direction * @as(V, @splat(reach));
                    best = score;
                }
            }
        }
        self.roots[self.count] = chosen;
        self.radii[self.count] = radius;
        self.count += 1;
        self.half = @max(self.half, distance(chosen, origin) + radius + 0.65);
    }

    pub fn grass(self: *const Plan, rng: Random, previous: []const V) V {
        var best: f64 = -1;
        var result: V = undefined;
        for (0..32) |_| {
            const angle = 2 * std.math.pi * rng.float(f64);
            const r = self.half * @sqrt(rng.float(f64));
            const p: V = .{ r * @cos(angle), 0, r * @sin(angle) };
            for (self.roots[0..self.count]) |root| {
                if (distance(root, p) < 0.61) break;
            } else {
                var gap = self.half;
                for (previous) |q| gap = @min(gap, distance(q, p));
                if (gap > best) {
                    best = gap;
                    result = p;
                }
            }
        }
        // The outer rim is always at least 65 cm beyond every trunk.
        return if (best < 0) .{ self.half, 0, 0 } else result;
    }
};

// Stick Man points are ellipsoids. Sample exactly the same upper envelope
// used by the editable terrain group, including where two mounds overlap.
pub const Ground = struct {
    const Patch = struct { center: V, radius: f64, rise: f64, color: u32 };
    patches: [4096]Patch = undefined,
    count: usize = 0,

    pub fn build(self: *Ground, rng: Random, half: f64, relief: f64) void {
        if (relief == 0) return;
        const step = 2.45;
        const n: i32 = @intFromFloat(@ceil((half + 1) / step));
        var i = -n;
        while (i <= n) : (i += 1) {
            var j = -n;
            while (j <= n) : (j += 1) {
                const x = step * (@as(f64, @floatFromInt(i)) + rng.float(f64) * 0.2 - 0.1);
                const z = step * (@as(f64, @floatFromInt(j)) + rng.float(f64) * 0.2 - 0.1);
                if (@sqrt(x * x + z * z) > half + 1.7) continue;
                const lift = relief * (0.5 + 0.27 * @sin(0.47 * x + 0.19 * z) + 0.23 * @cos(0.52 * z - 0.17 * x));
                const rise = 0.30 + 0.27 * lift;
                const colors = [_]u32{ 0x4a5a2e, 0x516430, 0x536532, 0x495e2d };
                if (self.count == self.patches.len) return;
                self.patches[self.count] = .{ .center = .{ x, lift - rise, z }, .radius = 2.8 + 0.19 * rng.float(f64), .rise = rise, .color = colors[rng.uintLessThan(usize, colors.len)] };
                self.count += 1;
            }
        }
    }

    pub fn height(self: *const Ground, p: V) f64 {
        if (self.count == 0) return 0;
        var y: f64 = -0.48;
        for (self.patches[0..self.count]) |m| {
            const d = p - m.center;
            const q = (d[0] * d[0] + d[2] * d[2]) / (m.radius * m.radius);
            if (q < 1) y = @max(y, m.center[1] + m.rise * @sqrt(1 - q));
        }
        return y;
    }

    pub fn emit(self: *const Ground, send: anytype) void {
        for (self.patches[0..self.count]) |m| {
            send(-2, m.center[0], m.center[1], m.center[2], 2 * m.radius, 2 * m.rise, 2 * m.radius, m.color, false);
        }
    }
};
