"""Generated ordinary strings for an independent tokenizer check."""
import sys,random,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import tokenizer
def examples():
    for v in ('','A','\r\n','not\r\n\ta line','café 💬 東京','\u0085','\ufeff','\n\n\n','a\0b',
              "shouldn'T", "he'ſ", "ABCWe're", "Ñe'd","two  ✨\n  lines",
              '<|endoftext|>', '123456😀789', 'X'*20000,'!'*20000,' '*20000,'x  \r\n'*1600):
        yield v
    rng=random.Random(120903)
    vec=['a','A','\\','v','é','π','Ñ','Z','ϵ','α','¼','２','9','Δ','-','/','//',',','(',')',
        '東京','发','ð','ש','المغرب','گو','ت','क','ः','☀','🌄','🥡','K','ß','ü','ß',
        '  ','\u0301','\u2009','\u200d','\t','  \n','\n','\n\n','\u0085','\ufeff','\0',
        "don't", "You've", "ABC'RE","'ſ","Strange", "中文","שלום","नमस्ते","한국어"]
    for _ in range(3000):yield ''.join(rng.choices(vec,k=rng.randrange(1,180)))
def write(count):
    for x in examples():print(json.dumps([count(x),x],ensure_ascii=True,separators=(',',':')))
if __name__=='__main__':write(tokenizer(sys.argv[1]))
