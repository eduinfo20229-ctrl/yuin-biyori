"""Low-load official index snapshot for review only; never publishes catalog rows.

Use for first-page drift checks and small-postmark announcements. Disappearance
from an index is not proof of retirement. All fresh facts need detail review.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser

HOST='https://www.post.japanpost.jp'
ROOT=HOST+'/enjoy/culture/stamp/'
ROBOTS=HOST+'/robots.txt'
SMALL=ROOT+'small/index.php'
AGENT='YuinBiyori'
PREFS={str(i) for i in range(1,48)}
DETAIL=re.compile(re.escape(ROOT)+r'fuke/detail\.php\?id=([1-9][0-9]*)$')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise PermissionError('Unexpected redirect; stop for review')

def index_url(pref):
    if pref not in PREFS: raise ValueError('Invalid prefecture')
    return ROOT+'fuke/result_pre.php?pref_id='+pref

def allowed_url(url):
    return url in (ROBOTS,SMALL) or any(url==index_url(p) for p in PREFS)

def read_page(url, *, include_detail=False):
    if not (allowed_url(url) or (include_detail and DETAIL.fullmatch(url))): raise PermissionError('Unexpected request URL')
    opener=build_opener(NoRedirect())
    req=Request(url,headers={'User-Agent':AGENT})
    with opener.open(req,timeout=30) as r:
        if r.geturl()!=url: raise PermissionError('Unexpected redirect')
        raw=r.read(3000001)
        if len(raw)>3000000: raise ValueError('Oversized reply')
        charset=r.headers.get_content_charset()
        meta=re.search(br'charset\s*=\s*["\']?([a-zA-Z0-9_-]+)',raw[:8192],re.I)
        if not charset and meta: charset=meta.group(1).decode('ascii')
        for enc in dict.fromkeys([charset,'utf-8','cp932']):
            if not enc: continue
            try:return raw.decode(enc)
            except (UnicodeError,LookupError):pass
        raise ValueError('Unrecognized encoding')

class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.links=set()
    def handle_starttag(self,t,a):
        if t=='a' and dict(a).get('href'):self.links.add(dict(a)['href'])

def analyze_index(pref,html,baseline):
    url=index_url(pref)
    p=Links();p.feed(html)
    links={urljoin(url,x) for x in p.links}
    ids={int(m.group(1)) for u in links if (m:=DETAIL.fullmatch(u))}
    if not 1<=len(ids)<=40: raise ValueError('Unexpected first-page structure; stop')
    paginated=ROOT+'fuke/item.php?pref_id='+pref+'&page=1' in links
    old=set(baseline)
    if not old or not all(type(x)==int and x>0 for x in old):raise ValueError('Invalid baseline')
    return {'prefecture_id':pref,'source':url,'ids':sorted(ids),'baseline_ids':sorted(old),
            'new_to_first_page':sorted(ids-old),'removed_from_first_page':sorted(old-ids),
            'pagination_link_present':paginated,'same_as_baseline':ids==old,
            'review_only':True}

def review(queue,baseline,output,get=read_page,sleep=time.sleep):
    prefs=queue.get('prefecture_ids')
    if not isinstance(prefs,list) or not 1<=len(prefs)<=6 or any(p not in PREFS for p in prefs) or len(set(prefs))!=len(prefs):
        raise ValueError('Review requires 1–6 distinct prefectures')
    small=queue.get('include_small')
    if type(small)!=bool: raise ValueError('include_small must be boolean')
    if 'public' in output.resolve().parts:raise ValueError('Review outside public only')
    output.mkdir(parents=True,exist_ok=True)
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'review_only':True,'complete':False,'prefectures':[],'small':None,'errors':[]}
    def save():
        (output/'index-review.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    try:
        raw_robots=get(ROBOTS)
        if not re.search(r'^\s*User-agent\s*:',raw_robots,re.I|re.M):
            raise PermissionError('Unrecognized robots.txt; stop')
        robots=RobotFileParser();robots.parse(raw_robots.splitlines())
        rate=robots.request_rate(AGENT)
        delay=max(8,robots.crawl_delay(AGENT) or 0,rate.seconds/rate.requests if rate and rate.requests else 0)
        report['minimum_delay_seconds']=delay
        def fetch(url):
            if not allowed_url(url) or not robots.can_fetch(AGENT,url):raise PermissionError('robots restriction')
            sleep(delay);return get(url)
        for pref in prefs:
            url=index_url(pref)
            html=fetch(url)
            r=analyze_index(pref,html,baseline[pref])
            r['html_sha256']=sha256(html.encode()).hexdigest()
            (output/f'pref-{pref}.html').write_text(html,encoding='utf-8')
            report['prefectures'].append(r);save()
        if small:
            html=fetch(SMALL)
            # Capture only the public index for subsequent factual review;
            # no small-mark details or guessed dates are automatically added.
            if '小型印' not in html:raise ValueError('Unexpected small-mark index')
            (output/'small-index.html').write_text(html,encoding='utf-8')
            report['small']={'source':SMALL,'html_sha256':sha256(html.encode()).hexdigest(),'review_only':True}
        report['complete']=True
    except Exception as exc:
        report['errors'].append({'type':type(exc).__name__,'message':str(exc)})
        save();raise
    save();return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--queue',type=Path,required=True);p.add_argument('--baseline',type=Path,required=True);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
    result=review(json.loads(a.queue.read_text(encoding='utf-8')),json.loads(a.baseline.read_text(encoding='utf-8'))['prefecture_ids'],a.output_dir)
    print('Review complete:',len(result['prefectures']),'prefectures; small index:',bool(result['small']))
if __name__=='__main__':main()
