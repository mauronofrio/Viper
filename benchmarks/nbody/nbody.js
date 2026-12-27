class Body { constructor(x, y, vx, vy, m) { this.x = x; this.y = y; this.vx = vx; this.vy = vy; this.m = m; } }
function step(v, dt) {
  for (let i = 0; i < v.length; i++) {
    const a = v[i];
    for (let j = i + 1; j < v.length; j++) {
      const b = v[j], dx = a.x - b.x, dy = a.y - b.y, d = dx * dx + dy * dy + 0.01, f = dt / (d * Math.sqrt(d));
      a.vx -= dx * b.m * f; a.vy -= dy * b.m * f; b.vx += dx * a.m * f; b.vy += dy * a.m * f;
    }
  }
  for (const b of v) { b.x += dt * b.vx; b.y += dt * b.vy; }
}
const v = []; for (let i = 0; i < 5; i++) v.push(new Body(i * 1.5, i * i * 0.5, 0.1 * i, -0.2 * i, 1 + i));
for (let k = 0; k < 200000; k++) step(v, 0.001);
console.log(v[0].x.toFixed(6) + " " + v[4].y.toFixed(6));
