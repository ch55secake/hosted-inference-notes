use semver::{Version, VersionReq};
fn probe(i: usize) -> bool {
    let a = 1 + i / 4;
    let b = i % 4;
    let c = i * 3;
    let mut ok = true;
    for suffix in ["-beta", "-beta+job.7", "-rc.2", "", "+artifact"] {
        let text = format!("{a}.{b}.{c}{suffix}");
        let v = Version::parse(&text).unwrap();
        for (cap, ord) in [
            (a.to_string(), 0),
            (format!("{a}.{b}"), 1),
            (format!("{a}.{b}.{c}"), 2),
            (format!("{}", a - 1), 3),
            (format!("{}", a + 1), 4),
            (format!("{a}.{}", b + 1), 4),
        ] {
            for symbol in ["<", "<="] {
                let partial = ord <= 1;
                let incl = symbol == "<=";
                let want = if partial {
                    incl && v.pre.is_empty()
                } else if ord == 2 {
                    incl || !v.pre.is_empty()
                } else {
                    ord == 4
                };
                let rule = format!(">={a}.{b}.{c}-alpha, {symbol}{cap}");
                let q = VersionReq::parse(&rule).unwrap();
                ok &= q.matches(&v) == want;
            }
        }
    }
    ok
}
