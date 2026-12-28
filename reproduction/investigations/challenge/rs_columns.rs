use litrs::{FloatLit, IntegerLit, Literal};
fn formatted(value: impl std::fmt::Display, s: &str) -> bool {
    let mut ok = value.to_string() == s;
    for w in [0, 4, 11, 30] {
        for p in [0, 2, 4, 19] {
            ok &= format!("{value:·^w$.p$}") == format!("{s:·^w$.p$}");
            ok &= format!("{value:*>w$.p$}") == format!("{s:*>w$.p$}");
            ok &= format!("{value:#<w$.p$}") == format!("{s:#<w$.p$}");
        }
    }
    ok
}
fn probe(i: usize) -> bool {
    let raw = [
        "0",
        "103",
        "0b1001",
        "0xff_u8",
        "20i32",
        "30_002u32",
        "0.2",
        "9.00",
        "7.11e3",
        "15.50f32",
        "1e-3",
        "4.0_f64",
    ][i];
    let lit = Literal::parse(raw.to_string()).unwrap();
    let good = formatted(lit, raw);
    let typed = if i < 6 {
        formatted(IntegerLit::parse(raw).unwrap(), raw)
    } else {
        formatted(FloatLit::parse(raw).unwrap(), raw)
    };
    good && typed
}
