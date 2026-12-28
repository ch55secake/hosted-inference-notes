use bitflags::{bitflags, bitflags_match};
use std::cell::Cell;
bitflags! {
    #[derive(PartialEq,Debug)]
    struct F: u8 {
        const X = 1;
        const Y = 2;
        const Z = 4;
        const V = 8;
    }
}
fn probe(i: usize) -> bool {
    let value = F::from_bits_retain(i as u8);
    let calls = Cell::new(0);
    let next = || {
        calls.set(calls.get() + 1);
        F::from_bits_retain(i as u8)
    };
    let patterns = Cell::new(0);
    let see = |bit| {
        patterns.set(patterns.get() + 1);
        F::from_bits_retain(bit)
    };
    let out = bitflags_match!(next(), {
        see(6) => 1,
        see(1) => { 2 },
        see(7) => 3,
        see(1) => 4,
        _ => 5,
    });
    let want = match i {
        6 => 1,
        1 => 2,
        7 => 3,
        _ => 5,
    };
    let short = calls.get() == 1 && patterns.get() == want.min(4) && out == want;
    let tail = bitflags_match!(next(), {_ => {39}});
    let check = bitflags_match!(value, { F::Z=>true, _=>false });
    short && tail == 39 && calls.get() == 2 && check == (i == 4) && value.bits() == i as u8
}
