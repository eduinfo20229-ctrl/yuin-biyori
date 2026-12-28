"""Build a strictly verified daily catalog proposal offline.

Keep every existing ID and collection field. New landscape designs require
an explicit upcoming announcement with an unambiguous new office. Existing
retirement changes require exact source, office/address and explicit dates;
conflicts and possible old/new designs remain in the review artifact.
"""
import argparse,json
from copy import deepcopy
from collections import Counter
from urllib.robotparser import RobotFileParser
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from zoneinfo import ZoneInfo
from review_landscape_updates import plan,parse_detail,classify
from review_index_changes import AGENT
from stage_landscape import DETAIL,normalized,comparable
from stage_auto_small_index import propose as small_proposal
from verify_catalog import verify

NEW_NOTICE='新規で使用する風景印のデザインを掲載します。'
PATCH_FIELDS={'end','abolished','status'}

def require(ok,msg):
    if not ok:raise ValueError(msg)

def stage_landscape(catalog,baseline,progress,index_report,raw,detail_report):
    planned=plan(catalog,baseline,progress,index_report,raw)
    require(detail_report.get('complete') is True and detail_report.get('review_only') is True
            and not detail_report.get('errors') and detail_report.get('plan')==planned,'Invalid landscape detail review')
    details=detail_report['details']
    require([x['task'] for x in details]==planned['tasks'],'Incomplete or inconsistent detail results')
    day=planned['checked_date_jst'];result=deepcopy(catalog);rows=result['marks']
    accepted=[];held=[];matched=0
    if details:
        robots=(raw/'landscape-detail'/'robots.txt').read_bytes()
        require(sha256(robots).hexdigest()==detail_report.get('robots_sha256'),'Robots evidence differs')
        robot=RobotFileParser();robot.parse(robots.decode('utf-8').splitlines())
        require(all(robot.can_fetch(AGENT,x['task']['source']) for x in details),'Robots restriction in captured evidence')
    verified=[];new_offices=Counter()
    for item in details:
        task=item['task'];source=task['source'];rid=DETAIL.fullmatch(source).group(1)
        html=(raw/'landscape-detail'/('detail-'+rid+'.html')).read_bytes()
        require(sha256(html).hexdigest()==item['html_sha256'],'Detail HTML digest differs')
        rec=parse_detail(source,html.decode('utf-8'),task['prefecture_id'])
        captured=dict(item['record']);retrieved=datetime.fromisoformat(captured.pop('retrieved_at'))
        require(retrieved.tzinfo is not None and retrieved.astimezone(ZoneInfo('Asia/Tokyo')).date().isoformat()==day,'Detail date differs from index date')
        require(rec==captured,'Detail parsing differs from captured record')
        original=classify(catalog,rec,day)
        require(original==item['classification'],'Detail classification differs')
        if original['status']=='new-detail-review':
            o=original['observed'];new_offices[(o['pref'],o['name'])]+=1
        verified.append((task,rec))
    for task,rec in verified:
        source=task['source'];x=classify(result,rec,day)
        status=x['status'];row=x.get('observed',{});reason=None
        if status=='matched-known-facts':matched+=1;continue
        if status=='new-detail-review':
            if new_offices[(row['pref'],row['name'])]!=1:
                reason='multiple-new-designs-at-same-office'
            elif (task['reason']!='unseen-first-page-detail' or row.get('status')!='使用予定'
                or row.get('start','')<=day or row.get('end') or
                normalized(rec['fields'].get('備考'))!=NEW_NOTICE):
                reason='new-design-conditions-or-identity-require-review'
            elif any(m['id']==row['id'] or m.get('source')==source for m in rows):
                reason='duplicate-identity'
            else:
                rows.append(dict(row,tags='',owned=False));accepted.append(dict(action='add',id=row['id'],source=source));continue
        elif status=='metadata-change-review' and x.get('explicit_abolition'):
            targets=[m for m in rows if m['id']==x['catalog_id'] and m.get('source')==source]
            require(len(targets)==1,'Existing detail identity changed')
            old=targets[0]
            if (not old.get('address') or comparable(old['address'])!=comparable(row['address'])
                or (old.get('start') and row.get('start') and old['start']!=row['start'])
                or any(old.get(k) and row.get(k) and old[k]!=row[k] for k in ('end','abolished'))
                or any(old.get(k,'')>row['abolished'] for k in ('start','end'))
                or (old.get('start') and row.get('end') and old['start']>row['end'])
                or (old.get('status')=='使用終了' and row['abolished']>=day)):
                reason='existing-retirement-date-or-address-conflict'
            else:
                patch={k:row[k] for k in ('end','abolished') if row.get(k) and not old.get(k)}
                if row['abolished']<day and row['status']=='使用終了' and old.get('status')!='使用終了':
                    patch['status']='使用終了'
                if not patch:matched+=1;continue
                old.update(patch);accepted.append(dict(action='retirement-update',id=old['id'],source=source,fields=sorted(patch)));continue
        else:
            reason=status
        held.append(dict(source=source,reason=reason,classification=x))
    verify(catalog,result)
    old_by_id={m['id']:m for m in catalog['marks']}
    for row in rows:
        if row['id'] in old_by_id:
            old=old_by_id[row['id']]
            require({k:v for k,v in old.items() if k not in PATCH_FIELDS}==
                    {k:v for k,v in row.items() if k not in PATCH_FIELDS},'Unexpected existing metadata change')
    return result,dict(checked_date_jst=day,matched=matched,accepted=accepted,held=held,
                       deferred=planned['deferred'],review_only=True)

def propose(catalog,baseline,progress,index_report,raw,details):
    result,landscape=stage_landscape(catalog,baseline,progress,index_report,raw,details)
    small=None
    if index_report.get('small'):
        result,small=small_proposal(result,(raw/'small-index.html').read_bytes().decode('utf-8'),index_report)
    verify(catalog,result)
    nr=len(landscape['accepted'])+len((small or {}).get('eligible_additions',[]))
    require(bool(nr)==(result!=catalog),'Proposal change count differs')
    return result,dict(review_only=True,checked_at=index_report['checked_at'],
        catalog_before=len(catalog['marks']),catalog_candidate=len(result['marks']),
        eligible_changes=nr,landscape=landscape,small=small,
        policy='No deletions, no inferred abolition, no automatic conflicting period or same-office design replacement. Publish only after full tests.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('catalog','baseline','progress','raw','output-dir'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();require('public' not in a.output_dir.resolve().parts,'Stage outside public only')
    read=lambda f:json.loads(f.read_text(encoding='utf-8'))
    c=read(a.catalog)
    result,r=propose(c,read(a.baseline),read(a.progress),read(a.raw/'index-review.json'),a.raw,
        read(a.raw/'landscape-detail'/'landscape-detail-review.json'))
    a.output_dir.mkdir(parents=True,exist_ok=True)
    (a.output_dir/'proposal.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    candidate=a.output_dir/'candidate-feed.json'
    if r['eligible_changes']:candidate.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    else:candidate.unlink(missing_ok=True)
    print('Verified daily catalog changes:',r['eligible_changes'])
if __name__=='__main__':main()
