package main

import (
	"fmt"
	s "github.com/Masterminds/semver/v3"
)

func observe(raw string, op int) (got string) {
	v := s.MustParse(raw)
	defer func() {
		if recover() != nil {
			got = "panic"
		}
		if v.Original() != raw {
			got = "input changed"
		}
	}()
	switch op {
	case 0:
		out := v.IncMajor()
		got = out.Original()
	case 1:
		out := v.IncMinor()
		got = out.Original()
	case 2:
		out := v.IncPatch()
		got = out.Original()
	}
	return
}

func probes() {
	const max = ^uint64(0)
	values := []uint64{0, 23, max - 1, max}
	for op := 0; op < 3; op++ {
		for _, tail := range []string{"", "+run.89", "-rc.3", "-alpha.2+ci"} {
			ok := true
			for _, prefix := range []string{"", "v"} {
				for _, x := range values {
					for _, y := range values {
						for _, z := range values {
							raw := fmt.Sprintf("%s%d.%d.%d%s", prefix, x, y, z, tail)
							next := [3]uint64{x, y, z}
							inc := op != 2 || tail == "" || tail[0] != '-'
							want := "panic"
							if !inc || next[op] != max {
								if inc {
									next[op]++
								}
								for i := op + 1; i < 3; i++ {
									next[i] = 0
								}
								want = fmt.Sprintf("%s%d.%d.%d", prefix, next[0], next[1], next[2])
							}
							if observe(raw, op) != want {
								ok = false
							}
						}
					}
				}
			}
			expect(fmt.Sprint(op, "/", tail), fmt.Sprint(ok), "true")
		}
	}
}
