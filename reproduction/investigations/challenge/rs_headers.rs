use httpdate::{fmt_http_date, parse_http_date};
fn probe(i: usize) -> bool {
    let hour = i * 2;
    let expected = format!("Fri, 15 May 2015 {:02}:17:38 GMT", hour);
    let canonical = parse_http_date(&expected).unwrap();
    let other = format!("Fri May 15 {:02}:17:38 2015", hour);
    let mut ok = parse_http_date(&other).ok() == Some(canonical);
    for sep in 0..=127u8 {
        let text = format!("Friday, 15-May-15{}{:02}:17:38 GMT", sep as char, hour);
        let val = parse_http_date(&text).ok().map(fmt_http_date);
        if sep == 32 {
            ok &= val.as_ref() == Some(&expected);
        } else {
            ok &= val.is_none();
        }
    }
    ok
}
