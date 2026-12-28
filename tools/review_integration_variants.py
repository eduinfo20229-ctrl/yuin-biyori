"""Review paired official 2012 integration variants with explicit year underline.

The two distinct postal mark variants are independently collected even when
office/address, date and artwork description coincide. No inference about the
current availability or retirement of either variant is made.
"""
from copy import deepcopy
from collections import Counter
import re
from stage_landscape import ROOT, facts, normalized
from review_exact_official_labels import require, name_key, address_key
from review_design_pairs import IMAGE
from verify_catalog import verify

def stage(catalog, baseline, progress, initial_report, records, pairs, as_of):
    out=deepcopy(catalog);prog=deepcopy(progress);rows=out['marks']
    pub={m.get('source') for m in rows}
    holds={x['source']:x['reason'] for x in initial_report['pending_review']+progress['pending_review'] if x['source'] not in pub}
    verified={ROOT+'detail.php?id='+str(i):str(pref) for pref,ids in baseline['prefecture_ids'].items() for i in ids}
    verified.update({ROOT+'detail.php?id='+str(i):str(pref) for pref,pages in progress['verified_pages'].items() for ids in pages.values() for i in ids})
    by_source={};images=Counter();office_sources={}
    for rec in records:
        s=rec['source'];require(s not in by_source,'Duplicate source');by_source[s]=rec
        images.update(i.lower() for i in set(rec.get('image_urls',[])))
        for pref in rec.get('prefecture_ids',[]):
            office_sources.setdefault((str(pref),name_key(rec.get('fields',{}).get('郵便局名'))),set()).add(s)
    accepted=[]
    for branch,local in pairs:
        ids=[ROOT+'detail.php?id='+str(i) for i in (branch,local)]
        require(len(set(ids))==2 and all(s not in pub and holds.get(s)=='office name and heading differ' for s in ids),'Not held pair')
        a,b=[by_source[s] for s in ids]
        x,y=[facts(rec,allow_named_variant=True)[0] for rec in (a,b)]
        common=re.fullmatch(r'(.+郵便局)\(旧(.+支店)\)',x['name'])
        require(common and y['name']==common.group(1)+'(旧'+common.group(1)+')','Official labels do not distinguish branch and office')
        require(x['name']!=y['name'] and x['start']==y['start']=='2012-10-01' and not x['end'] and not y['end'],'Incorrect integration dates')
        require(x['pref']==y['pref'] and address_key(x['address'])==address_key(y['address']),'Different official address')
        require(a['prefecture_ids']==b['prefecture_ids']==[verified[ids[0]]]==[verified[ids[1]]],'Index mismatch')
        for rec,label,underline in [(a,common.group(2),'なし'),(b,common.group(1),'あり')]:
            f=rec['fields'];note=normalized(f.get('備考'))
            # Require the exact positive distinguishing statement. Do not
            # infer a status or apply old last-use wording to the new marks.
            require(note.startswith('統合後の旧'+label+'分は年活字の下線'+underline+'です。') and not re.search(r'再掲|休止|一時閉鎖|使用停止|廃止',note),'Variant distinction is not explicit')
            img=rec.get('image_urls',[])
            require(len(img)==1 and IMAGE.fullmatch(img[0]) and images[img[0].lower()]==1,'Image not unique')
        desc=normalized(a['fields'].get('意匠図案説明'))
        require(desc and desc==normalized(b['fields'].get('意匠図案説明')),'Artwork description differs')
        require(office_sources[(verified[ids[0]],name_key(x['name']))]==set(ids),'Other official office versions')
        require(not any(m.get('source') in ids or m['id'] in (x['id'],y['id']) or (m.get('kind')=='風景印' and m.get('pref')==x['pref'] and (name_key(m['name'])==name_key(x['name']) or address_key(m.get('address'))==address_key(x['address']))) for m in rows),'Existing office or address')
        for row,rec,underline in [(x,a,'なし'),(y,b,'あり')]:
            rows.append(dict(row,tags='',owned=False));pub.add(row['source'])
            accepted.append({'id':row['id'],'source':row['source'],'name':row['name'],'year_underline':underline,'image_url':rec['image_urls'][0]})
    verify(catalog,out);require(rows[:len(catalog['marks'])]==catalog['marks'],'Existing records changed')
    prog['pending_review']=[h for h in prog['pending_review'] if h['source'] not in {a['source'] for a in accepted}]
    prog.setdefault('resolved_integration_variants',[]).extend(accepted);prog['published_total_if_deploy_succeeds']=len(rows)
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
    print('Integration variants staged:',len(r),'catalog:',len(c['marks']))
if __name__=='__main__':main()
