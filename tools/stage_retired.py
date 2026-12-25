"""Review confirmed historical landscape marks separately from active designs.
Never publish directly; only explicit official retirement banners are accepted.
"""
import argparse,json,re
from copy import deepcopy
from datetime import date
from pathlib import Path
from stage_landscape import DETAIL, PREFS, normalized, comparable, parse_date, start_is_metadata

DATE = r'\d{4}年\s*\d{1,2}月\s*\d{1,2}日'
BANNER = re.compile(r'^※この風景印は('+DATE+r')をもって廃止いたしました※')
SCHEDULED_BANNER = re.compile(r'^※この風景印は('+DATE+r')をもって廃止いたします※')
ERA_DATE = r'(?:昭和|平成|令和)\s*(?:元|\d{1,2})年\s*\d{1,2}月\s*\d{1,2}日'
LAST = re.compile(r'(?:最終使用\s*日(?:は|が)|最終押印日(?:は|が)|窓口での最終押印(?:は|が))\s*[、:]?\s*('+DATE+'|'+ERA_DATE+r')')
END_FIELD = re.compile(r'使用開始(?:年月日|日)[^。※・]{0,24}(?:最終押印日|使用終了日|最終使用日)')
def note_date(value):
    v=normalized(value)
    m=re.fullmatch(r'(昭和|平成|令和)\s*(元|\d{1,2})年\s*(\d{1,2})月\s*(\d{1,2})日',v)
    if not m: return parse_date(v)
    era,year,month,day=m.groups()
    y=1 if year=='元' else int(year)
    base,lower,upper={'昭和':(1925,date(1926,12,25),date(1989,1,7)),'平成':(1988,date(1989,1,8),date(2019,4,30)),'令和':(2018,date(2019,5,1),date.max)}[era]
    d=date(base+y,int(month),int(day))
    if y<1 or not lower<=d<=upper: raise ValueError('invalid era date')
    return d.isoformat()

def retired_fact(r, *, allow_named_variant=False, allow_scheduled=False, as_of=None):
    source=r.get('source','')
    match=DETAIL.fullmatch(source)
    if not match: raise ValueError('not official detail')
    f=r['fields']
    note=normalized(f.get('備考'))
    planned=SCHEDULED_BANNER.match(note) if allow_scheduled else None
    banner=BANNER.match(note) or planned
    if not banner: raise ValueError('no explicit retirement confirmation')
    abolition=parse_date(banner.group(1))
    today=as_of or date.today().isoformat()
    date.fromisoformat(today)
    scheduled=abolition>=today
    if scheduled and not (allow_scheduled and planned): raise ValueError('date not historical')
    if planned and not scheduled: raise ValueError('Scheduled notice is not proof of actual retirement')
    for k in ('廃止年月日','廃止日'):
        if f.get(k) and parse_date(f[k])!=abolition: raise ValueError('abolition date differs')
    name=normalized(f.get('郵便局名'))
    if (not name.endswith('郵便局') and not allow_named_variant) or name not in [normalized(x) for x in r.get('headings',[])]: raise ValueError('office name and heading differ')
    address=next((normalized(f.get(k)) for k in ('開設場所','郵便局住所','住所','所在地') if f.get(k)), '')
    address=re.sub(r'^〒?\s*\d{3}-\d{4}\s*','',address)
    pref=next((p for p in PREFS if address.startswith(p)), '')
    if not pref or not r.get('prefecture_ids') or {str(PREFS.index(pref)+1)}!={str(x) for x in r['prefecture_ids']} or len(address)<=len(pref): raise ValueError('unverified address/prefecture')
    if address.startswith(pref+pref): address=address[len(pref):]
    if f.get('使用期間'): raise ValueError('period requires review')
    field_date='' if re.search(r'使用開始日(?:は|が)?\s*不明',note) or normalized(f.get('使用開始日'))=='不明' else parse_date(f.get('使用開始日'))
    # Equal dates on a permanent landscape design are often a reused retirement field.
    # Keep first use unknown unless a different, unambiguous start is stated.
    start='' if start_is_metadata(note) or field_date==abolition else field_date
    ends={note_date(x) for x in LAST.findall(note)}
    if field_date and END_FIELD.search(note): ends.add(field_date)
    for key in ('最終使用日','使用終了日'):
        if f.get(key): ends.add(parse_date(f[key]))
    ends.discard('')
    if len(ends)>1 or any(x>abolition for x in ends) or (start and start>abolition): raise ValueError('conflicting dates')
    end=next(iter(ends),'')
    if start and end and start>end: raise ValueError('reversed dates')
    status='使用終了' if not scheduled else ('使用予定' if start and start>today else '使用中' if start and end else '不明')
    return dict(id='jp-fuke-'+match.group(1),name=name,kind='風景印',pref=pref,address=address,start=start,end=end,abolished=abolition,status=status,source=source)
