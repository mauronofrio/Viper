package main

import (
	"fmt"
	"math"
)

type Body struct{ x, y, vx, vy, m float64 }

func step(v []*Body, dt float64) {
	for i, a := range v {
		for _, b := range v[i+1:] {
			dx, dy := a.x-b.x, a.y-b.y
			d := dx*dx + dy*dy + 0.01
			f := dt / (d * math.Sqrt(d))
			a.vx -= dx * b.m * f
			a.vy -= dy * b.m * f
			b.vx += dx * a.m * f
			b.vy += dy * a.m * f
		}
	}
	for _, b := range v {
		b.x += dt * b.vx
		b.y += dt * b.vy
	}
}

func main() {
	var v []*Body
	for i := 0; i < 5; i++ {
		n := float64(i)
		v = append(v, &Body{n * 1.5, n * n * 0.5, 0.1 * n, -0.2 * n, 1 + n})
	}
	for k := 0; k < 200000; k++ {
		step(v, 0.001)
	}
	fmt.Printf("%.6f %.6f\n", v[0].x, v[4].y)
}
