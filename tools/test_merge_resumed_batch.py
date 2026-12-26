import unittest
from merge_resumed_batch import merge
from stage_resume import stage
from test_stage_resume import fixture

class MergeTests(unittest.TestCase):
    def setup_fixture(self):
        p,m,o,r,v,c=fixture()
        p,m=stage(p,m,o,r,v)
        r2=({'mode':'resume','complete':True,'expected':1,'success':1,'errors':0},
            {c:['1']},[{'source':c,'prefecture_ids':['1'],'fields':{'郵便局名':'テスト郵便局'}}],[])
        p,m=stage(p,m,o,r2,{'run':5,'artifact':6,'sha256':'test2'})
        return p['blocked_batch'],o,r,r2
    def test_full(self):
        b,o,r,s=self.setup_fixture()
        rows,links=merge(b,o,[r,s])
        self.assertEqual([x['source'] for x in rows],sorted(links))
    def test_unsafe(self):
        for case in ('missing','incomplete','duplicate','wrong_source','duplicate_provenance'):
            with self.subTest(case=case):
                b,o,r,s=self.setup_fixture()
                cont=[r,s]
                if case=='missing':cont.pop()
                elif case=='incomplete':s[0]['complete']=False
                elif case=='duplicate':cont[1]=r
                elif case=='wrong_source':s[2][0]['source']=r[2][0]['source']
                elif case=='duplicate_provenance':b['resume_artifacts'][1]['artifact']=b['resume_artifacts'][0]['artifact']
                with self.assertRaises(ValueError):merge(b,o,cont)
if __name__=='__main__':unittest.main()
