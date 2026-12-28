"""Review exact new-imprint announcements whose notes concern an older imprint.

Only explicitly approved sentences may be removed from a temporary validation
copy. No predecessor record or retirement is inferred from this exception.
"""
from copy import deepcopy
from collections import Counter
import re
from stage_landscape import ROOT, INDEX, facts, normalized, parse_date
from stage_retired import DATE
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
        require(s not in pub and holds.get(s)=='end-of-use or period requires review','Not held notice')
        rec=by_source[s];f=rec['fields'];note=normalized(f.get('備考'));name=normalized(f['郵便局名'])
        # Three narrow forms of announcements, all positively identifying the
        # subject of the retired imprint as the old one, rather than this row.
        if item['type']=='design':
            a=re.compile(r'図案改正。\s*・?\s*('+DATE+')'+DAY+r'の窓口開始時間から使用します。')
            b=re.compile(r'現在使用している風景印は(\d{1,2}月\d{1,2}日)'+DAY+r'で使用を終了します。')
        else:
            old=item['old'];require(old!=name and old.endswith('郵便局'),'Invalid old label')
            q=lambda n:r'「?'+re.escape(n)+r'」?'
            if item['type']=='renamed':
                a=re.compile(r'('+DATE+')'+DAY+r'に'+q(old)+r'から'+q(name)+r'への局名(?:変更|改称)(?:及び住所移転)?に伴い、新意匠の風景印を使用します。')
                b=re.compile(r'意匠の変更に伴い、'+q(old)+r'として使用している風景印は('+DATE+')'+DAY+r'をもって廃止します。')
            elif item['type']=='label':
                a=re.compile(r'('+DATE+')'+DAY+r'に'+q(old)+r'から'+q(name)+r'への局名変更及び住所移転に伴い、局名表示を変更します\(デザインの変更はありません\)。')
                b=re.compile(r'局名の変更に伴い、'+q(old)+r'として使用している風景印は('+DATE+')'+DAY+r'をもって廃止します。')
            elif item['type']=='label_explicit':
                a=re.compile(r'局名の改称及び移転に伴い、風景印の局名表示を変更します。\(デザインの変更はありません。\)')
                b=re.compile(r'旧局名\('+re.escape(old)+r'\)の風景印は('+DATE+')'+DAY+r'をもって廃止します。')
            else:raise ValueError('Unsupported approval')
        aa=list(a.finditer(note));bb=list(b.finditer(note))
        require(len(aa)==len(bb)==1,'Exact successor/old notice absent')
        m=bb[0];clean=deepcopy(rec);clean['fields']['備考']=note[:m.start()]+note[m.end():]
        row,_=facts(clean)
        require(row['start'] and row['start']<=as_of and not row['end'],'Unconfirmed historical start')
        if aa[0].groups():require(parse_date(aa[0].group(1))==row['start'],'Start differs')
        if item['type']!='design':
            require(parse_date(bb[0].group(1))<row['start'],'Old date not earlier')
        else:
            require(not item.get('old'),'Do not invent old label')
        require(not re.search(r'再掲|休止|一時閉鎖|使用停止',note),'Uncertain announcement')
        pref=verified[s];require(rec['prefecture_ids']==[pref] and offices[(pref,name_key(name))]=={s},'Unverified or nonunique office')
        img=rec.get('image_urls',[])
        require(len(img)==1 and IMAGE.fullmatch(img[0]) and images[img[0].lower()]==1,'Nonunique image')
        same=[m for m in rows if m.get('kind')=='風景印' and m.get('pref')==row['pref'] and (name_key(m['name'])==name_key(name) or address_key(m.get('address'))==address_key(row['address']))]
        require(not any(m['id']==row['id'] or m.get('source')==s for m in rows),'Already published')
        if 'legacy_id' in item:
            require(len(same)==1,'Ambiguous legacy identity')
            target=same[0]; prior=INDEX.fullmatch(target.get('source',''))
            require(target['id']==item['legacy_id'] and prior and prior.group(1)==pref and target['name']==name and target['start']==row['start'] and not any(target.get(k) for k in ('end','abolished')) and target['status'] in ('不明','使用中'),'Legacy version differs')
            require(not target.get('address') or address_key(target['address'])==address_key(row['address']),'Legacy address differs')
            target['source']=s
            if not target.get('address'):target['address']=row['address']
            key=target['id']
        else:
            require(not same and normalized(f.get('意匠図案説明')),'Possible prior identity / missing design')
            rows.append(dict(row,tags='',owned=False));key=row['id']
        pub.add(s);accepted.append({'id':key,'source':s,'start':row['start'],'name':row['name'],'image_url':img[0],'notice_type':item['type'],'old_notice_sentence':bb[0].group(0),'legacy_updated':'legacy_id' in item})
    verify(catalog,out)
    prog['pending_review']=[x for x in prog['pending_review'] if x['source'] not in {a['source'] for a in accepted}]
    prog.setdefault('resolved_explicit_successor_notices',[]).extend(accepted);prog['published_total_if_deploy_succeeds']=len(rows)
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
    print('Explicit successor notices staged:',len(r),'catalog:',len(c['marks']))
if __name__=='__main__':main()
