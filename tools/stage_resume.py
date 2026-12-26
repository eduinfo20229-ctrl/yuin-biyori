"""Stage another bounded resume without re-fetching completed landscape records.

Caller supplies authenticated artifacts downloaded from the original Actions runs.
This only writes review manifests (never a public catalog).
"""
import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile
from stage_landscape import DETAIL

def require(condition, message):
    if not condition:
        raise ValueError(message)

def artifact(zip_path, expected_digest):
    require(hashlib.sha256(zip_path.read_bytes()).hexdigest() == expected_digest,
            'Artifact digest mismatch')
    with ZipFile(zip_path) as z:
        names=z.namelist()
        required={'summary.json','index-links.json','details.jsonl','errors.jsonl'}
        require(len(names)==len(set(names)) and required <= set(names), 'Invalid artifact layout')
        read=lambda name:z.read(name).decode('utf-8')
        return (json.loads(read('summary.json')),json.loads(read('index-links.json')),
                [json.loads(s) for s in read('details.jsonl').splitlines()],
                [json.loads(s) for s in read('errors.jsonl').splitlines()])

def validate_records(records, links):
    require(all(isinstance(r,dict) and r.get('source') in links and
                r.get('prefecture_ids')==links[r['source']] and
                isinstance(r.get('fields'),dict) and r['fields'].get('郵便局名')
                for r in records),'Record evidence mismatch')
    sources=[r['source'] for r in records]
    require(len(sources)==len(set(sources)), 'Duplicate detail records')
    return set(sources)

def stage(progress, manifest, original, resumed, provenance, limit=30):
    block=progress['blocked_batch']
    require(1<=limit<=60,'Invalid resume limit')
    require((manifest['source_run'],manifest['artifact_id'],manifest['expected'])==
            (block['run'],block['artifact'],block['expected']),'Source mismatch')
    summary,links,records,errors=original
    require(summary.get('mode')=='batch' and summary.get('complete') is False and
            summary.get('expected')==len(links)==block['expected'] and
            summary.get('success')==len(records)==block['success'] and
            summary.get('errors')==len(errors)==block['errors'],
            'Original summary mismatch')
    require(all(DETAIL.fullmatch(u) and isinstance(p,list) and p and
                len(p)==len(set(p)) and set(p)<={str(i) for i in range(1,48)}
                for u,p in links.items()),'Invalid candidate links')
    initial=validate_records(records,links)
    done=manifest['already_collected']
    require(len(done)==len(set(done)) and initial<=set(done)<=set(links),'Completed sources mismatch')
    prior=block.get('resume_artifacts',[])
    require(len(done)==len(initial)+sum(x['success'] for x in prior),'Completed count not supported')
    pending=manifest['pending']
    require(1<=len(pending)<=60 and not set(done)&set(pending) and
            all(links.get(u)==p for u,p in pending.items()),'Unexpected pending sources')
    require(provenance['run'] not in {block['run'],*(x['run'] for x in prior)} and
            provenance['artifact'] not in {block['artifact'],*(x['artifact'] for x in prior)},
            'Already reviewed artifact')
    summary2,links2,records2,errors2=resumed
    require(summary2=={'mode':'resume','expected':len(pending),'success':len(pending),
                      'errors':0,'complete':True} and links2==pending and not errors2,
            'Resume incomplete or unexpected')
    added=validate_records(records2,pending)
    require(added==set(pending),'Missing resumed records')
    new_done=set(done)|added
    result=deepcopy(progress)
    result['blocked_batch'].setdefault('resume_artifacts',[]).append(
        {**provenance,'success':len(added)})
    rest=sorted(set(links)-new_done)
    next_manifest={'source_run':manifest['source_run'],'artifact_id':manifest['artifact_id'],
                   'expected':len(links),'already_collected':sorted(new_done),
                   'pending':{u:links[u] for u in rest[:limit]}}
    return result,next_manifest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('progress','manifest','original','resumed','provenance','output-progress','output-manifest'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--limit',type=int,default=30)
    a=p.parse_args()
    read=lambda f:json.loads(f.read_text(encoding='utf-8'))
    progress=read(a.progress); manifest=read(a.manifest); provenance=read(a.provenance)
    result,next_manifest=stage(progress,manifest,artifact(a.original,progress['blocked_batch']['sha256']),
                               artifact(a.resumed,provenance['sha256']),provenance,a.limit)
    for path in (a.output_progress,a.output_manifest):
        require('public' not in path.resolve().parts,'Review output must stay outside public')
    a.output_progress.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    a.output_manifest.write_text(json.dumps(next_manifest,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    print('Verified',len(next_manifest['already_collected']),'of',next_manifest['expected'],
          '; next subset',len(next_manifest['pending']))
if __name__=='__main__':
    main()
