"""Build a bounded daily official-index review queue.

The eight-day rotation covers 47 prefectures, at most six per day. Each
daily run also captures the small-mark index. This is review-only: no
catalog rows or personal collection data are changed.
"""
import argparse
from datetime import date, datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

ANCHOR = date(2026, 12, 28)
PREFECTURES = tuple(map(str, range(1, 48)))
CHUNK_SIZE = 6
CYCLE = (len(PREFECTURES) + CHUNK_SIZE - 1) // CHUNK_SIZE

def plan(day):
    offset = ((day - ANCHOR).days % CYCLE) * CHUNK_SIZE
    return {'prefecture_ids': list(PREFECTURES[offset:offset + CHUNK_SIZE]), 'include_small': True}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--date', type=date.fromisoformat, default=datetime.now(ZoneInfo('Asia/Tokyo')).date())
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    if 'public' in a.output.resolve().parts:
        p.error('Review queue must be outside public')
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(plan(a.date), ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('Official index review queue:', a.date, plan(a.date))

if __name__ == '__main__':
    main()
