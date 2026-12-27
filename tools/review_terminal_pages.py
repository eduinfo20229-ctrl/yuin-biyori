"""Review evidence for short or explicitly empty-followed landscape index pages, not a completion assertion.

A short page can be an intermediate result. Recheck the first and last known
pages and capture the next page, without requesting any stamp detail pages.
Only run this bounded probe against the official index and pagination URLs.
"""
import argparse,json,re,time
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin
from urllib.request import Request,build_opener
from urllib.robotparser import RobotFileParser
from review_index_changes import HOST,ROOT,ROBOTS,AGENT,PREFS,DETAIL,NoRedirect,Links,analyze_index,index_url

def require(ok,message):
    if not ok:raise ValueError(message)

def page_url(pref,n):
    require(pref in PREFS and type(n)==int and 2<=n<=50,'Bad page URL scope')
    return ROOT+'fuke/item.php?pref_id='+pref+'&page='+str(n)

def fetch_html(url):
    require(url==ROBOTS or any(url==index_url(p) or re.fullmatch(re.escape(ROOT)+'fuke/item\\.php\\?pref_id='+p+r'&page=(?:[2-9]|[1-4][0-9]|50)',url) for p in PREFS),'Unexpected URL')
    with build_opener(NoRedirect()).open(Request(url,headers={'User-Agent':AGENT}),timeout=30) as r:
        require(r.geturl()==url and r.status==200,'Unexpected status or redirect')
        raw=r.read(3000001);require(len(raw)<=3000000,'Oversized reply')
        charset=r.headers.get_content_charset()
        for enc in dict.fromkeys([charset,'utf-8','cp932']):
            if enc:
                try:return raw.decode(enc)
                except (UnicodeError,LookupError):pass
        raise ValueError('Unrecognized encoding')

def detail_ids(url,body):
    parser=Links();parser.feed(body)
    return sorted({int(m.group(1)) for link in parser.links if (m:=DETAIL.fullmatch(urljoin(url,link)))})

def terminal_eligible(progress,pref,n):
    """Only a short page or a full page followed by an exact zero-link hold."""
    pages=progress['verified_pages'].get(pref,{})
    if pref not in PREFS or type(n)!=int or not 2<=n<50 or sorted(map(int,pages))!=list(range(2,n+1)):
        return False
    last=pages[str(n)]
    if not 1<=len(last)<=40 or len(set(last))!=len(last) or any(type(i)!=int or i<=0 for i in last):
        return False
    holds=[p for p in progress.get('held_pages',[]) if p['prefecture_id']==pref]
    if not holds:return len(last)<40
    return len(holds)==1 and len(last)==40 and holds[0].get('page')==n+1 and holds[0].get('status')=='empty-or-overlap-review' and holds[0].get('source')==page_url(pref,n+1) and holds[0].get('count')==0 and holds[0].get('overlap')==0

def review(queue,baseline,progress,out,get=fetch_html,sleep=time.sleep):
    tasks=queue['tasks'];require(1<=len(tasks)<=2 and len({t['prefecture_id'] for t in tasks})==len(tasks),'Probe at most two distinct prefectures')
    require('public' not in out.resolve().parts,'Review outside public only')
    out.mkdir(parents=True,exist_ok=True)
    report={'review_only':True,'complete':False,'checked_at':datetime.now(timezone.utc).isoformat(),'tasks':[],'errors':[]}
    def save():(out/'terminal-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    def capture(label,url):
        if not robots.can_fetch(AGENT,url):raise PermissionError('robots restriction')
        sleep(delay);html=get(url);data=html.encode('utf-8')
        (out/(label+'.html')).write_bytes(data)
        return html,{'source':url,'sha256':sha256(data).hexdigest(),'bytes':len(data)}
    try:
        raw=get(ROBOTS);require(re.search(r'^\s*User-agent\s*:',raw,re.M|re.I),'Unrecognized robots.txt')
        robots=RobotFileParser();robots.parse(raw.splitlines());rate=robots.request_rate(AGENT)
        delay=max(8,robots.crawl_delay(AGENT) or 0,rate.seconds/rate.requests if rate and rate.requests else 0)
        report['minimum_delay_seconds']=delay
        for t in tasks:
            pref=t['prefecture_id'];n=t['last_verified_page'];pages=progress['verified_pages'].get(pref,{})
            require(terminal_eligible(progress,pref,n),'Not an eligible terminal candidate')
            last=pages[str(n)]
            f,fi=capture(pref+'-first',index_url(pref));current=analyze_index(pref,f,baseline['prefecture_ids'][pref])
            item={'prefecture_id':pref,'last_verified_page':n,'first':fi,'terminal_confirmed':False}
            report['tasks'].append(item)
            if not current['same_as_baseline'] or not current['pagination_link_present']:
                item['status']='first-page-changed';save();continue
            lu=page_url(pref,n);body,evidence=capture(pref+'-last',lu);ids=detail_ids(lu,body);item['last']=dict(evidence,ids=ids)
            if ids!=sorted(last):
                item['status']='last-page-changed';save();continue
            nu=page_url(pref,n+1);body,evidence=capture(pref+'-next',nu);ids=detail_ids(nu,body)
            item['next']=dict(evidence,ids=ids)
            # Record the evidence; even HTTP 200 with zero details could be an
            # error document, so never declare completion based on a count.
            item['status']='next-page-has-links' if ids else 'no-detail-links-review'
            save()
        report['complete']=True
    except Exception as e:
        report['errors'].append({'type':type(e).__name__,'message':str(e)});save();raise
    save();return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('queue','baseline','progress','output-dir'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    review(read(a.queue),read(a.baseline),read(a.progress),a.output_dir)
if __name__=='__main__':main()
