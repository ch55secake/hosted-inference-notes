package main

import (
	"fmt"
	d "github.com/shopspring/decimal"
)

func expected(c int64, delta, mode int) int64 {
	m := int64(1)
	for i := 0; i < delta || i < -delta; i++ {
		m *= 10
	}
	if delta >= 0 {
		return c * m
	}
	q := c / m
	if c%m == 0 {
		return q
	}
	if c > 0 && (mode == 0 || mode == 2) {
		return q + 1
	}
	if c < 0 && (mode == 1 || mode == 2) {
		return q - 1
	}
	return q
}

func probes() {
	for mode, op := range []func(d.Decimal, int32) d.Decimal{
		d.Decimal.RoundCeil, d.Decimal.RoundFloor, d.Decimal.RoundUp, d.Decimal.RoundDown,
	} {
		for sign := int64(-1); sign <= 1; sign++ {
			ok := true
			for _, m := range []int64{1, 5, 9, 10, 11, 50, 91, 995, 1000, 1001, 20005, 90009} {
				for exp := -3; exp <= 3; exp++ {
					for places := -5; places <= 5; places++ {
						c := sign * m
						if c == 0 && m != 1 {
							continue
						}
						z := d.New(c, int32(exp))
						value := op(z, int32(places))
						need := expected(c, exp+places, mode)
						if z.Coefficient().String() != fmt.Sprint(c) || z.Exponent() != int32(exp) ||
							value.Coefficient().String() != fmt.Sprint(need) ||
							value.Exponent() != int32(-places) {
							ok = false
						}
					}
				}
			}
			expect(fmt.Sprint(mode, "/", sign), fmt.Sprint(ok), "true")
		}
	}
}
