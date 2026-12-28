"""Reconcile every verified current official index ID with its disposition.

This is an offline audit, not a fetch or publication tool. A checked index
can be fully traversed even while some records remain unfit for publication.
Include pre-pagination holds as well as subsequent holds; a hold that is now
published is no longer an outstanding catalog omission.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
from plan_landscape_pages import plan
from stage_landscape import DETAIL, ROOT


def audit(catalog, baseline, progress, initial_review):
    _, plan_report = plan(baseline, progress, max_pages=1)
    published = {
        m['source'] for m in catalog['marks']
        if m.get('kind') == '風景印' and DETAIL.fullmatch(m.get('source') or '')
    }
    indexed = {
        ROOT + 'detail.php?id=' + str(i)
        for ids in baseline['prefecture_ids'].values() for i in ids
    }
    indexed.update(
        ROOT + 'detail.php?id=' + str(i)
        for pages in progress['verified_pages'].values()
        for ids in pages.values() for i in ids
    )
    # Later review reasons supersede the original reason for the same source.
    holds = {}
    for record in initial_review['pending_review'] + progress['pending_review']:
        source = record['source']
        if not DETAIL.fullmatch(source):
            raise ValueError('Invalid held detail URL')
        holds[source] = record['reason']
    pending = indexed.intersection(holds).difference(published)
    unaccounted = indexed.difference(published, pending)
    confirmed = len(plan_report['confirmed_terminal_pages'])
    traversal_complete = (
        confirmed == 47 and not plan_report['short_page_candidates']
        and not plan_report['held_or_limited'] and not plan_report['eligible_next_pages']
    )
    return {
        'official_index_traversal_complete': traversal_complete,
        'terminal_confirmed_prefectures': confirmed,
        'indexed_unique_detail_urls': len(indexed),
        'indexed_published_detail_urls': len(indexed.intersection(published)),
        'indexed_held_detail_urls': len(pending),
        'indexed_unaccounted_detail_urls': len(unaccounted),
        'held_reasons': dict(sorted(Counter(holds[s] for s in pending).items())),
        'held_not_in_current_verified_index': len(set(holds).difference(indexed, published)),
        'all_indexed_details_accounted_for': not unaccounted,
        'catalog_total': len(catalog['marks']),
        'catalog_by_kind': dict(sorted(Counter(m['kind'] for m in catalog['marks']).items())),
        'policy': 'Index coverage is not a claim that all historical designs exist in the official list; held or unaccounted details are not safe to publish.',
        'unaccounted_sources': sorted(unaccounted),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('catalog', 'baseline', 'progress', 'initial-review', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    a = parser.parse_args()
    if 'public' in a.output.resolve().parts:
        parser.error('Audit outside public only')
    def read(path):
        return json.loads(path.read_text(encoding='utf-8'))
    result = audit(read(a.catalog), read(a.baseline), read(a.progress), read(a.initial_review))
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))
    if not result['all_indexed_details_accounted_for']:
        raise SystemExit('Current index contains unaccounted detail URLs')


if __name__ == '__main__':
    main()
