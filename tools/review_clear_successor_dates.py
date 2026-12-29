"""Stage a uniquely identifiable new design with exact start evidence.

Older same-office records are preserved unchanged. The new page must identify
its own start date separately from old-design deadlines or retirement notices.
"""
from copy import deepcopy
from collections import Counter
import re
from datetime import date
from stage_landscape import ROOT, facts, normalized, parse_date, START_METADATA
from stage_retired import retired_fact, DATE
from review_exact_official_labels import require, name_key, address_key
from review_design_pairs import IMAGE, DAY
from verify_catalog import verify

def stage(catalog, baseline, progress, initial_report, records, approvals, as_of):
    out=deepcopy(catalog);prog=deepcopy(progress);rows=out['marks']
    pub={m.get('source') for m in rows}
    holds={x['source']:x['reason'] for x in initial_report['pending_review']+progress['pending_review'] if x['source'] not in pub}
    verified={ROOT+'detail.php?id='+str(i):str(pref) for pref,ids in baseline['prefecture_ids'].items() for i in ids}
    verified.update({ROOT+'detail.php?id='+str(i):str(pref) for pref,pages in progress['verified_pages'].items() for ids in pages.values() for i in ids})
    by_source={};images=Counter();offices={}
    for rec in records:
        s=rec['source'];require(s not in by_source,'Duplicate source');by_source[s]=rec
        images.update(i.lower() for i in set(rec.get('image_urls',[])))
        for pref in rec.get('prefecture_ids',[]):
            offices.setdefault((str(pref),name_key(rec.get('fields',{}).get('郵便局名'))),set()).add(s)
    accepted=[]
    for item in approvals:
        s=ROOT+'detail.php?id='+str(item['detail'])
        os=ROOT+'detail.php?id='+str(item['prior'])
        require(s not in pub and holds.get(s) in ('end-of-use or period requires review','official start field is not first-use date'),'Not held new design')
        rec=by_source[s];oldrec=by_source[os];f=rec['fields'];note=normalized(f.get('備考'))
        require(rec['prefecture_ids']==oldrec['prefecture_ids']==[verified[s]]==[verified[os]],'Index mismatch')
        kind=item['type']
        if kind=='paired_dates':
            # A joint mail-order sentence describes the start of the NEW
            # design and abolition of the OLD design, not metadata reuse.
            a=re.compile(r'更改に伴い、('+DATE+')'+DAY+r'より図案を改正します。')
            b=re.compile(r'窓口での押印開始は、('+DATE+')'+DAY+r'の郵便窓口開始時間です。')
            remove=re.compile(r'新意匠風景印で使用開始日\(('+DATE+')'+DAY+r'\)、旧意匠風景印で廃止日\(('+DATE+')'+DAY+r'\)')
            m=list(remove.finditer(note));aa=list(a.finditer(note));bb=list(b.finditer(note))
            require(len(m)==len(aa)==len(bb)==1,'Explicit paired-date wording absent')
            start=parse_date(m[0].group(1));old_date=parse_date(m[0].group(2))
            require(start==parse_date(aa[0].group(1))==parse_date(bb[0].group(1)),'New start dates differ')
            require(len(START_METADATA.findall(note))==1,'Multiple metadata signals')
        elif kind=='separate_new_start':
            # A distinct successor is explicitly stated on both pages. Only its
            # own repeated start is published. A one-day legacy abolition-date
            # discrepancy is recorded without changing that legacy record.
            start_line=re.compile(r'('+DATE+')'+DAY+r'から新意匠の風景印を使用します。')
            remove=re.compile(r'意匠の変更に伴い、現在使用している旧意匠の風景印は('+DATE+')'+DAY+r'をもって廃止します。')
            starts=list(start_line.finditer(note));m=list(remove.finditer(note))
            require(len(starts)==len(m)==1,'Exact new/old design notices absent')
            start=parse_date(f.get('使用開始日'));old_date=parse_date(m[0].group(1))
            repeated=re.compile(r'使用開始日の('+DATE+')'+DAY+r'.{0,24}の日付での押印')
            require(start and start==parse_date(starts[0].group(1)) and start in [parse_date(x) for x in repeated.findall(note)],'New start not independently repeated')
        else:
            require(kind in ('old_retired','old_different'),'Unsupported approval')
            require('新規で使用する風景印のデザインを掲載します。' in note,'No explicit new design')
            remove=re.compile(r'図案改正に伴い、旧デザインの風景印\(現在使用している風景印\)は('+DATE+')'+DAY+r'で廃止します。')
            m=list(remove.finditer(note));require(len(m)==1,'Exact old-design notice absent')
            old_date=parse_date(m[0].group(1));start=parse_date(f.get('使用開始日'))
            # New start also explicitly appears in the mail-order note.
            repeated=re.compile(r'(?:新意匠の)?使用開始日の('+DATE+')'+DAY+r'の日付')
            require(start and start in [parse_date(x) for x in repeated.findall(note)],'New start not independently stated')
        clean=deepcopy(rec);match=m[0];clean['fields']['備考']=note[:match.start()]+note[match.end():]
        new,_=facts(clean)
        require(start==new['start'] and start<=as_of and not new['end'] and 1<=(date.fromisoformat(start)-date.fromisoformat(old_date)).days<=7,'Start / old date differs')
        require(normalized(f.get('意匠図案説明')) and not re.search(r'再掲|休止|一時閉鎖|使用停止',note),'Uncertain announcement')
        prior=[x for x in rows if x.get('source')==os]
        require(len(prior)==1,'No unique existing prior record');prior=prior[0]
        if kind=='old_different':
            old,_=facts(oldrec)
            require(old['start'] and old['start']<start and normalized(oldrec['fields'].get('意匠図案説明')) and normalized(oldrec['fields'].get('意匠図案説明'))!=normalized(f['意匠図案説明']),'No distinct earlier design')
            require(prior['start']==old['start'],'Existing prior date differs')
        elif kind=='separate_new_start':
            old=retired_fact(oldrec,as_of=as_of)
            oldnote=normalized(oldrec['fields'].get('備考'))
            pair=re.compile(r'('+DATE+')'+DAY+r'からに?意匠図案を変更するため、現在使用 *している風景印は('+DATE+')'+DAY+r'をもって廃止します。')
            pairs=list(pair.finditer(oldnote))
            require(len(pairs)==1 and parse_date(pairs[0].group(1))==start and parse_date(pairs[0].group(2))==old_date,'Different or absent predecessor notice')
            require(old['abolished']==start and prior.get('abolished')==start and prior['status']=='使用終了' and not prior.get('end') and (date.fromisoformat(start)-date.fromisoformat(old_date)).days==1,'Older retirement discrepancy is not the exact adjacent-date case')
        else:
            old=retired_fact(oldrec,as_of=as_of)
            require(old['abolished']==old_date and prior.get('abolished')==old_date and prior['status']=='使用終了','Old retirement not confirmed')
        require(old['name']==new['name']==prior['name'] and old['pref']==new['pref']==prior['pref'] and address_key(old['address'])==address_key(new['address'])==address_key(prior['address']),'Office/address differs')
        img=rec.get('image_urls',[])
        require(len(img)==1 and IMAGE.fullmatch(img[0]) and images[img[0].lower()]==1,'New image not uniquely identified')
        if kind in ('old_different','separate_new_start'):
            oldimg=oldrec.get('image_urls',[])
            require(len(oldimg)==1 and IMAGE.fullmatch(oldimg[0]) and images[oldimg[0].lower()]==1,'Previous image not unique')
        # A missing image on an independently retired page is not proof of
        # identity. Never associate a new image with that old record.
        if kind=='old_retired':
            require(not oldrec.get('image_urls') and '旧意匠押印希望' in normalized(oldrec['fields'].get('備考')),'Prior page not explicit about old imprint')
        other=offices[(verified[s],name_key(new['name']))]-{s,os}
        require(other=={ROOT+'detail.php?id='+str(i) for i in item.get('other_held',[])},'Unreviewed other official version')
        for x in other:
            alt=by_source[x];altrow,unknown=facts(alt)
            require(x not in pub and x in holds and unknown and not altrow['start'] and normalized(alt['fields'].get('意匠図案説明'))!=normalized(f['意匠図案説明']) and address_key(altrow['address'])==address_key(new['address']),'Conflicting other official version')
        require(not any(x['id']==new['id'] or x.get('source')==s or (x.get('kind')=='風景印' and x.get('pref')==new['pref'] and x.get('source')!=os and (name_key(x['name'])==name_key(new['name']) or address_key(x.get('address'))==address_key(new['address']))) for x in rows),'Other existing identity')
        rows.append(dict(new,tags='',owned=False));pub.add(s)
        accepted.append({'id':new['id'],'source':s,'start':start,'prior_id':prior['id'],'prior_source':os,'prior_unchanged':True,'image_url':img[0],'type':kind})
        if kind=='separate_new_start':accepted[-1]['prior_date_discrepancy_held']={'announcement_date':old_date,'existing_abolished':prior['abolished']}
    verify(catalog,out);require(rows[:len(catalog['marks'])]==catalog['marks'],'Existing records changed')
    prog['pending_review']=[x for x in prog['pending_review'] if x['source'] not in {a['source'] for a in accepted}]
    prog.setdefault('resolved_clear_successor_dates',[]).extend(accepted);prog['published_total_if_deploy_succeeds']=len(rows)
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
    c,g,r=stage(read(a.catalog),read(a.baseline),read(a.progress),read(a.initial_review),paged+[x for x in initial if x['source'] not in seen],read(a.approvals)['approvals'],a.as_of)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('candidate-feed.json',c),('progress.json',g),('report.json',r)]:
        (a.output_dir/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Clear successor dates staged:',len(r),'catalog:',len(c['marks']))
if __name__=='__main__':main()
