package main

import (
	"fmt"
	h "github.com/dustin/go-humanize"
	"math/big"
	"strings"
)

func probes() {
	idx := 0
	for _, b := range []int64{1000, 1024} {
		names := []string{"B", "kB", "MB", "GB", "TB"}
		normal, precise, large := h.Bytes, h.BytesN, h.BigBytes
		custom := 4
		if b == 1024 {
			names = []string{"B", "KiB", "MiB", "GiB", "TiB"}
			normal, precise, large = h.IBytes, h.IBytesN, h.BigIBytes
			custom = 5
		}
		previous := b
		for power := 2; power <= 4; power++ {
			for _, n := range []int{2, custom} {
				ok := true
				granularity := int64(1)
				if n != 2 {
					granularity = 10
				}
				for _, step := range []int64{1, 3} {
					value := b*previous - step*previous/(4*granularity)
					answer := "1." + strings.Repeat("0", n-1) + " " + names[power]
					if step == 3 {
						if n == 2 {
							answer = fmt.Sprintf("%d %s", b-1, names[power-1])
						} else {
							answer = fmt.Sprintf("%d.9 %s", b-1, names[power-1])
						}
					}
					if precise(uint64(value), n) != answer {
						ok = false
					}
					if n == 2 {
						z := big.NewInt(value)
						if normal(uint64(value)) != answer || large(z) != answer || z.Int64() != value {
							ok = false
						}
					}
				}
				expect(fmt.Sprint(idx), fmt.Sprint(ok), "true")
				idx++
			}
			previous *= b
		}
	}
}
