#import "theme.typ": *
#let papers = json(bytes(sys.inputs.at("papers")))
#set document(title:"Hosted Inference Notes",date:datetime(year:2026,month:12,day:26))
#set page(width:504pt,height:684pt,margin:(x:48pt,y:46pt),fill:rgb("#faf9f3"))
#set text(font:serif,fill:ink,lang:"en",region:"GB")
#set par(justify:false,leading:.32em)
#let label-at(x,y,content,col:sea) = at(x,y,caps(content,size:10pt,color:col))
#let fine(y,col:rule) = seg(0,y,408,y,color:col,thick:.6)

#label-at(0,0,[Working papers  /  01–07])
#mark(249,0,159,"26 December 2026",pos:right,size:11,color:quiet)
#fine(21,col:sea)
#at(-2,58,text(size:56pt,weight:"bold",tracking:-.021em)[Hosted])
#at(-2,115,text(size:56pt,weight:"bold",tracking:-.021em)[Inference Notes])
#at(1,184,text(font:sans,size:16pt,fill:sea)[The economics of reasoning with code])

// Seven bundles of parallel curves fan out from a common stem.
#at(0,252,block(width:408pt,height:226pt)[
  #for k in range(7) {
    let paint = (sea,ink,rust,sea,ink,rust,sea).at(k)
    let bend = (0,5,3,6,2,1,4).at(k)
    for i in range(13) {
      let a = (84 + k * 8.6 + i * .56)*1pt
      let b = (11 + k * 31 + i * 1.38)*1pt
      let c = (8 + bend * 31 + i * 1.38)*1pt
      let d = (23 + (6-k) * 27 + i * 1.38)*1pt
      place(top+left,curve(
        curve.move((0pt,a)),
        curve.cubic((65pt,a),(60pt,b),(135pt,b)),
        curve.cubic((186pt,b),(215pt,c),(272pt,c)),
        curve.cubic((330pt,c),(350pt,d),(408pt,d)),
        stroke:(paint:paint,thickness:.54pt),
      ))
    }
  }
])
#fine(530,col:sea)
#at(0,547,text(size:20pt,weight:"bold")[Boxing Day edition])
#at(0,577,text(font:sans,size:11pt,fill:quiet)[Seven studies of context, cost and passing repairs])
#mark(310,577,98,"Contents   →",pos:right,size:11,color:sea,weight:"semibold")

#pagebreak()
#set page(fill:white)
#label-at(0,0,[Hosted Inference Notes])
#mark(235,0,173,"Boxing Day edition",pos:right,size:11,color:quiet)
#fine(21,col:sea)
#at(0,40,text(size:27pt,weight:"bold")[Contents])
#at(0,74,text(font:sans,size:11.1pt,fill:quiet)[Choose a paper below. Tap the series name on any page to come back.])
#let blurbs = (
  "Three workers share a prefix. When should the others start?",
  "A lower bound for showing every pair of files together.",
  "What survives a model switch after the cache goes cold?",
  "Two branches find different fixes. Which ones survive the merge?",
  "Why reproducing 31,692 records saved less than ten cents.",
  "Separate the value of repeated evidence from the value of more code.",
  "How much is a second chance worth on a real repair?",
)
#for (i, entry) in papers.enumerate() {
  let y=106+i*57
  fine(y)
  mark(0,y+13,31,entry.number,pos:left,size:12,color:rust,weight:"semibold")
  at(32,y+11,text(size:14.5pt,weight:"bold")[#entry.title])
  mark(368,y+13,40,str(entry.start),pos:right,color:sea,weight:"bold",size:12)
  mark(32,y+34,373,blurbs.at(i),pos:left,size:10.75,color:quiet)
}
#fine(505,col:sea)
#at(0,523,block(width:408pt)[
  #set text(font:sans,size:11.1pt,fill:quiet)
  #set par(leading:.47em)
  #text(fill:ink,weight:"semibold")[Reading route.]
  For the context experiments, read 02, 06 and 07 together. For the cost
  of more reasoning, start with 03 and 04. The numbers above are PDF
  pages; each paper keeps its own numbering and references.
])
#mark(0,583,408,"26 December 2026",pos:left,size:9.5,color:quiet)
#mark(230,583,178,"Working papers   /   01–07",pos:right,size:9.5,color:quiet)
