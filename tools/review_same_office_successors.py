"""Offline review of explicitly announced same-office design replacements.

An old office's cancellation must not be mistaken for the successor's
cancellation. Only specifically approved, independently linked pairs qualify.
"""
import re
from copy import deepcopy
from datetime import date
from collections import Counter
from stage_landscape import ROOT, facts, normalized, parse_date
from stage_retired import retired_fact, DATE
from review_exact_official_labels import require, name_key, address_key
from review_design_pairs import IMAGE, DAY, OLD_DESIGN_CHANGE
from verify_catalog import verify

def stage(catalog, baseline, progress, initial_report, records, pairs, as_of):
    out=deepcopy(catalog); prog=deepcopy(progress); rows=out['marks']
    published={m.get('source') for m in rows}
    holds={x['source']:x['reason'] for x in initial_report['pending_review']+progress['pending_review'] if x['source'] not in published}
    verified={ROOT+'detail.php?id='+str(i):str(pref) for pref,ids in baseline['prefecture_ids'].items() for i in ids}
    verified.update({ROOT+'detail.php?id='+str(i):str(pref) for pref,pages in progress['verified_pages'].items() for ids in pages.values() for i in ids})
    by_source={}; images=Counter()
    for rec in records:
        require(rec['source'] not in by_source,'Duplicate evidence')
        by_source[rec['source']]=rec
        images.update(i.lower() for i in set(rec.get('image_urls',[])))
    accepted=[]
    for successor, predecessor in pairs:
        s=ROOT+'detail.php?id='+str(successor); os=ROOT+'detail.php?id='+str(predecessor)
        require(holds.get(s)=='end-of-use or period requires review' and s not in published,'Not held successor')
        rec=by_source[s]; oldrec=by_source[os]
        require(rec['prefecture_ids']==oldrec['prefecture_ids']==[verified[s]]==[verified[os]],'Index mismatch')
        old=retired_fact(oldrec,as_of=as_of)
        oldrows=[m for m in rows if m.get('source')==os]
        require(len(oldrows)==1,'Missing published predecessor')
        prior=oldrows[0]
        require(all(prior.get(k)==old.get(k) for k in ('id','name','pref','address','status','abolished','end')) and prior['status']=='使用終了','Predecessor differs')
        name=normalized(rec['fields']['郵便局名'])
        require(name==old['name'],'Not the same office')
        note=normalized(rec['fields'].get('備考'))
        # Only the explicitly identified *old* design's sentence is removed
        # from a temporary copy. Any other end-of-use evidence still fails facts().
        announcement=re.compile(r'新規で使用する風景印のデザインを掲載します。|図案改正に伴い、新意匠の風景印を使用します。|('+DATE+')'+DAY+r'から新意匠の風景印を使用します。')
        cancel=re.compile(r'(?:図案改正に伴い、旧デザインの風景印\(現在使用している風景印\)|意匠の変更に伴い、現在使用している(?:旧意匠の)?風景印)は('+DATE+')'+DAY+r'(?:で|をもって)廃止します。')
        a=list(announcement.finditer(note)); b=list(cancel.finditer(note))
        # A month/day only in the old-design notice is not a full date.
        # Accept it only with an independently confirmed full retirement
        # date AND explicit next-day successor start. Do not infer a year
        # for any other partial date or repair a malformed year.
        partial=False
        if not b:
            short=re.compile(r'それに伴い、現在使用している風景印は(\d{1,2})月(\d{1,2})日'+DAY+r'で廃止します。')
            b=list(short.finditer(note)); partial=True
        require(len(a)==len(b)==1,'Explicit successor / predecessor wording missing')
        clean=deepcopy(rec);match=b[0];clean['fields']['備考']=note[:match.start()]+note[match.end():]
        new,_=facts(clean)
        require(new['name']==name and new['pref']==old['pref'] and new['start'] and not new['end'] and (not a[0].group(1) or new['start']==parse_date(a[0].group(1))),'Start or identity differs')
        require(address_key(new['address'])==address_key(old['address']),'Different office address')
        abolition=date.fromisoformat(old['abolished']); gap=(date.fromisoformat(new['start'])-abolition).days
        if partial:
            require(old['end']==old['abolished'] and gap==1 and (int(b[0].group(1)),int(b[0].group(2)))==(abolition.month,abolition.day),'Partial-date transition not corroborated')
        else:
            require(parse_date(b[0].group(1))==old['abolished'] and 1<=gap<=7,'Transition dates conflict')
        require(OLD_DESIGN_CHANGE.search(normalized(oldrec['fields'].get('備考'))),'Old page does not confirm design replacement')
        newdesc=normalized(rec['fields'].get('意匠図案説明'))
        olddesc=normalized(oldrec['fields'].get('意匠図案説明'))
        require(newdesc and newdesc!=olddesc,'Distinct design description not established')
        require(not re.search(r'再掲|休止|一時閉鎖|使用停止',note),'Uncertain announcement')
        for evidence in (rec,oldrec):
            imgs=evidence.get('image_urls',[])
            require(len(imgs)==1 and IMAGE.fullmatch(imgs[0]) and images[imgs[0].lower()]==1,'Nonunique design image')
        require(not any(m['id']==new['id'] or m.get('source')==s or (m['kind']=='風景印' and m['pref']==new['pref'] and m.get('source')!=os and (name_key(m['name'])==name_key(name) or address_key(m.get('address'))==address_key(new['address']))) for m in rows),'Possible duplicate')
        rows.append(dict(new,tags='',owned=False));published.add(s)
        accepted.append({'id':new['id'],'source':s,'predecessor_id':prior['id'],'predecessor_source':os,'start':new['start'],'predecessor_abolished':old['abolished'],'new_image':rec['image_urls'][0],'old_image':oldrec['image_urls'][0]})
    verify(catalog,out);require(rows[:len(catalog['marks'])]==catalog['marks'],'Existing records changed')
    resolved={a['source'] for a in accepted}
    prog['pending_review']=[x for x in prog['pending_review'] if x['source'] not in resolved]
    prog.setdefault('resolved_same_office_successors',[]).extend(accepted)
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
    print('Same-office successors staged:',len(r),'catalog:',len(c['marks']))
if __name__=='__main__':main()
