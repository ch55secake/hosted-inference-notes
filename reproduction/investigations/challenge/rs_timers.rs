use humantime::{parse_duration, DurationError::NumberOverflow};
use std::time::Duration;
fn probe(i: usize) -> bool {
    let s = [0, 12, u64::MAX - 1, u64::MAX][i / 3];
    let base = [0, 1, 999_999_999][i % 3];
    let billion = 1_000_000_000u128;
    let mut ok = true;
    for ms in [0, 1, 2, 399, 499, 500, 501, 733, 999, 1000, 1001] {
        let delta = ms * 1_000_000u128;
        for extra in [
            0,
            1,
            billion - 1,
            billion,
            billion.saturating_sub(delta),
            2 * billion - delta,
        ] {
            let sum = (s as u128) * billion + base + delta + extra;
            let expected = if sum / billion > u64::MAX as u128 {
                Err(NumberOverflow)
            } else {
                Ok(Duration::new(
                    (sum / billion) as u64,
                    (sum % billion) as u32,
                ))
            };
            for input in [
                format!("{s}s {base}ns {ms}ms {extra}ns"),
                format!("{ms}ms {extra}ns {base}ns {s}s"),
            ] {
                if parse_duration(&input) != expected {
                    ok = false
                }
            }
        }
    }
    ok
}