def stage_retired(catalog, records):
    result=deepcopy(catalog); rows=result['marks']; seen=set()
    report=dict(added=[],updated=[],unchanged=[],review=[])
    for r in records:
        source=r.get('source','')
        try:
            if source in seen: raise ValueError('duplicate source')
            seen.add(source)
            x=retired_fact(r)
            same=[m for m in rows if m.get('source')==source or m['id']==x['id']]
            office=[m for m in rows if m.get('kind')=='風景印' and normalized(m.get('name'))==x['name'] and m.get('pref')==x['pref']]
            if len(same)>1: raise ValueError('ambiguous existing identity')
            if same:
                target=same[0]
                if target.get('source')!=source or target not in office: raise ValueError('identity conflict')
            else:
                exact=[m for m in office if not DETAIL.fullmatch(m.get('source','')) and m.get('status')=='使用終了' and x['end'] and m.get('end')==x['end']]
                if len(exact)==1 and len([m for m in office if not DETAIL.fullmatch(m.get('source','')) and (not m.get('start') or m['start']<=x['abolished'])])==1:
                    target=exact[0]
                elif any(not m.get('start') or m['start']<=x['abolished'] for m in office):
                    raise ValueError('possible same-office version')
                else:
                    rows.append(dict(x,tags='',owned=False)); report['added'].append({'id':x['id'],'source':source}); continue
            for k in ('start','end','abolished'):
                if x[k] and target.get(k) and target[k]!=x[k]: raise ValueError('existing date differs')
            existing_address=normalized(target.get('address'))
            if existing_address.startswith(x['pref']+x['pref']): existing_address=existing_address[len(x['pref']):]
            if existing_address and comparable(existing_address)!=comparable(x['address']): raise ValueError('existing address differs')
            if any(target.get(k,'')>x['abolished'] for k in ('start','end')): raise ValueError('existing date after abolition')
            patch={k:x[k] for k in ('address','start','end','abolished') if x[k] and not target.get(k)}
            if target.get('source')!=source: patch['source']=source
            if target.get('status')!='使用終了': patch['status']='使用終了'
            if patch:
                target.update(patch); report['updated'].append({'id':target['id'],'source':source,'fields':sorted(patch)})
            else: report['unchanged'].append({'id':target['id'],'source':source})
        except (KeyError,TypeError,ValueError) as e: report['review'].append({'source':source,'reason':str(e)})
    assert {m['id'] for m in catalog['marks']}<={m['id'] for m in rows}
    assert len(rows)==len({m['id'] for m in rows})
    report['counts']={k:len(v) for k,v in report.items()}
    return result,report
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--catalog',type=Path,required=True);p.add_argument('--details',type=Path,nargs='+',required=True);p.add_argument('--output-dir',type=Path,required=True);a=p.parse_args()
    if 'public' in a.output_dir.resolve().parts: p.error('review outside public only')
    rows=[json.loads(l) for file in a.details for l in file.read_text().splitlines() if l.strip()]
    result,report=stage_retired(json.loads(a.catalog.read_text()),rows)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    (a.output_dir/'candidate-feed.json').write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'))+'\n')
    (a.output_dir/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(report['counts'])
