"""Re-review initial page holds using authenticated official detail artifacts.

The original 1,880-candidate acquisition had 84 failures, all recovered by
its retry. Only original detail identities that still appear in the verified
current first-page baseline are eligible. Existing conservative pair and
named-variant gates are reused, not weakened. No network or publication.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from stage_landscape import DETAIL, ROOT
from review_design_pairs import stage_pairs
from review_named_variants import stage_named


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_artifact(path, expected):
    require(sha256(path.read_bytes()).hexdigest() == expected['sha256'], 'Initial artifact digest differs')
    with ZipFile(path) as archive:
        links = json.loads(archive.read('index-links.json'))
        records = [json.loads(line) for line in archive.read('details.jsonl').splitlines() if line.strip()]
        errors = [json.loads(line) for line in archive.read('errors.jsonl').splitlines() if line.strip()]
        summary = json.loads(archive.read('summary.json'))
    require(summary['expected'] == len(links) == len(records) + len(errors), 'Unaccounted artifact rows')
    require(summary['success'] == len(records) and summary['errors'] == len(errors), 'Artifact summary differs')
    require(len(set(r['source'] for r in records + errors)) == len(links), 'Duplicated artifact source')
    require({r['source'] for r in records + errors} == set(links), 'Unrecognized artifact source')
    require(all(DETAIL.fullmatch(s) and isinstance(p, list) and p for s, p in links.items()), 'Invalid source')
    require(all(r['prefecture_ids'] == links[r['source']] for r in records), 'Artifact prefecture differs')
    return links, records, errors, summary


def initial_evidence(initial, retry, provenance):
    links, rows, errors, summary = read_artifact(initial, provenance['initial'])
    rl, rr, re, rs = read_artifact(retry, provenance['retry'])
    require(summary['mode'] == 'catalog' and rs['mode'] == 'retry' and rs['complete'] is True and not re,
            'Unexpected acquisition mode or incomplete retry')
    require(set(rl) == {r['source'] for r in errors} and all(links[s] == p for s,p in rl.items()),
            'Retry does not exactly cover failed initial identities')
    require(len(rows) + len(rr) == len(links), 'Initial coverage differs')
    return links, rows + rr


def review(catalog, baseline, progress, initial_report, links, initial_rows, paged_rows):
    temporary = deepcopy(progress)
    published = {m.get('source') for m in catalog['marks']}
    holds = {h['source']: h for h in initial_report['pending_review'] if h['source'] not in published}
    holds.update({h['source']:h for h in progress['pending_review']})
    temporary['pending_review'] = list(holds.values())
    first = set()
    for pref, ids in baseline['prefecture_ids'].items():
        matches = [i for i in ids if links.get(ROOT+'detail.php?id='+str(i)) == [pref]]
        temporary['verified_pages'].setdefault(pref,{})['1'] = matches
        first.update(ROOT+'detail.php?id='+str(i) for i in matches)
    # Never override repeated/ambiguous paginated evidence with an older record.
    paged = list(paged_rows)
    seen = {r['source'] for r in paged}
    records = paged + [r for r in initial_rows if r['source'] in first and r['source'] not in seen]
    c1,p1,pairs = stage_pairs(catalog, temporary, records)
    c2,p2,names = stage_named(c1,p1,records)
    resolved = {r['source'] for r in pairs + names}
    # The temporary page-1 entries enable the existing gates only. Do not change
    # the real pagination state or mix the immutable initial report into it.
    p2['verified_pages'] = deepcopy(progress['verified_pages'])
    p2['pending_review'] = [h for h in progress['pending_review'] if h['source'] not in resolved]
    require(c2['marks'][:len(catalog['marks'])] == catalog['marks'], 'Existing record changed')
    require({r['source'] for r in c2['marks'][len(catalog['marks']):]} == resolved, 'Unexpected addition')
    return c2,p2,{'matched_initial_first_page_ids':len(first),'pair_resolutions':pairs,'named_resolutions':names}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('catalog','baseline','progress','initial-review','initial-zip','retry-zip','provenance','paged-details','output-dir'):
        p.add_argument('--'+name,type=Path,required=True)
    a = p.parse_args()
    if 'public' in a.output_dir.resolve().parts:
        p.error('Review outside public only')
    def read(path):
        return json.loads(path.read_text(encoding='utf-8'))
    evidence = read(a.provenance)
    links,initial = initial_evidence(a.initial_zip,a.retry_zip,evidence)
    catalog,progress,report = review(read(a.catalog),read(a.baseline),read(a.progress),
        read(a.initial_review),links,initial,[json.loads(l) for l in a.paged_details.read_text().splitlines() if l.strip()])
    report['initial_artifacts'] = evidence
    progress.setdefault('initial_hold_review_history',[]).append(report)
    a.output_dir.mkdir(parents=True,exist_ok=True)
    for name,data in [('candidate-feed.json',catalog),('progress.json',progress),('report.json',report)]:
        (a.output_dir/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('Initial evidence:',report['matched_initial_first_page_ids'],'pairs:',len(report['pair_resolutions']),'names:',len(report['named_resolutions']))


if __name__ == '__main__':
    main()
