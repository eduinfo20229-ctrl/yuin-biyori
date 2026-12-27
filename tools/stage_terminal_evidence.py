"""Authenticate a bounded official index terminal review after artifact verification.

The user-facing catalog is never altered here. The exact official empty
stampBlock template, with unchanged first and last pages, is evidence of the
end of the currently available list, not proof of all historical postmarks.
"""
import argparse,json,re
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from review_index_changes import analyze_index,index_url
from review_terminal_pages import detail_ids,page_url,terminal_eligible

EMPTY_BLOCK=re.compile(r'\s*<div class="stampBlock">\s*</div><!-- \.stampBlock -->\s*\Z')

def require(ok,message):
    if not ok:raise ValueError(message)

def stage(baseline,progress,queue,report,raw,provenance):
    require(report.get('review_only') is True and report.get('complete') is True and not report.get('errors'),'Incomplete terminal review')
    keys=lambda tasks:[(x['prefecture_id'],x['last_verified_page']) for x in tasks]
    require(keys(queue['tasks'])==keys(report['tasks']) and 1<=len(queue['tasks'])<=2,'Unexpected review tasks')
    result=deepcopy(progress);confirmed=result.setdefault('confirmed_terminal_pages',{});out=[]
    def read(pref,label,meta,url):
        data=(raw/f'{pref}-{label}.html').read_bytes()
        require(meta['source']==url and meta['sha256']==sha256(data).hexdigest() and meta['bytes']==len(data),'Evidence integrity mismatch')
        return data.decode('utf-8')
    for t in report['tasks']:
        pref=t['prefecture_id'];n=t['last_verified_page']
        require(terminal_eligible(progress,pref,n),'Invalid last-page evidence')
        pages=progress['verified_pages'][pref];first=baseline['prefecture_ids'][pref]
        fi=t['first'];html=read(pref,'first',fi,index_url(pref));a=analyze_index(pref,html,first)
        if not a['same_as_baseline'] or not a['pagination_link_present']:
            require(t['status']=='first-page-changed','Inconsistent first-page review')
            out.append(dict(prefecture_id=pref,status=t['status']));continue
        last=t['last'];url=page_url(pref,n);html=read(pref,'last',last,url);ids=detail_ids(url,html)
        require(ids==last['ids'],'Last IDs differ from captured report')
        if ids!=sorted(pages[str(n)]):
            require(t['status']=='last-page-changed','Inconsistent last-page review')
            out.append(dict(prefecture_id=pref,status=t['status']));continue
        nxt=t['next'];url=page_url(pref,n+1);html=read(pref,'next',nxt,url);ids2=detail_ids(url,html)
        require(ids2==nxt['ids'],'Next IDs differ from captured report')
        if ids2 or not EMPTY_BLOCK.fullmatch(html):
            out.append(dict(prefecture_id=pref,status='further-review-required',next_ids=ids2));continue
        require(t['status']=='no-detail-links-review','Unexpected status')
        record={'prefecture_id':pref,'last_verified_page':n,'first_ids':sorted(first),'last_ids':ids,'next_page':n+1,'confirmed_at':report['checked_at'],'evidence':'matching first and last IDs; HTTP 200 exact empty stampBlock template','provenance':provenance,'html_sha256':{k:t[k]['sha256'] for k in ('first','last','next')}}
        confirmed[pref]=record
        matching=[p for p in result.get('held_pages',[]) if p['prefecture_id']==pref]
        if matching:
            result['held_pages']=[p for p in result['held_pages'] if p['prefecture_id']!=pref]
            result.setdefault('resolved_held_pages',[]).append(dict(matching[0],resolution='terminal-confirmed',provenance=provenance))
        out.append(dict(prefecture_id=pref,status='terminal-confirmed'))
    result.setdefault('terminal_review_history',[]).append({'provenance':provenance,'results':out,'checked_at':report['checked_at']})
    result.pop('next_terminal_review',None)
    return result,out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('baseline','progress','queue','raw','provenance','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();require('public' not in a.output.resolve().parts,'Review outside public only')
    read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    d,r=stage(read(a.baseline),read(a.progress),read(a.queue),read(a.raw/'terminal-review.json'),a.raw,read(a.provenance))
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(r)
if __name__=='__main__':main()
