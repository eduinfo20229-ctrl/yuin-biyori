"""Build an additive small-mark proposal from verified daily index evidence.

Only upcoming, single-office events with a complete explicit postal address
and no special conditions qualify. Repeated event names, changed periods,
off-site events, deadlines or unknown fields stay in the review queue.
No network access and no writes to public.
"""
import argparse
from datetime import datetime
from hashlib import sha256
import json,re
from pathlib import Path
from zoneinfo import ZoneInfo
from stage_small_index import extract,stage,normalized,SOURCE
from stage_landscape import PREFS

MAX_ADDITIONS=10
FIELDS={'使用期間','記念事項名称','開設場所','開設時間','郵便局住所','意匠図案説明','図案作成者名','備考'}
POSTAL_ADDRESS=re.compile(r'^〒\s*\d{3}-\d{4}\s+(.+)$')
EMPTY_NOTES={'','-','なし','特になし'}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def propose(catalog,html,report):
    require(report.get('review_only') is True and report.get('complete') is True and not report.get('errors'),'Incomplete index')
    small=report.get('small') or {}
    require(small.get('source')==SOURCE and small.get('review_only') is True and
            small.get('html_sha256')==sha256(html.encode()).hexdigest(),'Unauthenticated small-mark snapshot')
    checked=datetime.fromisoformat(report['checked_at'])
    require(checked.tzinfo is not None,'Missing review timezone')
    day=checked.astimezone(ZoneInfo('Asia/Tokyo')).date().isoformat()
    require(len({m['id'] for m in catalog['marks']})==len(catalog['marks']),'Duplicate catalog IDs')
    known={}
    for m in catalog['marks']:
        if m['kind']=='小型印':
            key=(normalized(m['name']),m.get('start'))
            require(key not in known,'Ambiguous catalog event identity')
            known[key]=m
    known_names={n for n,_ in known}
    rows=extract(html)
    counts={}
    for (office,event,start) in rows:
        name=normalized(office+'｜'+event);counts[name]=counts.get(name,0)+1
    approvals=[];held=[];matched=0
    for (office,event,start),(end,fields) in rows.items():
        name=normalized(office+'｜'+event);m=known.get((name,start))
        entry=dict(office=office,event=event,start=start,end=end)
        if m:
            if m.get('end')==end:matched+=1
            else:held.append(dict(entry,reason='published-period-differs'))
            continue
        reason=None
        if name in known_names or counts[name]!=1:reason='possible-period-or-design-variant'
        elif start<=day:reason='not-explicitly-upcoming'
        elif set(fields)-FIELDS:reason='unrecognized-fields'
        elif fields.get('開設場所')!=office:reason='not-explicitly-single-office'
        elif fields.get('備考','') not in EMPTY_NOTES:reason='conditions-or-deadline-require-review'
        elif not (addr_match:=POSTAL_ADDRESS.fullmatch(fields.get('郵便局住所',''))):reason='no-explicit-postal-address'
        else:
            address=addr_match.group(1)
            pref=[p for p in PREFS if address.startswith(p)]
            # Be conservative: a numeric street/lot, no multiline instructions,
            # no duplicate prefectural prefix or alternate destination.
            if (len(pref)!=1 or address.startswith(pref[0]*2) or
                not re.fullmatch(r'[^\s、,;；/／()（）]+[0-9][0-9A-Za-z-]*',address)
                or not re.search(r'市|区|郡|町|村',address[len(pref[0]):])):
                reason='ambiguous-address'
            elif len(approvals)>=MAX_ADDITIONS:reason='daily-addition-limit'
            else:
                approvals.append(dict(entry,pref=pref[0],address=address,address_evidence=[address]))
        if reason:held.append(dict(entry,reason=reason))
    result,added=stage(catalog,html,approvals,day)
    require(result['marks'][:len(catalog['marks'])]==catalog['marks'],'Existing data changed')
    require(len(result['marks'])==len(catalog['marks'])+len(added),'Unexpected addition count')
    summary=dict(checked_at=report['checked_at'],checked_date_jst=day,source=SOURCE,
                 html_sha256=small['html_sha256'],review_only=True,
                 catalog_before=len(catalog['marks']),catalog_candidate=len(result['marks']),
                 indexed=len(rows),already_matched=matched,eligible_additions=added,held=held,
                 policy='Additive candidate only; publish after independent catalog and app tests. No changed or absent records are modified.')
    return result,summary

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('catalog','raw','output-dir'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    require('public' not in a.output_dir.resolve().parts,'Stage outside public only')
    read=lambda p:json.loads(p.read_text(encoding='utf-8'))
    d,r=propose(read(a.catalog),(a.raw/'small-index.html').read_bytes().decode('utf-8'),read(a.raw/'index-review.json'))
    a.output_dir.mkdir(parents=True,exist_ok=True)
    (a.output_dir/'proposal.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if r['eligible_additions']:
        (a.output_dir/'candidate-feed.json').write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    else:
        # Avoid leaving a stale candidate on disk after a clean review.
        (a.output_dir/'candidate-feed.json').unlink(missing_ok=True)
    print('Verified proposals:',len(r['eligible_additions']),'held:',len(r['held']))
if __name__=='__main__':main()
