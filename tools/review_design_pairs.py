"""Stage only verified old/new design pairs from previously reviewed page batches.

This tool never fetches or publishes. Inputs must be independently authenticated
Actions artifacts corresponding to the recorded pagination progress. It only
resolves duplicates already on the review queue with strict, positive evidence.
"""
import argparse
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import re
from stage_landscape import DETAIL, ROOT, PREFS, comparable, facts, normalized, parse_date
from stage_retired import retired_fact, DATE

NEW_DESIGN = re.compile(r'図案(?:改正|改定|変更)|風景印(?:の)?デザイン(?:を)?変更|新規で使用する風景印のデザイン|風景印を改正|新意匠の風景入通信日付印')
OLD_DESIGN_CHANGE = re.compile(r'(?:図案|意匠|デザイン)(?:の)?(?:変更|改正|改定|更改)')
IMAGE = re.compile(r'https://www\.post\.japanpost\.jp/kitte_hagaki/stamp/preview/img/fuke/[^/?#]+\.(?:jpg|jpeg|png)', re.I)

# A few new-design announcements also describe the cancellation of the old
# design. Do not apply this exception unless the old page independently
# confirms both the cancellation date AND the new design's start date.
NEW_ANNOUNCEMENT = re.compile(r'(?:新デザインの風景印|新規で使用する風景印のデザイン)を掲載します。')
DAY = r'(?:\s*\([月火水木金土日]\))?'
OLD_CANCELLATION = re.compile(r'(?:旧デザインの風景印(?:\(現在使用している風景印\))?|現在使用している風景印)は\s*('+DATE+')'+DAY+r'\s*(?:で|をもって)廃止します。')
NEW_START_ON_OLD_PAGE = re.compile(r'新デザインの風景印は\s*('+DATE+')'+DAY+r'\s*使用開始です。')

def explicit_transition(rec):
    note=normalized(rec['fields'].get('備考'))
    if not NEW_ANNOUNCEMENT.search(note):
        raise ValueError('new design announcement not explicit')
    matches=list(OLD_CANCELLATION.finditer(note))
    if len(matches)!=1:
        raise ValueError('old-design cancellation not uniquely stated')
    match=matches[0]
    # Remove this exact old-design sentence only in a temporary copy so the
    # ordinary stage validation still rejects any other retirement evidence.
    clean=deepcopy(rec)
    clean['fields']['備考']=note[:match.start()]+note[match.end():]
    row,_=facts(clean)
    return row,parse_date(match.group(1))


def reviewed_ids(progress):
    return {ROOT+'detail.php?id='+str(i):str(pref) for pref, pages in progress['verified_pages'].items() for ids in pages.values() for i in ids}

def distinct_images(a,b):
    ia=set(a.get('image_urls',[])); ib=set(b.get('image_urls',[]))
    return len(ia)==len(ib)==1 and ia.isdisjoint(ib) and all(IMAGE.fullmatch(i) for i in ia|ib)

def explicit_retired_predecessor(rec, rows, by_source, verified, duplicates):
    """Accept a date-only retirement page only with a distinct, verified next-day successor.

    No start or last-use date is inferred from the abolition date.
    """
    source=rec['source']; fields=rec['fields']
    # No other date fields, notes or descriptions: do not reinterpret conflicting
    # evidence or infer a historical design from a similarly named record.
    allowed={'郵便局名','開設場所','郵便局住所','住所','所在地','廃止年月日','廃止日'}
    if not set(fields)<=allowed or rec.get('prefecture_ids')!=[verified[source]]:
        raise ValueError('retirement page requires separate review')
    dates={parse_date(fields[k]) for k in ('廃止年月日','廃止日') if fields.get(k)}
    if len(dates)!=1:raise ValueError('unconfirmed abolition date')
    abolition=dates.pop()
    if not abolition or abolition>=date.today().isoformat():raise ValueError('abolition not historical')
    clean=deepcopy(rec)
    for k in ('廃止年月日','廃止日'):clean['fields'].pop(k,None)
    old,_=facts(clean)
    if any(m.get('id')==old['id'] or m.get('source')==source for m in rows):raise ValueError('existing identity')
    office=[m for m in rows if m.get('kind')=='風景印' and normalized(m.get('name'))==old['name'] and m.get('pref')==old['pref']]
    if len(office)!=1:raise ValueError('ambiguous office versions')
    current=office[0]; successor=current.get('source')
    if successor not in verified or verified[successor]!=verified[source] or successor in duplicates or successor not in by_source:raise ValueError('unverified successor')
    newrec=by_source[successor];new,_=facts(newrec)
    if newrec.get('prefecture_ids')!=[verified[successor]] or (current.get('id'),current.get('start'),normalized(current.get('name')))!=(new['id'],new['start'],new['name']) or new['end'] or current.get('end') or current.get('abolished') or current.get('status')=='使用終了':raise ValueError('successor differs')
    if new['name']!=old['name'] or new['pref']!=old['pref'] or not new['start'] or (date.fromisoformat(new['start'])-date.fromisoformat(abolition)).days!=1:raise ValueError('successor not next-day same office')
    if comparable(new['address'])!=comparable(old['address']) or comparable(current.get('address'))!=comparable(new['address']):raise ValueError('address differs')
    if not distinct_images(rec,newrec) or not normalized(newrec['fields'].get('意匠図案説明')):raise ValueError('distinct official designs not evidenced')
    old.update(abolished=abolition,status='使用終了',tags='',owned=False)
    return old,{'source':source,'id':old['id'],'successor_source':successor,'successor_id':new['id'],'abolished':abolition,'successor_start':new['start'],'evidence':'explicit official abolition field, exact office/address, distinct image URLs and verified successor starting next day'}

