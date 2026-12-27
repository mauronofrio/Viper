#include <cmath>
#include <cstdio>
#include <vector>
struct Body { double x, y, vx, vy, m; };
static void step(std::vector<Body>& v, double dt) {
    for (size_t i = 0; i < v.size(); ++i) {
        Body& a = v[i];
        for (size_t j = i + 1; j < v.size(); ++j) {
            Body& b = v[j];
            double dx = a.x - b.x, dy = a.y - b.y, d = dx * dx + dy * dy + 0.01, f = dt / (d * std::sqrt(d));
            a.vx -= dx * b.m * f; a.vy -= dy * b.m * f; b.vx += dx * a.m * f; b.vy += dy * a.m * f;
        }
    }
    for (Body& b : v) { b.x += dt * b.vx; b.y += dt * b.vy; }
}
int main() {
    std::vector<Body> v; for (int i = 0; i < 5; ++i) v.push_back({i * 1.5, i * i * 0.5, 0.1 * i, -0.2 * i, 1.0 + i});
    for (int k = 0; k < 200000; ++k) step(v, 0.001);
    std::printf("%.6f %.6f\n", v[0].x, v[4].y);
}
