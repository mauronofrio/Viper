package main

import (
	"fmt"
	"strconv"
	"strings"
)

func main() {
	count := map[string]int{}
	for r := 0; r < 500000; r++ {
		for _, w := range strings.Fields("the quick brown fox " + strconv.Itoa(r%1000)) {
			count[w]++
		}
	}
	fmt.Println(len(count), count["the"], count["7"])
}
