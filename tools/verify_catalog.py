"""Fail a publication if a catalog revision loses any existing collection identity.

This protects the public catalog IDs that local collected flags, photos and
notes refer to. Date/address and other official metadata may still be corrected.
The public catalog is not a backup of an individual iPhone's local data.
"""
import argparse
import json
from pathlib import Path

PERSONAL_FIELDS=('owned','tags','memo','note','notes','photo','photos','collected','collectedAt','acquired')
KINDS={'風景印','小型印'}

def index(catalog):
    if not isinstance(catalog,dict) or not isinstance(catalog.get('marks'),list):
        raise ValueError('Invalid catalog shape')
    result={}
    for mark in catalog['marks']:
        if not isinstance(mark,dict) or not isinstance(mark.get('id'),str) or not mark['id'].strip():
            raise ValueError('Missing or invalid catalog ID')
        key=mark['id']
        if key in result: raise ValueError('Duplicate catalog ID: '+key)
        if mark.get('kind') not in KINDS: raise ValueError('Unsupported mark kind: '+key)
        result[key]=mark
    return result

def verify(previous,current):
    old,new=index(previous),index(current)
    missing=set(old)-set(new)
    if missing:
        raise ValueError(f'{len(missing)} existing IDs removed: '+', '.join(sorted(missing)[:10]))
    for key,mark in old.items():
        current_mark=new[key]
        if mark['kind']!=current_mark['kind']: raise ValueError('Existing mark kind changed: '+key)
        for field in PERSONAL_FIELDS:
            if field in mark and (field not in current_mark or mark[field]!=current_mark[field]):
                raise ValueError('Existing collection field changed: '+key+' '+field)
    for field in PERSONAL_FIELDS:
        if field in previous and (field not in current or previous[field]!=current[field]):
            raise ValueError('Existing collection field changed: '+field)
    return len(old),len(new)-len(old)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('previous',type=Path);p.add_argument('current',type=Path)
    a=p.parse_args()
    preserved,added=verify(json.loads(a.previous.read_text(encoding='utf-8')),json.loads(a.current.read_text(encoding='utf-8')))
    print(f'Catalog safety gate: {preserved} existing IDs preserved, {added} additions')

if __name__=='__main__': main()
