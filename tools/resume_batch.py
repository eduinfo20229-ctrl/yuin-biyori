"""Offline continuation of interrupted detail batches; never fetch or publish.

Verify all provenance and ZIP digests before use. Plans contain only missing
sources from the authenticated initial listing. Merge only when every original
source has a single reviewed record; retain partial artifacts on errors.
"""
import argparse
import json
from pathlib import Path
import re

DETAIL=re.compile(r'https://www\.post\.japanpost\.jp/enjoy/culture/stamp/fuke/detail\.php\?id=[1-9][0-9]*')
PREFS={str(i) for i in range(1,48)}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def read_artifact(folder, mode):
    links=load(folder/'index-links.json')
    summary=load(folder/'summary.json')
    records=[json.loads(l) for l in (folder/'details.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    errors=[json.loads(l) for l in (folder/'errors.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
    require(summary['mode']==mode and summary['expected']==len(links) and summary['success']==len(records) and summary['errors']==len(errors),'artifact count or mode mismatch')
    require(summary['complete']==(len(records)==len(links) and not errors),'completion mismatch')
    require(1<=len(links)<=(240 if mode=='batch' else 60),'detail limit')
    for source,prefs in links.items():
        require(DETAIL.fullmatch(source) and isinstance(prefs,list) and prefs and set(prefs)<=PREFS and len(prefs)==len(set(prefs)),'invalid original link')
    by_source={}
    for r in records:
        s=r['source']
        require(s in links and r['prefecture_ids']==links[s] and s not in by_source,'invalid detail identity')
        by_source[s]=r
    for e in errors:
        require(e['source'] in links and e['source'] not in by_source,'invalid error source')
    return links,by_source,summary

def combine(initial,resumes):
    links,records,summary=read_artifact(initial,'batch')
    require(not summary['complete'],'initial batch is complete')
    for folder in resumes:
        requested,received,_=read_artifact(folder,'resume')
        require(all(s in links and prefs==links[s] and s not in records for s,prefs in requested.items()),'resume requested outside original remaining sources')
        records.update(received)
    return links,records

def plan(initial,resumes,run,artifact,limit=60):
    require(type(limit)==int and 1<=limit<=60,'resume limit')
    links,records=combine(initial,resumes)
    missing=sorted(set(links)-set(records))
    require(missing,'no missing sources')
    return {'source_run':run,'artifact_id':artifact,'expected':len(links),'already_collected':sorted(records),'pending':{s:links[s] for s in missing[:limit]}}

def merged_artifact(initial,resumes,output):
    links,records=combine(initial,resumes)
    require(set(records)==set(links),'original batch still incomplete')
    require('public' not in output.resolve().parts,'review outside public only')
    output.mkdir(parents=True,exist_ok=True)
    (output/'index-links.json').write_text(json.dumps(links,ensure_ascii=False),encoding='utf-8')
    (output/'pagination.json').write_text((initial/'pagination.json').read_text(encoding='utf-8'),encoding='utf-8')
    (output/'details.jsonl').write_text(''.join(json.dumps(records[s],ensure_ascii=False)+'\n' for s in sorted(records)),encoding='utf-8')
    (output/'errors.jsonl').write_text('',encoding='utf-8')
    (output/'summary.json').write_text(json.dumps({'mode':'batch','expected':len(links),'success':len(records),'errors':0,'complete':True}),encoding='utf-8')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--initial',type=Path,required=True);p.add_argument('--resumes',type=Path,nargs='*',default=[])
    p.add_argument('--run',type=int);p.add_argument('--artifact',type=int);p.add_argument('--limit',type=int,default=60)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument('--plan',type=Path);g.add_argument('--merge',type=Path)
    a=p.parse_args()
    if a.plan:
        require(a.run and a.artifact and 'public' not in a.plan.resolve().parts,'invalid plan destination/provenance')
        result=plan(a.initial,a.resumes,a.run,a.artifact,a.limit)
        a.plan.parent.mkdir(parents=True,exist_ok=True)
        a.plan.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
        print(len(result['already_collected']),'retained;',len(result['pending']),'requested')
    else: merged_artifact(a.initial,a.resumes,a.merge)
if __name__=='__main__': main()