def stage_pairs(catalog, progress, records):
    result=deepcopy(catalog); updated_progress=deepcopy(progress)
    rows=result['marks']; by_source={}; duplicates=set()
    for r in records:
        s=r.get('source')
        if s in by_source: duplicates.add(s)
        by_source[s]=r
    verified=reviewed_ids(progress); accepted=[]
    for pending in progress['pending_review']:
        s=pending['source']
        if pending['reason'] not in ('possible duplicate or unconfirmed office version','end-of-use or period requires review') or s not in verified or s in duplicates or s not in by_source:
            continue
        try:
            rec=by_source[s]; explicit=pending['reason']=='end-of-use or period requires review'
            if explicit and any(rec.get('fields',{}).get(k) for k in ('廃止年月日','廃止日')):
                predecessor,evidence=explicit_retired_predecessor(rec,rows,by_source,verified,duplicates)
                rows.append(predecessor);accepted.append(evidence);continue
            if explicit:
                new,claimed_abolition=explicit_transition(rec)
            else:
                new,_=facts(rec)
            if rec.get('prefecture_ids')!=[verified[s]] or not new['start'] or new['end'] or (not explicit and not NEW_DESIGN.search(normalized(rec['fields'].get('備考')))):
                continue
            if any(m.get('id')==new['id'] or m.get('source')==s for m in rows): continue
            office=[m for m in rows if m.get('kind')=='風景印' and normalized(m.get('name'))==new['name'] and m.get('pref')==new['pref']]
            if len(office)!=1: continue
            old=office[0]; os=old.get('source')
            if old.get('status')!='使用終了' or os not in verified or verified[os]!=verified[s] or os in duplicates or os not in by_source: continue
            oldrec=by_source[os]; oldfact=retired_fact(oldrec)
            if oldrec.get('prefecture_ids')!=[verified[os]] or old.get('abolished')!=oldfact['abolished'] or old.get('end','')!=oldfact['end']: continue
            if comparable(oldfact['address'])!=comparable(new['address']) or comparable(old.get('address'))!=comparable(new['address']): continue
            gap=(date.fromisoformat(new['start'])-date.fromisoformat(oldfact['abolished'])).days
            if not 1<=gap<=7: continue
            if explicit:
                corroborated=NEW_START_ON_OLD_PAGE.findall(normalized(oldrec['fields'].get('備考')))
                if claimed_abolition!=oldfact['abolished'] or len(corroborated)!=1 or parse_date(corroborated[0])!=new['start']:
                    continue
            if not distinct_images(rec,oldrec): continue
            newdesc=normalized(rec['fields'].get('意匠図案説明')); olddesc=normalized(oldrec['fields'].get('意匠図案説明'))
            if not newdesc or (olddesc and newdesc==olddesc): continue
            # Some official retirement announcements omit the old design
            # description but explicitly explain that its design was replaced.
            # With distinct official images, exact same office/address,
            # close dates and explicit new-design evidence, this is sufficient
            # to establish two design versions without guessing a description.
            if not olddesc and not OLD_DESIGN_CHANGE.search(normalized(oldrec['fields'].get('備考'))): continue
            rows.append(dict(new,tags='',owned=False))
            accepted.append({'source':s,'id':new['id'],'predecessor_source':os,'predecessor_id':old['id'],'abolished':oldfact['abolished'],'start':new['start'],**({'evidence':'explicit old cancellation and successor start corroborated on both official pages'} if explicit else {'evidence':'both official pages explicitly state design change; old description omitted'} if not olddesc else {})})
        except (KeyError,ValueError,TypeError):
            continue
    resolved={a['source'] for a in accepted}
    updated_progress['pending_review']=[p for p in progress['pending_review'] if p['source'] not in resolved]
    updated_progress.setdefault('resolved_design_pairs',[]).extend(accepted)
    updated_progress['published_total_if_deploy_succeeds']=len(rows)
    assert rows[:len(catalog['marks'])]==catalog['marks']
    assert len({m['id'] for m in rows})==len(rows)
    return result,updated_progress,accepted

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--catalog',type=Path,required=True);p.add_argument('--progress',type=Path,required=True)
    p.add_argument('--details',type=Path,nargs='+',required=True);p.add_argument('--output-dir',type=Path,required=True)
    a=p.parse_args()
    if 'public' in a.output_dir.resolve().parts: p.error('review outside public only')
    rows=(json.loads(l) for f in a.details for l in f.read_text(encoding='utf-8').splitlines() if l.strip())
    result,progress,accepted=stage_pairs(json.loads(a.catalog.read_text()),json.loads(a.progress.read_text()),rows)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('candidate-feed.json',result),('progress.json',progress),('report.json',accepted)]:
        (a.output_dir/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('resolved pairs:',len(accepted),'pending:',len(progress['pending_review']),'total:',len(result['marks']))
if __name__=='__main__':main()
