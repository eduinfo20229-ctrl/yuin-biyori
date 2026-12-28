"""Offline reconciliation of an authenticated official index review.

Never changes the catalog, predicts abolition from disappearance, or assumes
a first-page addition is a new design. Report evidence requiring further
review, including changes to already published small-mark dates.
"""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from zoneinfo import ZoneInfo
from review_index_changes import analyze_index, DETAIL, SMALL
from stage_small_index import extract, normalized, comparable, text_has_date

def require(condition, message):
    if not condition:
        raise ValueError(message)

def reconcile(catalog, baseline, progress, report, raw):
    require(report.get('review_only') is True and report.get('complete') is True
            and not report.get('errors'), 'Incomplete official index review')
    checked = datetime.fromisoformat(report['checked_at'])
    require(checked.tzinfo is not None, 'Missing review timezone')
    checked_day = checked.astimezone(ZoneInfo('Asia/Tokyo')).date().isoformat()
    marks = catalog['marks']
    require(len({m['id'] for m in marks}) == len(marks), 'Duplicate catalog IDs')
    published = {}
    for m in marks:
        if m['kind'] == '風景印' and (match := DETAIL.fullmatch(m.get('source', ''))):
            published.setdefault(int(match.group(1)), []).append(m['id'])
    known = {i for pages in progress['verified_pages'].values() for ids in pages.values() for i in ids}
    known.update(i for ids in baseline['prefecture_ids'].values() for i in ids)
    def authenticated(filename, digest):
        html = (raw / filename).read_bytes()
        require(sha256(html).hexdigest() == digest, 'Snapshot digest mismatch: ' + filename)
        return html.decode('utf-8')
    landscape = []
    seen = set()
    for captured in report['prefectures']:
        pref = captured['prefecture_id']
        require(pref not in seen, 'Duplicate prefecture review')
        seen.add(pref)
        html = authenticated(f'pref-{pref}.html', captured['html_sha256'])
        actual = analyze_index(pref, html, baseline['prefecture_ids'][pref])
        require(all(captured.get(k) == v for k, v in actual.items()), 'Index evidence differs from report')
        new_ids = actual['new_to_first_page']
        landscape.append(dict(prefecture_id=pref, added_to_first_page=new_ids,
            already_published=[i for i in new_ids if i in published],
            previously_indexed_unpublished=[i for i in new_ids if i in known and i not in published],
            unknown_detail_ids=[i for i in new_ids if i not in known and i not in published],
            removed_from_first_page=actual['removed_from_first_page']))
    require(1 <= len(landscape) <= 6, 'Unexpected prefecture count')
    small = None
    if report.get('small'):
        captured = report['small']
        require(captured['source'] == SMALL and captured.get('review_only') is True, 'Invalid small-mark source')
        html = authenticated('small-index.html', captured['html_sha256'])
        records = extract(html)
        existing = {}
        for m in marks:
            if m['kind'] == '小型印':
                key = (normalized(m['name']), m.get('start'))
                require(key not in existing, 'Ambiguous published small-mark identity')
                existing[key] = m
        observed = set()
        items = []
        for (o,e,s),(end,fields) in records.items():
            key = (normalized(o+'｜'+e),s)
            observed.add(key)
            m = existing.get(key)
            evidence = ' '.join(fields.get(k,'') for k in ('開設場所','郵便局住所','備考'))
            item = dict(office=o,event=e,start=s,end=end,
                official_location=fields.get('開設場所',''),official_office_address=fields.get('郵便局住所',''))
            if m:
                item.update(catalog_id=m['id'],status='matched' if m.get('end') == end else 'end-date-review')
                if m.get('end') != end: item['published_end'] = m.get('end')
                # Noncontiguous address evidence is only a review signal, not proof of relocation.
                item['published_address_not_contiguous_in_evidence'] = bool(
                    m.get('address') and comparable(m['address']) not in comparable(evidence))
                item['published_deadline_not_found_in_notes'] = [k for k in ('firstDeadline','deadline')
                    if m.get(k) and not text_has_date(fields.get('備考',''),m[k])]
            else:
                same_name = [v['id'] for k,v in existing.items() if k[0] == key[0]]
                item.update(status='possible-period-change-review' if same_name else 'new-small-mark-review',
                            related_catalog_ids=same_name)
            items.append(item)
        small = dict(source=SMALL,indexed=len(items),items=items,
            not_listed_active_or_upcoming=[m['id'] for k,m in existing.items()
                if k not in observed and (m.get('end') or '9999-12-31') >= checked_day])
    return dict(checked_at=report['checked_at'],checked_date_jst=checked_day,review_only=True,
        landscape=landscape,small=small,
        policy='Missing index entries do not prove abolition. All new or changed metadata require verified evidence; no catalog writes.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('catalog','baseline','progress','raw','output'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    require('public' not in a.output.resolve().parts, 'Review outside public only')
    read=lambda f:json.loads(f.read_text(encoding='utf-8'))
    d=reconcile(read(a.catalog),read(a.baseline),read(a.progress),read(a.raw/'index-review.json'),a.raw)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Reconciled',len(d['landscape']),'prefectures;',
          sum(len(x['unknown_detail_ids']) for x in d['landscape']),'unseen landscape detail IDs;',
          sum(x['status']!='matched' for x in (d['small'] or {}).get('items',[])),'small-mark review candidates.')
if __name__=='__main__':main()
