"""Stage a reviewed first-page change after pagination has begun.

Retain old page identity evidence, recheck the shifted pages, and never infer
retirement from absence. All input artifacts must be authenticated separately.
"""
from copy import deepcopy
from datetime import date
import argparse,json,re
from pathlib import Path
from stage_landscape import ROOT,DETAIL,normalized,comparable,facts,parse_date
from stage_retired import retired_fact,DATE
from review_design_pairs import distinct_images

def require(ok,message):
    if not ok: raise ValueError(message)

def ids_ok(ids):
    return isinstance(ids,list) and 1<=len(ids)<=40 and len(set(ids))==len(ids) and all(type(i)==int and i>0 for i in ids)

def address_key(address):
    return re.sub(r'(?<=\d)丁目(?=\d)','-',comparable(address))

def first_deadline(note,start,as_of):
    # Specifically a deadline for obtaining the start-date impression, not a
    # claim about the final acceptance date or all mail-in applications.
    matches=re.findall(r'使用開始日の('+DATE+r')(?:\([月火水木金土日]\))?の日付で押印をご希望のお客さまは、('+DATE+r')(?:\([月火水木金土日]\))?までに必着',note)
    if len(matches)==1:
        a,b=map(parse_date,matches[0])
        if a==start and as_of<=b<start:return b
    return ''

