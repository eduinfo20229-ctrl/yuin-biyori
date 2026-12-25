"""Verify a completed first-page refresh and stage new records, never publish.

Only rebase first pages whose later pages have not yet been verified.
Preserve the original 2026-12-24 baseline separately. Never infer removal
or retirement from an index disappearance.
"""
from copy import deepcopy
from datetime import date
import argparse,json
from pathlib import Path
from stage_landscape import ROOT,normalized,facts
from stage_retired import BANNER,SCHEDULED_BANNER,retired_fact

def require(ok,msg):
    if not ok:raise ValueError(msg)

def stage_refresh(catalog,baseline,progress,manifest,links,records,summary,as_of):
    date.fromisoformat(as_of)
    require(progress.get('index_refresh_pending')==manifest.get('provenance'),'Index review provenance mismatch')
    require(manifest.get('complete') is True and manifest.get('review_only') is True and not manifest.get('errors'),'Index review not verified')
    require(summary.get('mode')=='refresh' and summary.get('complete') is True and summary.get('errors')==0,'Incomplete detail refresh')
    require(summary.get('success')==summary.get('expected')==len(links)==len(records),'Detail count mismatch')
    require(set(links)==set(manifest['provenance']['new_sources']),'Unapproved detail sources')
    result=deepcopy(catalog);rows=result['marks'];newbase=deepcopy(baseline);out=deepcopy(progress)
    expected={}
    for p in manifest['prefectures']:
        pref=p['prefecture_id']
        require(not progress['verified_pages'].get(pref),'Later pages already verified; do not rebase automatically')
        require(sorted(baseline['prefecture_ids'][pref])==sorted(p['baseline_ids']),'Baseline changed')
        require(p['pagination_link_present'] is True and len(p['ids'])==len(set(p['ids'])) and 1<=len(p['ids'])<=40,'Invalid first page')
        require(set(p['new_to_first_page'])==set(p['ids'])-set(p['baseline_ids']),'Fresh source set differs')
        for i in p['new_to_first_page']:
            source=ROOT+'detail.php?id='+str(i)
            require(source not in expected,'Duplicate source')
            expected[source]=[pref]
        newbase['prefecture_ids'][pref]=sorted(p['ids'])
    require(expected==links,'Source/prefecture mismatch')
    require(len({r['source'] for r in records})==len(records) and {r['source'] for r in records}==set(links),'Invalid detail identity')
    added=[]
    for r in records:
        s=r['source'];require(r.get('prefecture_ids')==links[s],'Prefecture mismatch')
        note=normalized(r['fields'].get('備考'))
        if BANNER.match(note) or SCHEDULED_BANNER.match(note):
            row=retired_fact(r,allow_scheduled=True,as_of=as_of)
        else:
            row,_=facts(r)
            if row['start']>as_of and '新規で使用する風景印のデザイン' in note:row['status']='使用予定'
        require(not any(m['id']==row['id'] or m.get('source')==s or (m.get('kind')=='風景印' and m.get('pref')==row['pref'] and normalized(m.get('name'))==row['name']) for m in rows),'Possible existing office version; hold for review')
        rows.append(dict(row,tags='',owned=False));added.append({'id':row['id'],'source':s,'status':row['status']})
    require(len({m['id'] for m in rows})==len(rows),'Duplicate catalog ID')
    old=out.pop('index_refresh_pending')
    out.setdefault('index_refresh_completed',[]).append({'provenance':old,'additions':added})
    out['published_total_if_deploy_succeeds']=len(rows)
    newbase['refreshed_on']=as_of;newbase['refresh_provenance']=old
    return result,newbase,out,added

def main():
    p=argparse.ArgumentParser();p.add_argument('--catalog',type=Path,required=True);p.add_argument('--baseline',type=Path,required=True);p.add_argument('--progress',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--raw',type=Path,required=True);p.add_argument('--as-of',required=True);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
    if 'public' in a.output_dir.resolve().parts:p.error('Review outside public only')
    def read(p):return json.loads(p.read_text(encoding='utf-8'))
    result,base,progress,report=stage_refresh(read(a.catalog),read(a.baseline),read(a.progress),read(a.manifest),read(a.raw/'index-links.json'),[json.loads(l) for l in (a.raw/'details.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()],read(a.raw/'summary.json'),a.as_of)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for n,d in [('candidate-feed.json',result),('current-first-pages.json',base),('progress.json',progress),('report.json',report)]: (a.output_dir/n).write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('Verified fresh sources',len(report),'total',len(result['marks']))
if __name__=='__main__':main()
