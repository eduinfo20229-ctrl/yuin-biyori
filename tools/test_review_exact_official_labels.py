import unittest
from copy import deepcopy
from review_exact_official_labels import stage
from stage_landscape import facts,ROOT
SRC=ROOT+'detail.php?id=5'
IMG='https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/test.jpg'
REC={'source':SRC,'prefecture_ids':['13'],'headings':['試験町'],'fields':{'郵便局名':'試験町','開設場所':'東京都千代田区1-2-3','使用開始日':'2000年1月1日'},'image_urls':[IMG]}
class LabelTests(unittest.TestCase):
    def setUp(self):
        self.c={'marks':[dict(id='keep',name='別郵便局',kind='風景印',pref='東京都',address='東京都千代田区9-9-9',owned=True,memo='keep')]}
        self.base={'prefecture_ids':{'13':[5]}}
        self.progress={'verified_pages':{},'pending_review':[{'source':SRC,'reason':'office name and heading differ'}]}
        self.initial={'pending_review':[]}
        self.rec=deepcopy(REC);self.approvals=[{'row':facts(self.rec,allow_named_variant=True)[0],'image_url':IMG}]
    def run_stage(self,records=None):
        return stage(self.c,self.base,self.progress,self.initial,records or [self.rec],self.approvals,'2026-12-28')
    def test_preserves_exact_label(self):
        c,p,r=self.run_stage();self.assertEqual(c['marks'][0],self.c['marks'][0]);self.assertEqual(c['marks'][1]['name'],'試験町')
        self.assertEqual(p['pending_review'],[]);self.assertEqual(len(r),1)
    def test_heading_or_fact_mismatch(self):
        self.rec['headings']=['違う']
        with self.assertRaises(ValueError):self.run_stage()
        self.rec=deepcopy(REC);self.approvals[0]['row']['start']='2001-01-01'
        with self.assertRaises(ValueError):self.run_stage()
    def test_alias_or_address_conflict(self):
        for patch in ({'name':'試験町郵便局'},{'address':'東京都千代田区1丁目2番3号'}):
            orig=deepcopy(self.c);self.c['marks'][0].update(patch)
            with self.assertRaises(ValueError):self.run_stage()
            self.c=orig
    def test_image_duplicate_or_temporary_closure(self):
        with self.assertRaises(ValueError):self.run_stage([self.rec,dict(self.rec,source=ROOT+'detail.php?id=6')])
        self.rec['fields']['備考']='風景印を一時閉鎖'
        with self.assertRaises(ValueError):self.run_stage()
if __name__=='__main__':unittest.main()