def stage_drift(catalog,baseline,progress,manifest,links,records,summary,old_records,detail_artifact,as_of):
    date.fromisoformat(as_of)
    require(manifest.get('reconciliation_required') is True and manifest.get('review_only') is True and manifest.get('complete') is True and not manifest.get('errors'),'Unconfirmed drift')
    prov=manifest['provenance'];require(progress.get('index_refresh_pending')==prov,'Provenance mismatch')
    require(summary.get('mode')=='refresh' and summary.get('complete') is True and summary.get('errors')==0 and summary.get('success')==summary.get('expected')==len(links)==len(records),'Incomplete refresh')
    require(1<=len(links)<=10 and len(set(prov['new_sources']))==len(links) and set(links)==set(prov['new_sources']),'Unexpected fresh links')
    require(len(manifest['prefectures'])==1,'Reconcile one prefecture at a time')
    p=manifest['prefectures'][0];pref=p['prefecture_id'];old=baseline['prefecture_ids'][pref]
    require(p.get('source')==ROOT+'result_pre.php?pref_id='+pref and p.get('pagination_link_present') is True and ids_ok(old) and ids_ok(p['ids']) and sorted(p['baseline_ids'])==sorted(old),'First-page identity mismatch')
    require(set(p['new_to_first_page'])==set(p['ids'])-set(old) and set(p['removed_from_first_page'])==set(old)-set(p['ids']),'Index diff mismatch')
    require(links=={ROOT+'detail.php?id='+str(i):[pref] for i in p['new_to_first_page']},'Unexpected source/prefecture')
    pages=progress['verified_pages'].get(pref,{})
    require(pages and sorted(map(int,pages))==list(range(2,len(pages)+2)) and all(ids_ok(v) for v in pages.values()),'No valid earlier pages to reconcile')
    holds=[x for x in progress['held_pages'] if x['prefecture_id']==pref]
    require(holds and all(x['status']=='first-page-changed-or-no-pagination' for x in holds),'Missing drift hold')
    existing_sources={m.get('source') for m in catalog['marks']}; pending_sources={m['source'] for m in progress.get('pending_review',[])}
    require(set(links).isdisjoint(existing_sources|pending_sources),'New detail already handled')
    require(all(ROOT+'detail.php?id='+str(i) in existing_sources|pending_sources for pg in pages.values() for i in pg),'Prior page contains unaccounted records')
    require(len({r.get('source') for r in records})==len(records) and {r.get('source') for r in records}==set(links),'Record identity mismatch')
    result=deepcopy(catalog);out=deepcopy(progress);new_baseline=deepcopy(baseline);rows=result['marks'];accepted=[];pending=[]
    old_by_source={r['source']:r for r in old_records}
    require(len(old_by_source)==len(old_records),'Duplicate predecessor evidence')
    for r in records:
        source=r['source'];require(r.get('prefecture_ids')==links[source],'Record prefecture mismatch')
        try:
            row,_=facts(r)
            note=normalized(r['fields'].get('備考'))
            require('新規で使用する風景印のデザインを掲載します。' in note and row['start']>as_of and not row['end'],'Not an explicit future design')
            require(not any(m['id']==row['id'] or m.get('source')==source for m in rows),'Existing identity')
            office=[m for m in rows if m.get('kind')=='風景印' and m.get('pref')==row['pref'] and normalized(m.get('name'))==row['name']]
            pair={}
            if office:
                require(len(office)==1,'Ambiguous office versions')
                predecessor=office[0];prev=old_by_source.get(predecessor.get('source'))
                require(prev is not None,'Missing independently verified predecessor')
                prev_fact=retired_fact(prev,allow_scheduled=True,as_of=as_of)
                require(prev_fact['name']==row['name'] and prev_fact['pref']==row['pref'] and predecessor.get('abolished')==prev_fact['abolished'] and predecessor.get('end')==prev_fact['end'] and prev_fact['abolished']<row['start'],'Old version not explicitly ending before new version')
                require(address_key(prev_fact['address'])==address_key(row['address'])==address_key(predecessor['address']) and distinct_images(prev,r),'Office address or design evidence differs')
                require(normalized(prev['fields'].get('意匠図案説明')) and normalized(r['fields'].get('意匠図案説明')) and normalized(prev['fields']['意匠図案説明'])!=normalized(r['fields']['意匠図案説明']),'Design descriptions not distinct')
                pair={'predecessor_id':predecessor['id'],'predecessor_source':prev['source'],'abolished':prev_fact['abolished']}
            row['status']='使用予定'
            deadline=first_deadline(note,row['start'],as_of)
            if deadline:row['firstDeadline']=deadline
            rows.append(dict(row,tags='',owned=False))
            accepted.append({'id':row['id'],'source':source,'status':row['status'],'start':row['start'],**pair})
        except (KeyError,TypeError,ValueError) as e:
            pending.append({'source':source,'reason':str(e)})
    require(len(accepted)+len(pending)==len(records),'Unaccounted new records')
    out.setdefault('pending_review',[]).extend(pending)
    archive={'prefecture_id':pref,'baseline_ids':old,'verified_pages':pages,'held_pages':holds,'provenance':prov,'detail_artifact':detail_artifact,'reason':'Official first-page order changed; reverify pages without refetching known details.'}
    out.setdefault('archived_pagination',[]).append(deepcopy(archive))
    out['verified_pages'][pref]={}
    out['held_pages']=[x for x in out['held_pages'] if x['prefecture_id']!=pref]
    out.setdefault('resolved_held_pages',[]).extend([dict(x,resolution='rebase and reverify; not proof of completion') for x in holds])
    out.pop('index_refresh_pending');out.pop('next_batch_after_refresh',None)
    out.setdefault('index_refresh_completed',[]).append({'provenance':prov,'detail_artifact':detail_artifact,'additions':accepted,'pending':pending,'reverify_pages':True})
    out['published_total_if_deploy_succeeds']=len(rows)
    new_baseline['prefecture_ids'][pref]=sorted(p['ids']);new_baseline['refreshed_on']=as_of;new_baseline['refresh_provenance']=prov
    require(rows[:len(catalog['marks'])]==catalog['marks'] and len({m['id'] for m in rows})==len(rows),'Catalog identity changed')
    return result,new_baseline,out,{'added':accepted,'pending':pending,'archived':archive}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('catalog','baseline','progress','manifest','raw','old-details','detail-artifact','output-dir'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--as-of',required=True);a=p.parse_args()
    require('public' not in a.output_dir.resolve().parts,'Stage outside public only')
    read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    records=lambda p:[json.loads(l) for l in p.read_text(encoding='utf-8').splitlines() if l.strip()]
    c,b,g,r=stage_drift(read(a.catalog),read(a.baseline),read(a.progress),read(a.manifest),read(a.raw/'index-links.json'),records(a.raw/'details.jsonl'),read(a.raw/'summary.json'),records(a.old_details),read(a.detail_artifact),a.as_of)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for n,v in [('candidate-feed.json',c),('current-first-pages.json',b),('progress.json',g),('report.json',r)]:
        (a.output_dir/n).write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Added',len(r['added']),'pending',len(r['pending']),'total',len(c['marks']))
if __name__=='__main__':main()
