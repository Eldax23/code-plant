// Pure pixel-art renderer, shared by shell.qml and tools/preview.py.
// render(state, t) -> array of [x, y, width, color] runs on a W x H grid.
var W = 76, H = 92;
var FLOWERS = ["#ff8fb1", "#ffd166", "#b79cff", "#7cc6ff", "#ff9f6b", "#f4f1ff", "#ff6b7d", "#8ff0d0"];

function clamp(v) { return Math.max(0, Math.min(1, v)); }

// Stable pseudo-random number per id, so the plant keeps its shape as it grows.
function rnd(n) {
    var s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
    return s - Math.floor(s);
}

function mix(a, b, k) {
    var out = "#";
    for (var i = 1; i < 7; i += 2) {
        var p = parseInt(a.substr(i, 2), 16), q = parseInt(b.substr(i, 2), 16);
        out += ("0" + Math.round(p + (q - p) * k).toString(16)).slice(-2);
    }
    return out;
}

function repoColor(name) {
    var h = 0;
    for (var i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) % 9973;
    return FLOWERS[h % FLOWERS.length];
}

function render(state, t) {
    var g = clamp(state.growth), hp = clamp(state.health), dry = 1 - hp;
    var grid = new Array(W * H);
    var soilY = H - 17, cx = W / 2;

    function px(x, y, c) {
        x = Math.round(x); y = Math.round(y);
        if (x >= 0 && x < W && y >= 0 && y < H) grid[y * W + x] = c;
    }
    function row(x, y, w, c) { for (var i = 0; i < w; i++) px(x + i, y, c); }

    // Healthy green -> thirsty yellow -> crispy brown.
    function tint(green, yellow, brown) {
        return dry < 0.5 ? mix(green, yellow, dry * 2) : mix(yellow, brown, dry * 2 - 1);
    }
    var leafDark = tint("#2f7d4a", "#8a8a3a", "#6b4a2c");
    var leafMid = tint("#46a85f", "#b3ab48", "#8a6238");
    var leafLight = tint("#7fd67f", "#d8cf6a", "#a87c4a");
    var woody = clamp(g * 1.6);
    var bark = mix(leafDark, "#70492f", woody), barkLight = mix(leafMid, "#956743", woody);

    // Pot
    for (var i = 0; i < 4; i++) row(cx - 14, soilY + i, 28, i === 3 ? "#8f4429" : "#c96a43");
    for (i = 0; i < 12; i++) {
        var inset = 2 + Math.floor(i / 4);
        row(cx - 14 + inset, soilY + 4 + i, 28 - inset * 2, "#b55a37");
        row(cx - 14 + inset, soilY + 4 + i, 3, "#d27a52");
        row(cx + 10 - inset, soilY + 4 + i, 4, "#8f4429");
    }
    row(cx - 14, soilY, 28, "#e08a60");
    row(cx - 12, soilY, 24, mix("#3f2a20", "#9a7a5c", dry));
    row(cx - 8, soilY - 1, 16, mix("#54382a", "#ad8d6d", dry));

    var leaves = [];

    function branch(x, y, angle, len, width, depth, birth, id) {
        var p = clamp((g - birth) / 0.34);
        if (p <= 0) return;
        var steps = Math.max(1, Math.round(len * p));
        for (var s = 0; s < steps; s++) {
            angle += (rnd(id * 17 + s) - 0.5) * 0.2;
            // Outer branches sag when thirsty.
            if (depth > 0) angle += (angle >= 0 ? 1 : -1) * dry * 0.075;
            var height = (soilY - y) / soilY;
            x += Math.sin(angle) + Math.sin(t * 1.3 + y * 0.04) * 0.035 * height * (0.4 + hp);
            y -= Math.cos(angle);
            y = Math.min(y, soilY - 2);
            var w = Math.max(1, Math.round(width * (0.35 + 0.65 * g) * (1 - 0.4 * s / len)));
            for (var k = 0; k < w; k++) px(x - w / 2 + k, y, k === 0 && w > 1 ? barkLight : bark);
            if ((depth > 0 && s % 4 === 2) || (depth === 0 && g < 0.35 && s % 6 === 4))
                leaves.push([x, y, id * 31 + s, p, s % 8 < 4 ? -1 : 1]);
        }
        leaves.push([x, y, id * 31 + 997, p, 1]);
        if (depth < 3) {
            var n = depth === 0 ? 3 : 2;
            for (var c = 0; c < n; c++) {
                var spread = n === 3 ? (c - 1) * 0.72 : (c - 0.5) * 1.05;
                branch(x, y, angle * 0.75 + spread + (rnd(id * 7 + c) - 0.5) * 0.3,
                       len * (0.56 + rnd(id * 5 + c) * 0.14), width * 0.6, depth + 1,
                       birth + 0.17 + rnd(id * 3 + c) * 0.06, id * 4 + c + 1);
            }
        }
    }
    if (g > 0.005) branch(cx, soilY - 1, 0, 27, 4.5, 0, -0.06, 1);

    leaves.forEach(function (l) {
        if (rnd(l[2] + 3) < (dry - 0.45) * 1.3) {       // dropped when very dry
            if (rnd(l[2] + 9) < 0.5) row(6 + rnd(l[2] + 5) * (W - 14), H - 1, 2, leafMid);
            return;
        }
        var r = (1.2 + rnd(l[2]) * 1.6) * (0.55 + 0.45 * l[3]) * (0.65 + 0.35 * hp);
        var x = l[0] + l[4] * 1.6, y = l[1] + dry * 2;
        for (var dy = -Math.ceil(r); dy <= r; dy++)
            for (var dx = -Math.ceil(r * 1.4); dx <= r * 1.4; dx++)
                if (dx * dx / 1.96 + dy * dy <= r * r)
                    px(x + dx, y + dy, dy > r * 0.35 ? leafDark : (dx + dy < -r * 0.5 ? leafLight : leafMid));
    });

    // One flower per 2 commits this week (max 14), coloured by repo.
    var blooms = [];
    (state.week || []).forEach(function (w) {
        for (var i = 0; i < Math.ceil(w.commits / 2); i++) blooms.push([i, repoColor(w.repo)]);
    });
    blooms.sort(function (a, b) { return a[0] - b[0]; });   // every repo gets a bloom first
    var spots = leaves.slice().sort(function (a, b) { return rnd(a[2] + 77) - rnd(b[2] + 77); });
    var used = [];
    if (hp > 0.35 && g > 0.12) for (i = 0; i < spots.length && used.length < Math.min(14, blooms.length); i++) {
        var f = spots[i];
        if (used.some(function (u) { return Math.abs(u[0] - f[0]) + Math.abs(u[1] - f[1]) < 8; })) continue;
        var col = mix(blooms[used.length][1], "#9a7a5c", dry * 0.7);
        used.push(f);
        var fx = Math.round(f[0]), fy = Math.round(f[1] - 1);
        px(fx - 1, fy, col); px(fx + 1, fy, col); px(fx, fy - 1, col); px(fx, fy + 1, mix(col, "#402030", 0.25));
        px(fx, fy, "#fff3b0");
    }

    // Watering shower after a fresh commit.
    if (state.watering) for (i = 0; i < 26; i++) {
        var fall = (t * 1.1 + rnd(i + 50)) % 1;
        var rx = cx - 22 + rnd(i + 90) * 44, ry = fall * soilY;
        px(rx, ry, "#8fd3ff"); px(rx, ry + 1, "#5aaeea");
    }

    var runs = [];
    for (var yy = 0; yy < H; yy++) for (var xx = 0; xx < W;) {
        var color = grid[yy * W + xx], start = xx++;
        while (xx < W && grid[yy * W + xx] === color) xx++;
        if (color) runs.push([start, yy, xx - start, color]);
    }
    return runs;
}
