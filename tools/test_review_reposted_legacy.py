import unittest
from copy import deepcopy
from review_reposted_legacy import stage, REPOST
from stage_landscape import ROOT
S=ROOT+'detail.php?id=1'
IMG='https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/test.png'
class RepostTests(unittest.TestCase):
    def setUp(self):
        self.rec={'source':S,'prefecture_ids':['13'],'headings':['試験郵便局【再掲】'],'fields':{'郵便局名':'試験郵便局【再掲】','開設場所':'東京都千代田区1-2-3','使用開始日':'2001年1月1日','備考':REPOST},'image_urls':[IMG]}
        self.cat={'marks':[{'id':'legacy','name':'試験郵便局','kind':'風景印','pref':'東京都','source':ROOT+'item.php?page=1&pref_id=13','status':'不明','owned':True,'memo':'keep','photo':'keep'}]}
        self.base={'prefecture_ids':{'13':[1]}}
        self.progress={'verified_pages':{},'pending_review':[{'source':S,'reason':'office name and heading differ'}]}
    def apply(self,records=None):
        return stage(self.cat,self.base,self.progress,{'pending_review':[]},records or [self.rec],[(1,'legacy')],'2026-12-28')
    def test_preserves_all_identity_and_personal_fields(self):
        c,p,r=self.apply();self.assertEqual(c['marks'],[dict(self.cat['marks'][0],source=S,address='東京都千代田区1-2-3',start='2001-01-01')]);self.assertEqual(p['pending_review'],[]);self.assertEqual(len(r),1)
    def test_refuse_known_version(self):
        for patch in ({'start':'2000-01-01'},{'address':'東京都千代田区1-2-3'},{'status':'使用終了'},{'source':ROOT+'detail.php?id=2'}):
            orig=deepcopy(self.cat);self.cat['marks'][0].update(patch)
            with self.assertRaises(ValueError):self.apply()
            self.cat=orig
    def test_refuse_other_source(self):
        other=deepcopy(self.rec);other['source']=ROOT+'detail.php?id=2';other['image_urls']=[IMG.replace('test','other')]
        with self.assertRaises(ValueError):self.apply([self.rec,other])
    def test_refuse_non_repost(self):
        self.rec['fields']['備考']='新しい風景印を使用します。'
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_ambiguous_existing(self):
        self.cat['marks'].append(dict(self.cat['marks'][0],id='another'))
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_future_date(self):
        self.rec['fields']['使用開始日']='2027年1月1日'
        with self.assertRaises(ValueError):self.apply()
if __name__=='__main__':unittest.main()
