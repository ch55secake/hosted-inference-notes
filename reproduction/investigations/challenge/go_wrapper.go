package main

import (
	"fmt"
	p "github.com/spf13/pflag"
	"reflect"
	"strings"
)

func probes() {
	n := 0
	for _, pre := range []string{"", "a", "b", "ab"} {
		for _, rest := range []string{"-xby", "-q=green", "--child=x"} {
			ok := true
			for _, tail := range [][]string{{"--alpha", "-b"}, {"plain", "--", "--alpha"}, {"--", "-b", "-a"}, {"--nonexistent", "--a=3", ""}} {
				fs := p.NewFlagSet("worker", p.ContinueOnError)
				fs.SetInterspersed(false)
				fs.ParseErrorsAllowlist.UnknownFlagsHandling = p.PassUnknownFlagToArgs
				a := fs.BoolP("alpha", "a", false, "")
				b := fs.BoolP("beta", "b", false, "")
				want := append([]string{rest}, tail...)
				cmd := append([]string{}, want...)
				if !strings.HasPrefix(rest, "--") {
					cmd[0] = "-" + pre + rest[1:]
				} else if len(pre) > 0 {
					cmd = append([]string{"-" + pre}, cmd...)
				}
				err := fs.Parse(cmd)
				if err != nil || *a != strings.Contains(pre, "a") || *b != strings.Contains(pre, "b") || !reflect.DeepEqual(fs.Args(), want) || fs.ArgsLenAtDash() != -1 {
					ok = false
				}
			}
			expect(fmt.Sprint(n), fmt.Sprint(ok), "true")
			n++
		}
	}
}
