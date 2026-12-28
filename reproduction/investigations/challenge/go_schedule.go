package main

import (
	"fmt"
	c "github.com/robfig/cron/v3"
	"time"
)

func probes() {
	idx := 0
	for _, a := range []int{1, 2, 4, 11} {
		for _, b := range []int{1, 2, 3} {
			ok := true
			for _, mark := range []string{"*", "?"} {
				expr := fmt.Sprintf("5 17 %s/%d * %s/%d", mark, a, mark, b)
				job, err := c.ParseStandard(expr)
				if err != nil {
					ok = false
					continue
				}
				for k := 0; k < 390; k += 3 {
					start := time.Date(2024, time.January, 1+k, 17, 5, 0, 0, time.UTC)
					d := start
					for {
						d = d.AddDate(0, 0, 1)
						date := (d.Day()-1)%a == 0
						dow := int(d.Weekday())%b == 0
						if (a == 1 || b == 1) && date && dow || a > 1 && b > 1 && (date || dow) {
							break
						}
					}
					if !job.Next(start).Equal(d) {
						ok = false
					}
				}
			}
			expect(fmt.Sprint(idx), fmt.Sprint(ok), "true")
			idx++
		}
	}
}
