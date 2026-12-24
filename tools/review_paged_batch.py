"""Validate a completed landscape batch and stage (never publish) its catalog and progress.

The caller must verify the provenance and digest of the Actions artifact first.
Only the two existing conservative staging functions may add/update catalog facts.
"""
import argparse
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo
from stage_landscape import ROOT, DETAIL, PREFS, normalized, stage
from stage_retired import BANNER, stage_retired

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def detail_id(source):
    match=DETAIL.fullmatch(source)
    require(match is not None, 'unrecognized detail link')
    return int(match.group(1))

def review(catalog, first, progress, queue, pagination, links, records, summary, run, artifact):
    require(summary.get('mode')=='batch' and summary.get('complete') is True and summary.get('errors')==0, 'batch incomplete')
    require(summary.get('expected')==summary.get('success')==len(links)==len(records), 'record count mismatch')
    require(len(links)<=queue['max_details']<=240, 'detail limit exceeded')
    expected=[(str(t['prefecture_id']),t['page']) for t in queue['tasks']]
    actual=[(str(t['prefecture_id']),t['page']) for t in pagination['tasks']]
    require(actual==expected and 1<=len(expected)<=6 and len(set(expected))==len(expected), 'unexpected tasks')
    output=deepcopy(progress)
    pages=output['verified_pages']
    source_prefs={}
    total_new=0
    holds=[]
    for task in pagination['tasks']:
        pref=str(task['prefecture_id']);num=task['page']
        require(pref in first and type(num)==int and 2<=num<=50,'invalid task')
        known=pages.setdefault(pref,{})
        require(str(num) not in known,'page already recorded')
        require(all(str(n) in known for n in range(2,num)), 'missing prior pages')
        if task['status']!='collected':
            require(task['status'] in ('first-page-changed-or-no-pagination','empty-or-overlap-review','batch-limit'), 'unexpected page failure')
            holds.append({k:v for k,v in task.items() if k!='ids'})
            continue
        ids=task['ids']
        require(task['source']==ROOT+'item.php?pref_id='+pref+'&page='+str(num),'invalid pagination source')
        require(1<=len(ids)==task['count']<=40 and len(set(ids))==len(ids) and all(type(i)==int and i>0 for i in ids), 'invalid page identities')
        earlier=set(first[pref])
        for n in range(2,num): earlier.update(known[str(n)])
        require(not (set(ids)&earlier) and task['overlap']==0,'overlapping page')
        for i in ids: source_prefs.setdefault(ROOT+'detail.php?id='+str(i),set()).add(pref)
        known[str(num)]=sorted(ids)
        total_new+=task['new_details']
    require(total_new==len(links),'page detail count mismatch')
    for source,prefs in links.items():
        detail_id(source)
        require(source in source_prefs and set(map(str,prefs))==source_prefs[source],'source not verified in expected page')
    sources=[r.get('source') for r in records]
    require(len(set(sources))==len(sources) and set(sources)==set(links),'detail source mismatch')
    for record in records:
        require(record.get('prefecture_ids')==links[record['source']],'detail prefecture mismatch')
    retired,active=[],[]
    for record in records:
        target=retired if BANNER.match(normalized(record.get('fields',{}).get('備考'))) else active
        target.append(record)
    mid,a=stage_retired(catalog,retired)
    result,b=stage(mid,active)
    original={m['id']:m for m in catalog['marks']}
    candidate={m['id']:m for m in result['marks']}
    require(len(original)==len(catalog['marks']) and len(candidate)==len(result['marks']), 'duplicate catalog ID')
    require(set(original)<=set(candidate),'existing ID removed')
    require({k:v for k,v in catalog.items() if k!='marks'}=={k:v for k,v in result.items() if k!='marks'},'other catalog data changed')
    # Staging may enrich factual metadata; no personal or identity fields may change.
    allowed={'source','address','start','end','status','abolished'}
    for mid,old in original.items():
        new=candidate[mid]
        require({k:v for k,v in old.items() if k not in allowed}=={k:v for k,v in new.items() if k not in allowed},'existing record data changed')
    for mid in candidate.keys()-original.keys():
        new=candidate[mid]
        require(new['source'] in links and new.get('owned') is False and new['kind']=='風景印','unverified addition')
    counts={k:a['counts'][k]+b['counts'][k] for k in a['counts']}
    require(sum(counts.values())==len(records),'unaccounted detail')
    pending={r['source']:r for r in progress.get('pending_review',[])}
    for x in a['review']+b['review']: pending[x['source']]=x
    output['pending_review']=list(pending.values())
    output['date']=datetime.now(ZoneInfo('Asia/Tokyo')).date().isoformat()
    output['source_run']=run;output['artifact_id']=artifact
    output['counts']=counts;output['published_total_if_deploy_succeeds']=len(candidate)
    output.setdefault('batch_history',[]).append({'run':run,'artifact':artifact,'counts':counts,'tasks':pagination['tasks']})
    output.setdefault('held_pages',[]).extend(holds)
    return result,output,{'retired':a,'active':b,'counts':counts,'held_pages':holds}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('catalog','first-pages','progress','queue','raw','output-dir'): p.add_argument('--'+arg,type=Path,required=True)
    p.add_argument('--run',type=int,required=True);p.add_argument('--artifact',type=int,required=True)
    a=p.parse_args()
    require('public' not in a.output_dir.resolve().parts,'review outside public only')
    result,progress,report=review(read(a.catalog),read(a.first_pages)['prefecture_ids'],read(a.progress),read(a.queue),read(a.raw/'pagination.json'),read(a.raw/'index-links.json'),[json.loads(l) for l in (a.raw/'details.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()],read(a.raw/'summary.json'),a.run,a.artifact)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('candidate-feed.json',result),('progress.json',progress),('report.json',report)]:
        (a.output_dir/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print(report['counts'],'total',len(result['marks']),'pending',len(progress['pending_review']))
if __name__=='__main__':main()
