"""Review official historical office names/branches without guessing aliases.

Only previously verified page records that were held for name validation are
eligible. Preserve the exact official heading, require independent date/address
facts, and quarantine ambiguous aliases or records without explicit evidence.
"""
import argparse, json, re
from collections import Counter
from copy import deepcopy
from pathlib import Path
from stage_landscape import ROOT, DETAIL, normalized, comparable, facts
from stage_retired import BANNER, retired_fact

ALIAS=re.compile(r'(.+郵便局)\s*\(旧.+(?:支店|郵便局)\)')
BRANCH=re.compile(r'.+郵便局.*分室|.+支店')
CHANGE=re.compile(r'会社統合|局名(?:表示|表記|名称)?変更|名称変更|局称変更|局名改称|デザイン変更')
IMAGE=re.compile(r'https://www\.post\.japanpost\.jp/kitte_hagaki/stamp/preview/img/fuke/[^/?#]+\.(?:jpg|jpeg|png)',re.I)

def stage_named(catalog,progress,records):
    result=deepcopy(catalog);new_progress=deepcopy(progress)
    rows=result['marks'];by_source={};duplicate=set()
    for r in records:
        s=r.get('source')
        if s in by_source: duplicate.add(s)
        by_source[s]=r
    verified={ROOT+'detail.php?id='+str(i):str(pref) for pref,pages in progress['verified_pages'].items() for ids in pages.values() for i in ids}
    candidates=[]
    for held in progress['pending_review']:
        s=held['source']
        if held['reason']!='office name and heading differ' or s not in verified or s in duplicate or s not in by_source:continue
        try:
            rec=by_source[s]; f=rec['fields'];name=normalized(f.get('郵便局名'));alias=ALIAS.fullmatch(name)
            if rec.get('prefecture_ids')!=[verified[s]] or not name or name not in [normalized(x) for x in rec.get('headings',[])]:continue
            if not alias and not BRANCH.fullmatch(name):continue
            note=normalized(f.get('備考')); desc=normalized(f.get('意匠図案説明'))
            if BANNER.match(note): row=retired_fact(rec,allow_named_variant=True)
            else:
                if not CHANGE.search(note+' '+desc):continue
                row,_=facts(rec,allow_named_variant=True)
                if not row['start']:continue
            if not (len(rec.get('image_urls',[]))==1 and IMAGE.fullmatch(rec['image_urls'][0])):continue
            base=comparable(alias.group(1) if alias else name)
            candidates.append((row,base,bool(alias)))
        except (KeyError,ValueError,TypeError):continue
    groups=Counter((row['pref'],base) for row,base,_ in candidates)
    additions=[]
    for row,base,alias in candidates:
        if groups[(row['pref'],base)]!=1:continue
        if any(m.get('source')==row['source'] or m['id']==row['id'] for m in rows):continue
        existing=False
        for m in rows:
            if m.get('kind')!='風景印' or m.get('pref')!=row['pref']:continue
            mn=normalized(m.get('name'));ma=ALIAS.fullmatch(mn)
            if comparable(mn)==comparable(row['name']) or (alias and comparable(ma.group(1) if ma else mn)==base):
                existing=True;break
        if existing:continue
        rows.append(dict(row,tags='',owned=False))
        additions.append({'id':row['id'],'source':row['source'],'name':row['name']})
    resolved={a['source'] for a in additions}
    new_progress['pending_review']=[h for h in progress['pending_review'] if h['source'] not in resolved]
    new_progress.setdefault('resolved_named_variants',[]).extend(additions)
    new_progress['published_total_if_deploy_succeeds']=len(rows)
    assert rows[:len(catalog['marks'])]==catalog['marks']
    assert len({m['id'] for m in rows})==len(rows)
    return result,new_progress,additions

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--catalog',type=Path,required=True);p.add_argument('--progress',type=Path,required=True);p.add_argument('--details',type=Path,nargs='+',required=True);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
    if 'public' in a.output_dir.resolve().parts:p.error('review outside public only')
    recs=(json.loads(l) for f in a.details for l in f.read_text(encoding='utf-8').splitlines() if l.strip())
    result,progress,added=stage_named(json.loads(a.catalog.read_text()),json.loads(a.progress.read_text()),recs)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('candidate-feed.json',result),('progress.json',progress),('report.json',added)]:
        (a.output_dir/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('resolved',len(added),'pending',len(progress['pending_review']),'total',len(result['marks']))
