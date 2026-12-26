import copy
import unittest
from stage_resume import stage

def fixture():
    base='https://www.post.japanpost.jp/enjoy/culture/stamp/fuke/detail.php?id='
    a,b,c=[base+str(i) for i in range(1,4)]
    links={u:['1'] for u in (a,b,c)}
    record=lambda u:{'source':u,'prefecture_ids':['1'],'fields':{'郵便局名':'テスト郵便局'}}
    progress={'blocked_batch':{'run':1,'artifact':2,'expected':3,'success':1,'errors':1}}
    manifest={'source_run':1,'artifact_id':2,'expected':3,'already_collected':[a],'pending':{b:['1']}}
    original=({'mode':'batch','complete':False,'expected':3,'success':1,'errors':1},links,
              [record(a)],[{'source':b,'error':'HTTP 502'}])
    resumed=({'mode':'resume','complete':True,'expected':1,'success':1,'errors':0},
             {b:['1']},[record(b)],[])
    provenance={'run':3,'artifact':4,'sha256':'test'}
    return progress,manifest,original,resumed,provenance,c

class ResumeTests(unittest.TestCase):
    def test_advances_only_pending(self):
        p,m,o,r,v,c=fixture()
        pre=copy.deepcopy(p)
        result,next_manifest=stage(p,m,o,r,v)
        self.assertEqual(p,pre)
        self.assertEqual(len(next_manifest['already_collected']),2)
        self.assertEqual(next_manifest['pending'],{c:['1']})
        self.assertEqual(result['blocked_batch']['resume_artifacts'][0]['success'],1)
    def test_rejects_incomplete_duplicate_wrong_source(self):
        for case in ('incomplete','wrong_source','duplicate','overlap','wrong_pref','wrong_run','invalid_limit','unsupported_done'):
            with self.subTest(case=case):
                p,m,o,r,v,c=fixture();limit=30
                if case=='incomplete':r[0]['complete']=False
                if case=='wrong_source':r[2][0]['source']=c
                if case=='duplicate':r[2].append(copy.deepcopy(r[2][0]))
                if case=='overlap':m['pending'][m['already_collected'][0]]=['1']
                if case=='wrong_pref':r[2][0]['prefecture_ids']=['2']
                if case=='wrong_run':v['run']=1
                if case=='invalid_limit':limit=61
                if case=='unsupported_done':m['already_collected'].append(c)
                with self.assertRaises(ValueError):stage(p,m,o,r,v,limit)

if __name__=='__main__':unittest.main()
