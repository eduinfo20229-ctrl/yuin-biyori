"""Stage explicitly reviewed exact official abbreviated office labels.

A missing 郵便局 suffix is not a reason to invent a name. Only a held official
index record with matching heading, address, independently parsed date and
unique design-image URL may be approved. No automatic alias or version merge.
"""
import argparse,json,re
from pathlib import Path
from copy import deepcopy
from collections import Counter
from stage_landscape import ROOT,DETAIL,facts,normalized,comparable
from stage_retired import BANNER,retired_fact
from review_initial_holds import initial_evidence
from review_named_variants import IMAGE
from verify_catalog import verify

def require(ok,msg):
    if not ok:raise ValueError(msg)

def name_key(name):
    n=normalized(name)
    n=re.sub(r'\([^)]*\)|【[^】]*】','',n)
    return comparable(re.sub(r'(?:簡易郵便局|簡易局|郵便局|支店)$','',n))

def address_key(address):
    s=comparable(address)
    s=re.sub(r'(?<=\d)(?:丁目|番地|番|の)(?=\d)','-',s)
    return re.sub(r'(?<=\d)号$','',s)

def stage(catalog,baseline,progress,initial_report,records,approvals,as_of):
    out=deepcopy(catalog);prog=deepcopy(progress);rows=out['marks']
    published={m.get('source') for m in rows}
    holds={x['source']:x['reason'] for x in initial_report['pending_review']+progress['pending_review'] if x['source'] not in published}
    verified={ROOT+'detail.php?id='+str(i):pref for pref,ids in baseline['prefecture_ids'].items() for i in ids}
    verified.update({ROOT+'detail.php?id='+str(i):pref for pref,pages in progress['verified_pages'].items() for ids in pages.values() for i in ids})
    by_source={};images=Counter()
    for rec in records:
        s=rec['source'];require(s not in by_source,'Duplicate source evidence')
        by_source[s]=rec
        for img in set(rec.get('image_urls',[])):images[img.lower()]+=1
    added=[];seen=set()
    for a in approvals:
        expected=a['row'];source=expected['source']
        require(source not in seen and holds.get(source)=='office name and heading differ','Approval is not a unique held label')
        seen.add(source)
        rec=by_source[source];name=normalized(rec['fields']['郵便局名'])
        require(rec.get('prefecture_ids')==[verified[source]] and
                name in [normalized(x) for x in rec['headings']],'Official index/heading mismatch')
        require(not name.endswith('郵便局') and name==expected['name'],'Not the exact abbreviated official label')
        note=normalized(rec['fields'].get('備考'))
        if BANNER.match(note):row=retired_fact(rec,allow_named_variant=True,as_of=as_of)
        else:
            row,_=facts(rec,allow_named_variant=True)
            require(row['start'] and not row['end'] and not re.search(r'休止|一時閉鎖|使用停止|再掲|廃止',note),'Uncertain use announcement')
        require(row==expected,'Approved factual fields differ')
        img=a['image_url'];require(rec.get('image_urls')==[img] and IMAGE.fullmatch(img) and images[img.lower()]==1,'Image identity not independently unique')
        key=name_key(row['name']);address=address_key(row['address'])
        require(key and address,'Invalid normalized identity')
        require(not any(m['id']==row['id'] or m.get('source')==source or
            (m['kind']=='風景印' and m.get('pref')==row['pref'] and
                (name_key(m['name'])==key or address_key(m.get('address'))==address)) for m in rows),
            'Possible existing office or design')
        rows.append(dict(row,tags='',owned=False));added.append(dict(id=row['id'],source=source,name=row['name'],image_url=img))
    verify(catalog,out);require(rows[:len(catalog['marks'])]==catalog['marks'],'Existing records changed')
    resolved={x['source'] for x in added}
    prog['pending_review']=[h for h in progress['pending_review'] if h['source'] not in resolved]
    prog.setdefault('resolved_exact_official_labels',[]).extend(added)
    prog['published_total_if_deploy_succeeds']=len(rows)
    return out,prog,added

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('catalog','baseline','progress','initial-review','initial-zip','retry-zip','initial-provenance','paged-details','approvals','output-dir'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--as-of',required=True);a=p.parse_args()
    require('public' not in a.output_dir.resolve().parts,'Stage outside public only')
    read=lambda f:json.loads(f.read_text(encoding='utf-8'))
    _,initial=initial_evidence(a.initial_zip,a.retry_zip,read(a.initial_provenance))
    paged=[json.loads(l) for l in a.paged_details.read_text().splitlines() if l.strip()]
    seen={r['source'] for r in paged}
    c,g,r=stage(read(a.catalog),read(a.baseline),read(a.progress),read(a.initial_review),paged+[x for x in initial if x['source'] not in seen],read(a.approvals),a.as_of)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('candidate-feed.json',c),('progress.json',g),('report.json',r)]:
        (a.output_dir/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Exact official labels staged:',len(r),'catalog:',len(c['marks']))
if __name__=='__main__':main()
