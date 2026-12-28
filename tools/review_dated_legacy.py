"""Reconcile held official details with exact dated legacy list placeholders.

No new identities or destructive edits. A confirmed abolition is distinct from
an existing list date: keep the existing date, fill the abolition independently.
"""
from copy import deepcopy
from collections import Counter
import re
from stage_landscape import ROOT, INDEX, facts, normalized
from stage_retired import BANNER, retired_fact, DATE
from review_exact_official_labels import require, name_key, address_key
from review_design_pairs import IMAGE, DAY
from verify_catalog import verify

def fact(rec,as_of):
    note=normalized(rec['fields'].get('備考'))
    if BANNER.match(note):
        return retired_fact(rec,allow_named_variant=True,as_of=as_of)
    require(not re.search(r'再掲|休止|一時閉鎖|使用停止',note),'Uncertain announcement')
    return facts(rec,allow_named_variant=True)[0]

def stage(catalog, baseline, progress, initial_report, records, pairs, as_of):
    out=deepcopy(catalog);prog=deepcopy(progress);rows=out['marks']
    published={m.get('source') for m in rows}
    holds={x['source']:x['reason'] for x in initial_report['pending_review']+progress['pending_review'] if x['source'] not in published}
    verified={ROOT+'detail.php?id='+str(i):str(pref) for pref,ids in baseline['prefecture_ids'].items() for i in ids}
    verified.update({ROOT+'detail.php?id='+str(i):str(pref) for pref,pages in progress['verified_pages'].items() for ids in pages.values() for i in ids})
    by_source={};images=Counter();offices={}
    for rec in records:
        require(rec['source'] not in by_source,'Duplicate official evidence')
        by_source[rec['source']]=rec
        images.update(i.lower() for i in set(rec.get('image_urls',[])))
        for pref in rec.get('prefecture_ids',[]):
            offices.setdefault((str(pref),name_key(rec.get('fields',{}).get('郵便局名'))),[]).append(rec)
    accepted=[]
    for detail,legacy_id in pairs:
        s=ROOT+'detail.php?id='+str(detail)
        require(s not in published and holds.get(s) in ('possible same-office version','possible duplicate or unconfirmed office version','office name and heading differ'),'Not held dated detail')
        rec=by_source[s];row=fact(rec,as_of);pref=verified[s]
        require(rec['prefecture_ids']==[pref],'Index mismatch')
        retired=bool(row.get('abolished'))
        date=row['abolished'] if retired else row['start']
        require(date and date<=as_of,'Missing historical date')
        require(not retired or not row['end'] or row['end']==date,'Last-use and abolition differ')
        if retired:
            note=normalized(rec['fields'].get('備考'))
            # Explicit dated statements of use ending must not conflict with
            # the banner. Leave other wording to separate review.
            from stage_landscape import parse_date
            for m in re.finditer(r'('+DATE+')'+DAY+r'をもって使用を廃止します',note):
                require(parse_date(m.group(1))==date,'Conflicting use-ending date')
        imgs=rec.get('image_urls',[])
        require(len(imgs)==1 and IMAGE.fullmatch(imgs[0]) and images[imgs[0].lower()]==1,'Nonunique or absent image')
        office=offices[(pref,name_key(row['name']))]
        for other in office:
            if other['source']==s: continue
            require(other['prefecture_ids']==[pref] and other['source'] in verified,'Other office evidence not verified')
            o=fact(other,as_of)
            require(o['name']==row['name'],'Other official label variant')
            # Only clearly nonoverlapping historical versions can coexist.
            if retired:
                require((o.get('abolished') and o['abolished']!=date) or (o['start'] and o['start']>date),'Ambiguous retirement identity')
            else:
                require(o.get('abolished') and o['abolished']<date or (o['start'] and o['start']!=date),'Ambiguous start identity')
        same=[m for m in rows if m.get('kind')=='風景印' and m.get('pref')==row['pref'] and name_key(m['name'])==name_key(row['name'])]
        matches=[m for m in same if normalized(m['name'])==row['name'] and (m.get('end')==date and m.get('status')=='使用終了' if retired else m.get('start')==date and not m.get('end') and not m.get('abolished') and m.get('status') in ('不明','使用中'))]
        require(len(matches)==1 and matches[0]['id']==legacy_id,'No unique dated placeholder')
        target=matches[0];source=INDEX.fullmatch(target.get('source',''))
        require(source and source.group(1)==pref,'Not an exact legacy list source')
        require(not any(m['id']==row['id'] or m.get('source')==s for m in rows),'Detail identity exists')
        for m in same:
            if m is target: continue
            if retired:
                require((m.get('end') and m['end']!=date) or (m.get('start') and m['start']>date),'Other legacy retirement ambiguity')
            else:
                require((m.get('end') and m['end']<date) or (m.get('start') and m['start']!=date),'Other legacy start ambiguity')
        require(not target.get('address') or address_key(target['address'])==address_key(row['address']),'Existing address differs')
        for key in ('start','end','abolished'):
            if row.get(key) and target.get(key):require(row[key]==target[key],'Existing date differs')
        before=target['source'];patch={'source':s}
        for key in ('start','address','abolished','end'):
            if row.get(key) and not target.get(key):patch[key]=row[key]
        target.update(patch);published.add(s)
        accepted.append({'id':legacy_id,'source':s,'previous_source':before,'matched_date':date,'fields':patch,'image_url':imgs[0]})
    verify(catalog,out);require(len(rows)==len(catalog['marks']),'Unexpected new identity')
    prog['pending_review']=[x for x in prog['pending_review'] if x['source'] not in {a['source'] for a in accepted}]
    prog.setdefault('resolved_dated_legacy',[]).extend(accepted);prog['published_total_if_deploy_succeeds']=len(rows)
    return out,prog,accepted
def main():
    import argparse,json
    from pathlib import Path
    from review_initial_holds import initial_evidence
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('catalog','baseline','progress','initial-review','initial-zip','retry-zip','initial-provenance','paged-details','approvals','output-dir'):
        p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--as-of',required=True);a=p.parse_args()
    require('public' not in a.output_dir.resolve().parts,'Stage outside public only')
    read=lambda f:json.loads(f.read_text(encoding='utf-8'))
    _,initial=initial_evidence(a.initial_zip,a.retry_zip,read(a.initial_provenance))
    paged=[json.loads(l) for l in a.paged_details.read_text().splitlines() if l.strip()]
    seen={r['source'] for r in paged}
    c,g,r=stage(read(a.catalog),read(a.baseline),read(a.progress),read(a.initial_review),paged+[x for x in initial if x['source'] not in seen],read(a.approvals)['pairs'],a.as_of)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('candidate-feed.json',c),('progress.json',g),('report.json',r)]:
        (a.output_dir/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Dated legacy details staged:',len(r),'catalog:',len(c['marks']))
if __name__=='__main__':main()
