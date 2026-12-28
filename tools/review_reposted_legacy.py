"""Upgrade a verified single-office legacy index placeholder from an explicit repost.

Reposts are not new designs. Never add a second collection identity, and never
replace an existing detail-source or known date/address based on a repost.
"""
from copy import deepcopy
from collections import Counter
import re
from stage_landscape import ROOT, PREFS, facts, normalized
from review_exact_official_labels import require, name_key, address_key
from review_design_pairs import IMAGE
from verify_catalog import verify

REPOST='この風景印は意匠等の情報について再度掲載したものであり、新規に使用開始するものではありません。'
LEGACY=re.compile(re.escape(ROOT)+r'item\.php\?page=[1-9]\d*&pref_id=([1-9]\d*)')

def stage(catalog, baseline, progress, initial_report, records, approvals, as_of):
    out=deepcopy(catalog); prog=deepcopy(progress); rows=out['marks']
    published={m.get('source') for m in rows}
    holds={x['source']:x['reason'] for x in initial_report['pending_review']+progress['pending_review'] if x['source'] not in published}
    verified={ROOT+'detail.php?id='+str(i):str(pref) for pref,ids in baseline['prefecture_ids'].items() for i in ids}
    verified.update({ROOT+'detail.php?id='+str(i):str(pref) for pref,pages in progress['verified_pages'].items() for ids in pages.values() for i in ids})
    by_source={};images=Counter();offices=Counter()
    for rec in records:
        require(rec['source'] not in by_source,'Duplicate evidence')
        by_source[rec['source']]=rec
        images.update(i.lower() for i in set(rec.get('image_urls',[])))
        for pref in rec.get('prefecture_ids',[]):
            offices[(str(pref),name_key(rec.get('fields',{}).get('郵便局名')))]+=1
    accepted=[]
    for detail,legacy_id in approvals:
        source=ROOT+'detail.php?id='+str(detail)
        require(source not in published and holds.get(source)=='office name and heading differ','Not a held repost')
        rec=by_source[source];f=rec['fields'];label=normalized(f.get('郵便局名'))
        require(label.endswith('郵便局【再掲】') and label in [normalized(x) for x in rec.get('headings',[])] and normalized(f.get('備考'))==REPOST,'No exact official repost declaration')
        name=label.removesuffix('【再掲】')
        clean=deepcopy(rec);clean['fields']['郵便局名']=name;clean['headings']=[name]
        new,_=facts(clean)
        pref=verified[source]
        require(rec['prefecture_ids']==[pref] and new['pref']==PREFS[int(pref)-1] and new['start'] and new['start']<=as_of and not new['end'],'Inconsistent index/date')
        require(offices[(pref,name_key(name))]==1,'Other official designs for same office')
        imgs=rec.get('image_urls',[])
        require(len(imgs)==1 and IMAGE.fullmatch(imgs[0]) and images[imgs[0].lower()]==1,'Nonunique design image')
        matches=[m for m in rows if m.get('kind')=='風景印' and m.get('pref')==new['pref'] and (name_key(m['name'])==name_key(name) or address_key(m.get('address'))==address_key(new['address']))]
        require(len(matches)==1,'Ambiguous legacy identity')
        target=matches[0]
        prior=LEGACY.fullmatch(target.get('source',''))
        require(target['id']==legacy_id and target['name']==name and prior and prior.group(1)==pref,'Not the approved exact list placeholder')
        require(target.get('status')=='不明' and not any(target.get(k) for k in ('start','end','abolished','address','deadline','firstDeadline')),'Known version metadata on placeholder')
        require(not any(m['id']==new['id'] or m.get('source')==source for m in rows),'Existing detail identity')
        oldsource=target['source']
        target.update(source=source,address=new['address'],start=new['start'])
        published.add(source)
        accepted.append({'id':legacy_id,'source':source,'previous_source':oldsource,'start':new['start'],'address':new['address'],'image_url':imgs[0]})
    verify(catalog,out)
    require(len(rows)==len(catalog['marks']),'New collection identity unexpectedly added')
    prog['pending_review']=[x for x in prog['pending_review'] if x['source'] not in {a['source'] for a in accepted}]
    prog.setdefault('resolved_reposted_legacy',[]).extend(accepted)
    prog['published_total_if_deploy_succeeds']=len(rows)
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
    print('Reposted legacy records staged:',len(r),'catalog:',len(c['marks']))
if __name__=='__main__':main()
