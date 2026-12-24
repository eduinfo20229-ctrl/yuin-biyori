"""Stage a strictly mechanical address correction using archived official details."""
from collections import defaultdict
from copy import deepcopy
import argparse,json,re
from pathlib import Path
from stage_landscape import DETAIL,PREFS,normalized,comparable,strip_duplicate_prefecture

def review(catalog,records):
    result=deepcopy(catalog)
    by_source=defaultdict(list)
    for rec in records:by_source[rec.get('source')].append(rec)
    changes=[]
    for row in result['marks']:
        pref=row.get('pref','');address=row.get('address','');source=row.get('source','')
        if row.get('kind')!='風景印' or pref not in PREFS or not DETAIL.fullmatch(source): continue
        corrected=strip_duplicate_prefecture(address,pref)
        if corrected==address or corrected.startswith(pref+pref): continue
        matches=[]
        for rec in by_source[source]:
            f=rec.get('fields',{})
            if normalized(f.get('郵便局名'))!=normalized(row['name']) or set(rec.get('prefecture_ids',[]))!={str(PREFS.index(pref)+1)}: continue
            official=next((normalized(f[k]) for k in ('開設場所','郵便局住所','住所','所在地') if f.get(k)), '')
            official=re.sub(r'^〒?\s*\d{3}-\d{4}\s*','',official)
            if comparable(strip_duplicate_prefecture(official,pref))==comparable(corrected): matches.append(rec)
        if not matches: continue
        row['address']=corrected
        changes.append({'id':row['id'],'source':source})
    for old,new in zip(catalog['marks'],result['marks']):
        assert {k:v for k,v in old.items() if k!='address'}=={k:v for k,v in new.items() if k!='address'}
    return result,changes

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--catalog',type=Path,required=True);p.add_argument('--details',type=Path,nargs='+',required=True);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
    if 'public' in a.output_dir.resolve().parts:p.error('review outside public only')
    recs=(json.loads(l) for f in a.details for l in f.read_text(encoding='utf-8').splitlines() if l.strip())
    result,changes=review(json.loads(a.catalog.read_text()),recs)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('candidate-feed.json',result),('report.json',changes)]: (a.output_dir/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('corrected addresses:',len(changes))
