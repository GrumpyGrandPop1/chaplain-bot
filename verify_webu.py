#!/usr/bin/env python3
"""Compare stored WEBU JSON against live eBible.org HTML pages (word-for-word, footnotes ignored)."""
import json,re,subprocess,html,sys,os
HERE=os.path.dirname(os.path.abspath(__file__))
def norm(s): return re.sub(r'\W','',html.unescape(s))
CHK=[('PSA',23),('GEN',1),('JHN',3),('ROM',8),('ISA',53),('PRO',3),('REV',22),('LUK',2),('MAT',1),('PSA',119),('EXO',20),('1CO',13)]
bad=0
for code,ch in CHK:
    url=f'https://ebible.org/engwebu/{code}{ch:03d}.htm' if code=='PSA' else f'https://ebible.org/engwebu/{code}{ch:02d}.htm'
    page=subprocess.run(['curl','-sSL',url],capture_output=True,text=True).stdout
    page=re.sub(r'<a [^>]*class="notemark".*?</a>','',page,flags=re.S)
    page=re.sub(r'<span class="verse"[^>]*>.*?</span>','',page,flags=re.S)
    page=re.sub(r'<div class=.chapterlabel.*?</div>','',page,flags=re.S)
    txt=norm(re.sub(r'<[^>]+>','',page))
    d=json.load(open(f'{HERE}/data/webu/json/{code}.json'))['chapters'][str(ch)]
    miss=[v for v,segs in d['verses'].items() if norm(' '.join(x for m,x in segs)) not in txt]
    print(code,ch,'verses',len(d['verses']),'not found on eBible page:',miss); bad+=len(miss)
print('TOTAL mismatches',bad)
