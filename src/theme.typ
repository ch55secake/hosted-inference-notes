// Hosted Inference Notes — 7 × 9½ in.  The live column is 408 pt wide.
#let serif = "Libertinus Serif"
#let sans = "Source Sans Pro"
#let ink = rgb("#182c38")
#let quiet = rgb("#405968")
#let sea = rgb("#005d62")
#let rust = rgb("#9f4529")
#let mist = rgb("#e8f2ef")
#let sand = rgb("#f8eee5")
#let rule = rgb("#b6c7ca")
#let pale = rgb("#edf1f3")

#let caps(body, size: 9pt, color: sea) = text(
  font: sans, fill: color, size: size, weight: "semibold", tracking: .09em,
  upper(body),
)

#let paper(number, short, title, body) = {
  set document(
    title: title, description: "Hosted Inference Notes · Working paper " + number,
    date: datetime(year: 2026, month: 12, day: 26),
  )
  set page(
    width: 504pt, height: 684pt,
    margin: (x: 48pt, top: 59pt, bottom: 55pt),
    header-ascent: 32%, footer-descent: 34%,
    header: context [
      #set text(font: sans, size: 9.3pt, fill: quiet)
      #caps[Hosted Inference Notes]#h(1fr)
      #if counter(page).get().first() != 1 [
        #short#h(9pt)#text(fill: rule)[/]#h(9pt)
      ]Working paper #text(weight: "bold", fill: sea)[#number]
      #v(5pt)
      #line(length: 100%, stroke: .55pt + sea)
    ],
    footer: context [
      #set text(font: sans, size: 9pt, fill: quiet)
      #line(length: 100%, stroke: .45pt + rule)
      #v(5pt)
      Boxing Day edition#h(6pt)·#h(6pt)26 December 2026#h(1fr)
      #text(fill: ink, weight: "semibold", size: 10pt)[#counter(page).display()]
      #h(3pt)/#h(3pt)#counter(page).final().first()
    ],
  )
  set text(font: serif, size: 11.9pt, fill: ink, lang: "en", region: "GB",
    hyphenate: auto, number-type: "lining")
  set par(leading: .59em, spacing: .75em, justify: true)
  set heading(numbering: "1.1")
  show heading: set block(above: 15pt, below: 8pt, sticky: true)
  show heading: it => {
    set par(justify: false, leading: .35em)
    if it.numbering != none {
      text(font: sans, fill: sea, weight: "semibold", size: 14pt,
        counter(heading).display(it.numbering))
      h(8pt)
    }
    text(font: serif, size: if it.level == 1 { 16.6pt } else { 13pt }, weight: "bold", it.body)
  }
  show raw: set text(font: "DejaVu Sans Mono", size: .8em, fill: ink)
  show math.equation: set text(font: "New Computer Modern Math")
  show math.equation.where(block: true): set block(above: 10pt, below: 10pt)
  set math.equation(numbering: "(1)")
  set figure(gap: 6pt)
  show figure: set block(above: 12pt, below: 12pt, breakable: false)
  show figure.caption: it => block(width: 100%)[
    #set align(left)
    #set par(leading: .46em, justify: false)
    #set text(font: sans, size: 10pt, fill: quiet)
    #text(weight: "bold", fill: sea)[#it.supplement #it.counter.display(it.numbering).]
    #h(2pt)#it.body
  ]
  body
}

#let opening(title, subtitle, abstract, size: 27pt) = {
  block(width: 100%, below: 14pt)[
    #set par(justify: false, leading: 5.5pt)
    #text(size: size, weight: "bold", tracking: -.016em, title)
    #v(7pt)
    #text(size: 13pt, font: sans, fill: sea, subtitle)
  ]
  block(width: 100%, stroke: (left: 1.7pt + sea), inset: (left: 12pt, right: 5pt, y: 1pt))[
    #set text(size: 11.3pt)
    #set par(leading: .53em)
    #caps(size: 9.1pt)[Abstract]#h(5pt)#abstract
  ]
}

#let lead(s) = text(weight: "bold")[#s#h(.23em)]

// The first data row is row 1. Highlight only the rows central to the argument.
#let data(columns, heads, rows, caption, focus: (), aligns: none, size: 10.65pt, inset: 4pt) = {
  let table-body = {
    set par(justify: false, leading: .38em)
    set text(font: sans, size: size, number-width: "tabular")
    show table.cell.where(y: 0): set text(weight: "semibold", fill: white)
    show table.cell: it => {
      if it.y in focus { text(fill: sea, weight: "semibold", it) } else { it }
    }
    table(
      columns: columns, align: if aligns != none { aligns } else {
        (x, y) => if x == 0 { left } else { right }
      },
      inset: (x: 5.4pt, y: inset),
      fill: (x, y) => if y == 0 { ink } else if y in focus { mist },
      stroke: (x, y) => (bottom: if y == rows.len() { .55pt + quiet } else { .32pt + rule }),
      table.header(..heads), ..rows.flatten(),
    )
  }
  figure(table-body, kind: table, supplement: [Table], caption: caption)
}

// Figure coordinates are points from the top left of a 408 pt wide canvas.
#let drawing(height, caption, body, alt: none) = figure(
  block(width: 408pt, height: height * 1pt, above: 0pt, below: 0pt)[
    #set align(left + top)
    #set par(justify: false, leading: .35em)
    #set text(font: sans, size: 10pt, fill: ink, number-width: "tabular")
    #body
  ], kind: image, supplement: [Figure], caption: caption, alt: alt,
)

#let at(x, y, body) = place(top + left, dx: x * 1pt, dy: y * 1pt, body)
#let mark(x, y, w, body, pos: center, size: 10, color: ink, weight: "regular") = at(
  x, y, block(width: w * 1pt, align(pos, text(size: size * 1pt, fill: color, weight: weight, body))),
)
#let bar(x, y, w, h, color, edge: none) = at(
  x, y, rect(width: w * 1pt, height: h * 1pt, fill: color, stroke: edge),
)
#let dot(x, y, r, color, edge: none) = at(
  x - r, y - r, circle(radius: r * 1pt, fill: color, stroke: edge),
)
#let seg(x, y, xx, yy, color: quiet, thick: .8, dash: "solid") = at(
  x, y, line(end: ((xx - x) * 1pt, (yy - y) * 1pt),
    stroke: (paint: color, thickness: thick * 1pt, dash: dash)),
)

// Linked numerical citations; each full bibliographic entry links to its source.
#let c(..numbers) = box[
  #set text(font: sans, size: .85em, fill: sea, weight: "semibold")
  \[#numbers.pos().map(n => link(label("src-" + str(n)), str(n))).join([, ])\]
]
#let sources(items) = {
  heading(numbering: none)[References]
  set par(leading: .45em, justify: false, spacing: 5.6pt)
  set text(font: sans, size: 10.25pt, fill: quiet)
  for (i, item) in items.enumerate() {
    let (url, entry) = item
    let n = str(i + 1)
    [
      #block(width: 100%, breakable: false)[
        #grid(columns: (21pt, 1fr),
          text(weight: "semibold", fill: sea)[\[#n\]],
          link(url, entry),
        )
      ]#label("src-" + n)
    ]
  }
}
