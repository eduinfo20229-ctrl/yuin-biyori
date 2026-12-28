import unittest
from copy import deepcopy
from review_dated_legacy import stage
from stage_landscape import ROOT
S=ROOT+'detail.php?id=1'
IMG='https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/test.png'
class LegacyTests(unittest.TestCase):
    def setUp(self):
        self.rec={'source':S,'prefecture_ids':['13'],'headings':['試験郵便局'],'fields':{'郵便局名':'試験郵便局','開設場所':'東京都千代田区1-2-3','使用開始日':'2001年1月1日'},'image_urls':[IMG]}
        self.cat={'marks':[{'id':'legacy','name':'試験郵便局','kind':'風景印','pref':'東京都','source':ROOT+'result_pre.php?pref_id=13','status':'不明','start':'2001-01-01','owned':True,'memo':'keep','photo':'keep'}]}
        self.base={'prefecture_ids':{'13':[1]}}
        self.progress={'verified_pages':{},'pending_review':[{'source':S,'reason':'possible duplicate or unconfirmed office version'}]}
    def apply(self,records=None):
        return stage(self.cat,self.base,self.progress,{'pending_review':[]},records or [self.rec],[(1,'legacy')],'2026-12-29')
    def test_start_identity_preserved(self):
        c,p,r=self.apply();self.assertEqual(c['marks'],[dict(self.cat['marks'][0],source=S,address='東京都千代田区1-2-3')]);self.assertEqual(p['pending_review'],[])
    def retire(self):
        self.rec['fields']['備考']='※この風景印は2020年1月1日をもって廃止いたしました※'
        self.cat['marks'][0].update(status='使用終了',end='2020-01-01')
        self.progress['pending_review'][0]['reason']='possible same-office version'
    def test_retirement_preserves_legacy_end(self):
        self.retire();c,p,r=self.apply()
        self.assertEqual(c['marks'][0],dict(self.cat['marks'][0],source=S,address='東京都千代田区1-2-3',abolished='2020-01-01'))
    def test_retirement_conflicting_last_use(self):
        self.retire();self.rec['fields']['備考']+=' 最終押印日は2019年12月31日です。'
        with self.assertRaises(ValueError):self.apply()
    def test_retirement_conflicting_use_end(self):
        self.retire();self.rec['fields']['備考']+=' 2019年12月31日をもって使用を廃止します。'
        with self.assertRaises(ValueError):self.apply()
    def test_wrong_date_address_or_existing_detail(self):
        for patch in ({'start':'2000-01-01'},{'address':'東京都千代田区8-9-1'},{'source':ROOT+'detail.php?id=2'}):
            orig=deepcopy(self.cat);self.cat['marks'][0].update(patch)
            with self.assertRaises(ValueError):self.apply()
            self.cat=orig
    def test_ambiguous_other_version(self):
        other=deepcopy(self.rec);other['source']=ROOT+'detail.php?id=2';other['image_urls']=[IMG.replace('test','other')];self.base['prefecture_ids']['13'].append(2)
        with self.assertRaises(ValueError):self.apply([self.rec,other])
    def test_missing_image(self):
        self.rec['image_urls']=[]
        with self.assertRaises(ValueError):self.apply()
if __name__=='__main__':unittest.main()
