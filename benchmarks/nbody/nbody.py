import math


class Body:
    def __init__(self, x, y, vx, vy, m):
        self.x, self.y, self.vx, self.vy, self.m = x, y, vx, vy, m


def step(bodies, dt):
    for i in range(len(bodies)):
        a = bodies[i]
        for j in range(i + 1, len(bodies)):
            b = bodies[j]
            dx, dy = a.x - b.x, a.y - b.y
            d = dx * dx + dy * dy + 0.01
            f = dt / (d * math.sqrt(d))
            a.vx -= dx * b.m * f
            a.vy -= dy * b.m * f
            b.vx += dx * a.m * f
            b.vy += dy * a.m * f
    for b in bodies:
        b.x += dt * b.vx
        b.y += dt * b.vy


bodies = [Body(i * 1.5, i * i * 0.5, 0.1 * i, -0.2 * i, 1.0 + i) for i in range(5)]
for _ in range(200000):
    step(bodies, 0.001)
print("%.6f %.6f" % (bodies[0].x, bodies[4].y))
