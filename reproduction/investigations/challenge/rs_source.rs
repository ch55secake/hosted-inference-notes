use roxmltree::Document;
fn probe(i: usize) -> bool {
    let mut ok = true;
    let size = [
        1, 127, 255, 256, 65532, 65533, 65534, 65535, 65536, 65537, 70001, 99880,
    ][i];
    for gap in [0, 1, 250, 252, 253, 254, 255, 256, 700] {
        let name = format!("j:{}", "x".repeat(size));
        let before = "<r xmlns:j=\"z\" a='b' ";
        let between = format!(
            "{}={}{}",
            " ".repeat(gap / 2),
            "\t".repeat(gap - gap / 2),
            "'"
        );
        let escaped = "A&amp;Ω";
        let offset = before.len() + name.len() + between.len();
        let xml = format!("{before}{name}{between}{escaped}' next='v'/>");
        let doc = Document::parse(&xml).unwrap();
        let node = doc.root_element().attributes().nth(1).unwrap();
        ok &= node.range_qname() == (before.len()..before.len() + name.len());
        ok &= node.range_value() == (offset..offset + escaped.len());
        ok &= node.value() == "A&Ω";
    }
    ok
}
