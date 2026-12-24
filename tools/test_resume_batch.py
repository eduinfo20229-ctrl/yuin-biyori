import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from resume_batch import plan,merged_artifact,combine

ROOT='https://www.post.japanpost.jp/enjoy/culture/stamp/fuke/detail.php?id='
def fixture(path,mode,requested,success,error=None):
    path.mkdir()
    l={ROOT+str(i):['13'] for i in requested}
    r=[{'source':ROOT+str(i),'prefecture_ids':['13']} for i in success]
    e=[] if error is None else [{'source':ROOT+str(error),'error':'HTTP 502'}]
    for n,v in [('index-links.json',l),('summary.json',{'mode':mode,'expected':len(l),'success':len(r),'errors':len(e),'complete':len(r)==len(l) and not e}),('pagination.json',{'tasks':[]})]:
        (path/n).write_text(json.dumps(v))
    for n,v in [('details.jsonl',r),('errors.jsonl',e)]:
        (path/n).write_text(''.join(json.dumps(x)+'\n' for x in v))

class ResumeTests(unittest.TestCase):
    def test_plan_merge(self):
        with TemporaryDirectory() as d:
            p=Path(d);a=p/'a';b=p/'b';out=p/'out'
            fixture(a,'batch',[1,2,3],[1],2)
            first=plan(a,[],1,2,1)
            self.assertEqual(first['already_collected'],[ROOT+'1'])
            self.assertEqual(list(first['pending']),[ROOT+'2'])
            fixture(b,'resume',[2,3],[2,3])
            merged_artifact(a,[b],out)
            self.assertTrue(json.loads((out/'summary.json').read_text())['complete'])
            self.assertEqual(len((out/'details.jsonl').read_text().splitlines()),3)
    def test_reject_overlap_and_unknown_and_incomplete(self):
        with TemporaryDirectory() as d:
            p=Path(d);a=p/'a';b=p/'b';c=p/'c';e=p/'e'
            fixture(a,'batch',[1,2,3],[1],2)
            fixture(b,'resume',[1],[1]);fixture(c,'resume',[4],[4]);fixture(e,'resume',[2],[2])
            for bad in (b,c):
                with self.assertRaises(ValueError): combine(a,[bad])
            with self.assertRaises(ValueError): merged_artifact(a,[e],p/'out')
            with self.assertRaises(ValueError): plan(a,[],1,2,61)
    def test_reject_bad_provenance_shape(self):
        with TemporaryDirectory() as d:
            p=Path(d);a=p/'a';b=p/'b'
            fixture(a,'batch',[1,2],[1],2);fixture(b,'resume',[2],[2])
            (b/'details.jsonl').write_text(json.dumps({'source':ROOT+'2','prefecture_ids':['12']})+'\n')
            with self.assertRaises(ValueError): combine(a,[b])
if __name__=='__main__': unittest.main()
