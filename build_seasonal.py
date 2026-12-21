#!/usr/bin/env python3
"""Build data/seasonal.json from the Revised Common Lectionary pages published by the Vanderbilt Divinity Library.
Source pages (cached in data/lect_src/):
  https://lectionary.library.vanderbilt.edu/daily-readings/?y=18921   (Year B, Nov 26 2026 - Nov 25 2027)
  https://lectionary.library.vanderbilt.edu/daily-readings/?y=19342   (Year C, Nov 25 2027 - Nov 2028)
  https://lectionary.library.vanderbilt.edu/texts/?y=<id>&z=<season>&d=<n>  (Sunday/feast readings, linked from the daily page)
Nothing is chosen by us: citations are copied as published. Run once (needs network); daily runs read the JSON only."""
import re, os, json, html, time, subprocess, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data/lect_src")
os.makedirs(SRC, exist_ok=True)
BASE = "https://lectionary.library.vanderbilt.edu"
PAGES = {"B": f"{BASE}/daily-readings/?y=18921", "C": f"{BASE}/daily-readings/?y=19342"}

def easter(y):
    a=y%19; b=y//100; c=y%100; d=b//4; e=b%4; f=(b+8)//25; g=(b-f+1)//3
    h=(19*a+b-d-g+15)%30; i=c//4; k=c%4; l=(32+2*e+2*i-h-k)%7; m=(a+11*h+22*l)//451
    mo=(h+l-7*m+114)//31; da=(h+l-7*m+114)%31+1
    return dt.date(y,mo,da)
def advent1(y):
    d=dt.date(y,12,24); sun=d-dt.timedelta(days=(d.weekday()+1)%7)  # Sunday on/before Dec 24
    return sun-dt.timedelta(days=21)

def season_of(d):
    for y in (d.year-1, d.year):
        pass
    e=easter(d.year); ash=e-dt.timedelta(days=46); pent=e+dt.timedelta(days=49)
    if ash<=d<e-dt.timedelta(days=7): return "lent"
    if e-dt.timedelta(days=7)<=d<e: return "holy_week"   # Palm/Passion Sunday .. Holy Saturday
    if e<=d<=pent: return "easter"
    a=advent1(d.year)
    if a<=d<=dt.date(d.year,12,24): return "advent"
    if d>=dt.date(d.year,12,25): return "christmas"
    if d<=dt.date(d.year,1,5): return "christmas"
    return None

def get(url, name):
    p=os.path.join(SRC,name)
    if not os.path.exists(p):
        subprocess.run(["curl","-sSL","-o",p,url],check=True); time.sleep(0.4)
    return open(p,encoding="utf-8").read()

def parse_daily_page(htmltxt):
    out={}
    for did,body in re.findall(r'<li class="reading" id="(\d{8})">(.*?)</li>',htmltxt,flags=re.S):
        d=dt.datetime.strptime(did,"%m%d%Y").date()
        link=re.search(r'<a name="\d{8}" href="([^"]*texts/[^"]*)">\s*(.*?)\s*</a>',body,flags=re.S)
        if link:
            out.setdefault(d,[]).append({"type":"feast","url":html.unescape(link.group(1)),"label":re.sub(r"\s+"," ",re.sub(r"<[^>]+>","",html.unescape(link.group(2)))).strip()})
        else:
            refs=[html.unescape(x).strip() for x in re.findall(r'data-actual-title="([^"]*)"',body)]
            out.setdefault(d,[]).append({"type":"daily","refs":refs,"url":f"{BASE}/daily-readings/?y=%s#%s"%("YEAR",did)})
    return out

ROLE={"gospel_oth":"alternate gospel","hebrew_oth":"alternate first reading","epistle_oth":"alternate second reading","hebrew":"first reading","first":"first reading","psalm":"psalm","psalm_oth":"alternate psalm","epistle":"second reading","gospel":"gospel"}
def parse_texts_page(t):
    res=[]
    seen=set()
    for pid,ref in re.findall(r'href="#pericope_([a-z_0-9]+)"><(?:em><)?span title="[^"]*">([^<]*)</span>',t):
        if pid in seen: continue   # page repeats its reading list; keep first
        seen.add(pid)
        res.append({"role":ROLE.get(pid.replace("_reading",""),pid.replace("_reading","").replace("_"," ")),"ref":html.unescape(ref).strip()})
    if not res:  # e.g. Easter Vigil page: no pericope list, readings are <h2> headings in order
        for h in re.findall(r'<h2[^>]*>(.*?)</h2>',t,flags=re.S):
            h=re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]+>","",re.sub(r'title="[^"]*"',"",h)))).strip()
            if h in ("Readings For The Week","Readings For The Season","Daily Readings"): return []  # default page, not this feast
            if h and h!="Announcement": res.append({"role":"vigil reading","ref":h})
    return res

if __name__=="__main__":
    days={}
    for yr,url in PAGES.items():
        pg=get(url,f"dr_{yr}.html")
        yid=re.search(r"y=(\d+)",url).group(1)
        for d,ents in parse_daily_page(pg).items():
            for e in ents:
                if e["type"]=="daily": e["url"]=e["url"].replace("YEAR",yid)
            days.setdefault(d,[])
            # B and C overlap on Nov 25-26 only; keep first seen (B) for overlap
            if not days[d]: days[d]=ents
    ranges=[(dt.date(2026,12,16),dt.date(2027,5,16)),(dt.date(2027,11,28),dt.date(2027,12,31))]
    out={}
    for d in sorted(days):
        if not any(a<=d<=b for a,b in ranges): continue
        s=season_of(d)
        if s is None: continue
        entries=[]
        for e in days[d]:
            if e["type"]=="feast":
                tid=re.search(r"y=(\d+)&z=([a-z])&d=(\d+)",e["url"])
                t=get(e["url"],"texts_%s_%s_%s.html"%tid.groups())
                rd=parse_texts_page(t)
                if rd: entries.append({"label":e["label"],"url":e["url"],"readings":rd})  # skips pages with no readings (e.g. Annunciation transferred)
            else:
                entries.append({"label":"Daily readings","url":e["url"],"readings":[{"role":None,"ref":r} for r in e["refs"]]})
        out[d.isoformat()]={"season":s,"entries":entries}
    meta={"source":"Revised Common Lectionary (Consultation on Common Texts), as published by the Vanderbilt Divinity Library",
          "urls":[PAGES["B"],PAGES["C"],BASE+"/","(Sunday/feast pages: %s/texts/?y=<id>&z=<season>&d=<n>, URL stored per entry)"%BASE],
          "fetched":dt.date.today().isoformat(),
          "notes":"Weekday entries are the RCL Daily Readings (psalm, OT, NT) as listed by date; Sundays/feasts are the Sunday/festival lections. Citations copied as published; the site's NRSV text is NOT used. Where a Sunday psalm is listed with an alternate, both are stored (role 'psalm' and 'alternate psalm').",
          "computed":{"easter_2027":easter(2027).isoformat(),"ash_wednesday_2027":(easter(2027)-dt.timedelta(days=46)).isoformat(),"pentecost_2027":(easter(2027)+dt.timedelta(days=49)).isoformat(),"advent1_2026":advent1(2026).isoformat(),"advent1_2027":advent1(2027).isoformat()}}
    json.dump({"meta":meta,"dates":out},open(os.path.join(HERE,"data/seasonal.json"),"w"),indent=1,ensure_ascii=False)
    print(len(out),"dates;",meta["computed"])
