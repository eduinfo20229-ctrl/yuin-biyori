"""Reassemble an interrupted landscape batch only after every source is verified.

The original pagination evidence is preserved. The result is review input for
review_paged_batch.py, not a public catalog.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile
from stage_resume import artifact, require, validate_records

def merge(block, original, continuation):
    summary,links,records,errors=original
    require(summary.get('mode')=='batch' and summary.get('complete') is False and
            summary.get('expected')==len(links)==block['expected'] and
            summary.get('success')==len(records)==block['success'] and
            summary.get('errors')==len(errors)==block['errors'],'Original summary mismatch')
    completed=validate_records(records,links)
    merged=list(records)
    history=block.get('resume_artifacts',[])
    require(len(history)==len(continuation),'Resume artifact count mismatch')
    runs={block['run']}; artifacts={block['artifact']}
    for provenance,(s,subset,rows,err) in zip(history,continuation):
        require(provenance['run'] not in runs and provenance['artifact'] not in artifacts,
                'Duplicate artifact provenance')
        runs.add(provenance['run']);artifacts.add(provenance['artifact'])
        require(s=={'mode':'resume','expected':len(subset),'success':len(subset),
                    'errors':0,'complete':True} and not err and
                len(rows)==len(subset)==provenance['success'],'Resume summary mismatch')
        require(not completed.intersection(subset) and
                all(links.get(u)==p for u,p in subset.items()),'Invalid resume scope')
        sources=validate_records(rows,subset)
        require(sources==set(subset),'Missing resumed sources')
        completed.update(sources);merged.extend(rows)
    require(completed==set(links) and len(merged)==len(links),'Full batch still incomplete')
    return sorted(merged,key=lambda r:r['source']),links

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--progress',type=Path,required=True)
    p.add_argument('--original',type=Path,required=True)
    p.add_argument('--resumes',type=Path,nargs='+',required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    require('public' not in a.out.resolve().parts,'Review output must stay outside public')
    block=json.loads(a.progress.read_text(encoding='utf-8'))['blocked_batch']
    history=block.get('resume_artifacts',[])
    require(len(history)==len(a.resumes),'Resume artifact count mismatch')
    records,links=merge(block,artifact(a.original,block['sha256']),
                        [artifact(path,m['sha256']) for path,m in zip(a.resumes,history)])
    with ZipFile(a.original) as z:
        pagination=json.loads(z.read('pagination.json').decode('utf-8'))
    a.out.mkdir(parents=True,exist_ok=True)
    def write(name,obj):
        (a.out/name).write_text(json.dumps(obj,ensure_ascii=False)+'\n',encoding='utf-8')
    write('pagination.json',pagination);write('index-links.json',links)
    write('summary.json',{'mode':'batch','expected':len(links),'success':len(links),
                          'errors':0,'complete':True})
    (a.out/'details.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),
                                       encoding='utf-8')
    (a.out/'errors.jsonl').write_text('',encoding='utf-8')
    print('Verified complete merged batch:',len(records))
if __name__=='__main__':main()
