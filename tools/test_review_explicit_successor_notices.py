import unittest
from copy import deepcopy
from review_explicit_successor_notices import stage
from stage_landscape import ROOT
S=ROOT+'detail.php?id=1';IMG='https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/test.png'
class NoticeTests(unittest.TestCase):
    def setUp(self):
        self.rec={'source':S,'prefecture_ids':['13'],'headings':['試験郵便局'],'fields':{'郵便局名':'試験郵便局','開設場所':'東京都千代田区1-2-3','使用開始日':'2020年10月19日','意匠図案説明':'山と川','備考':'・図案改正。 ・2020年10月19日(月)の窓口開始時間から使用します。 ・現在使用している風景印は10月16日(金)で使用を終了します。'},'image_urls':[IMG]}
        self.cat={'marks':[{'id':'keep','name':'別郵便局','kind':'風景印','pref':'東京都','address':'東京都千代田区9-9-9','owned':True,'memo':'keep'}]}
        self.base={'prefecture_ids':{'13':[1]}}
        self.progress={'verified_pages':{},'pending_review':[{'source':S,'reason':'end-of-use or period requires review'}]}
        self.approval={'detail':1,'type':'design'}
    def apply(self,records=None):
        return stage(self.cat,self.base,self.progress,{'pending_review':[]},records or [self.rec],[self.approval],'2026-12-29')
    def test_new_only_no_inferred_retirement(self):
        c,p,r=self.apply();self.assertEqual(c['marks'][0],self.cat['marks'][0]);self.assertEqual(c['marks'][1]['start'],'2020-10-19');self.assertEqual(c['marks'][1]['status'],'不明');self.assertFalse(c['marks'][1]['end']);self.assertEqual(p['pending_review'],[])
    def test_wrong_start_or_extra_retirement(self):
        orig=deepcopy(self.rec);self.rec['fields']['使用開始日']='2020年10月20日'
        with self.assertRaises(ValueError):self.apply()
        self.rec=orig;self.rec['fields']['備考']+=' この風景印は廃止します。'
        with self.assertRaises(ValueError):self.apply()
    def test_other_official_version_refused(self):
        other=deepcopy(self.rec);other['source']=ROOT+'detail.php?id=2';other['image_urls']=[IMG.replace('test','other')]
        with self.assertRaises(ValueError):self.apply([self.rec,other])
    def test_existing_office_requires_explicit_legacy_match(self):
        self.cat['marks'].append({'id':'legacy','name':'試験郵便局','kind':'風景印','pref':'東京都','start':'2020-10-19','status':'不明','source':ROOT+'result_pre.php?pref_id=13','owned':True,'memo':'keep'})
        with self.assertRaises(ValueError):self.apply()
        self.approval['legacy_id']='legacy'
        c,p,r=self.apply();self.assertEqual(len(c['marks']),2);self.assertEqual(c['marks'][1],dict(self.cat['marks'][1],source=S,address='東京都千代田区1-2-3'))
    def test_wrong_legacy_date_refused(self):
        self.cat['marks'].append({'id':'legacy','name':'試験郵便局','kind':'風景印','pref':'東京都','start':'2020-10-20','status':'不明','source':ROOT+'result_pre.php?pref_id=13'})
        self.approval['legacy_id']='legacy'
        with self.assertRaises(ValueError):self.apply()
if __name__=='__main__':unittest.main()
