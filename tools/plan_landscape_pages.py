"""Plan the next bounded review batch from verified page identities only.

A short page is a likely terminal candidate, not proof of nationwide
completion. Held pages and unfinished refreshes require separate review;
never skip gaps or refetch successfully verified pages.
"""
import argparse,json
from pathlib import Path
from review_terminal_pages import terminal_eligible

PREFS={str(i) for i in range(1,48)}
PAGE_SIZE=40
MAX_PAGES=4

def require(ok,msg):
    if not ok:raise ValueError(msg)

def valid_ids(ids):
    return isinstance(ids,list) and 1<=len(ids)<=PAGE_SIZE and all(type(x)==int and x>0 for x in ids) and len(set(ids))==len(ids)

def plan(baseline,progress,max_pages=3):
    require(type(max_pages)==int and 1<=max_pages<=MAX_PAGES,'Invalid page limit')
    require(not any(progress.get(k) for k in ('blocked_batch','index_review_pending','index_refresh_pending')),'Finish interrupted review first')
    first=baseline['prefecture_ids'];verified=progress['verified_pages']
    require(set(first)==PREFS and set(verified)<=PREFS,'Incomplete or invalid prefecture baseline')
    held={str(p['prefecture_id']) for p in progress.get('held_pages',[])}
    candidates=[];short=[];blocked=[];confirmed=[];held_terminal=[]
    for pref in sorted(PREFS,key=int):
        require(valid_ids(first[pref]),'Invalid first-page identities')
        pages=verified.get(pref,{})
        require(isinstance(pages,dict),'Invalid page map')
        nums=sorted(int(n) for n in pages)
        require(nums==list(range(2,len(nums)+2)) and all(str(n) in pages for n in nums),'Gap or invalid page number')
        seen=set(first[pref]);last=first[pref]
        for n in nums:
            ids=pages[str(n)]
            require(valid_ids(ids) and not seen.intersection(ids),'Invalid or overlapping verified page')
            seen.update(ids);last=ids
        next_page=len(nums)+2
        evidence=progress.get('confirmed_terminal_pages',{}).get(pref,{})
        if pref in held:
            blocked.append({'prefecture_id':pref,'page':next_page,'reason':'held page requires review'})
            if terminal_eligible(progress,pref,next_page-1):
                held_terminal.append({'prefecture_id':pref,'last_verified_page':next_page-1,'count':len(last),'terminal_not_confirmed':True})
        elif evidence.get('last_verified_page')==next_page-1 and evidence.get('first_ids')==sorted(first[pref]) and evidence.get('last_ids')==sorted(last) and evidence.get('next_page')==next_page and evidence.get('provenance'):
            confirmed.append({'prefecture_id':pref,'last_verified_page':next_page-1,'count':len(last),'confirmed_at':evidence.get('confirmed_at')})
        elif len(last)<PAGE_SIZE:
            short.append({'prefecture_id':pref,'last_verified_page':next_page-1,'count':len(last),'terminal_not_confirmed':True})
        elif next_page>50:
            blocked.append({'prefecture_id':pref,'page':next_page,'reason':'existing workflow page limit; review required'})
        else:candidates.append((next_page,int(pref)))
    candidates.sort()
    tasks=[{'prefecture_id':str(pref),'page':page} for page,pref in candidates[:max_pages]]
    return {'tasks':tasks,'max_details':PAGE_SIZE*max_pages},{'short_page_candidates':short,'held_terminal_candidates':held_terminal,'confirmed_terminal_pages':confirmed,'held_or_limited':blocked,'eligible_next_pages':len(candidates),'nationwide_complete':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--baseline',required=True,type=Path);p.add_argument('--progress',required=True,type=Path);p.add_argument('--max-pages',type=int,default=3);p.add_argument('--output-dir',required=True,type=Path);a=p.parse_args()
    require('public' not in a.output_dir.resolve().parts,'Review outside public only')
    read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    queue,report=plan(read(a.baseline),read(a.progress),a.max_pages)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    (a.output_dir/'queue.json').write_text(json.dumps(queue,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (a.output_dir/'plan-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Planned',len(queue['tasks']),'pages;',len(report['short_page_candidates']),'short-page candidates; remaining eligible',report['eligible_next_pages'])
if __name__=='__main__':main()
