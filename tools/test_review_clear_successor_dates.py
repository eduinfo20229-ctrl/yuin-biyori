import unittest
from copy import deepcopy
from review_clear_successor_dates import stage
from stage_landscape import ROOT,facts
from stage_retired import retired_fact
S=ROOT+'detail.php?id=1';O=ROOT+'detail.php?id=2'
IMG='https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/'
class ClearDateTests(unittest.TestCase):
    def setUp(self):
        self.old={'source':O,'prefecture_ids':['13'],'headings':['試験郵便局'],'fields':{'郵便局名':'試験郵便局','開設場所':'東京都千代田区1-2-3','使用開始日':'1990年1月1日','意匠図案説明':'山'},'image_urls':[IMG+'old.jpg']}
        self.new={'source':S,'prefecture_ids':['13'],'headings':['試験郵便局'],'fields':{'郵便局名':'試験郵便局','開設場所':'東京都千代田区1-2-3','使用開始日':'2020年1月2日','意匠図案説明':'川','備考':'新規で使用する風景印のデザインを掲載します。 図案改正に伴い、旧デザインの風景印(現在使用している風景印)は2020年1月1日(水)で廃止します。 使用開始日の2020年1月2日(木)の日付で押印。'},'image_urls':[IMG+'new.jpg']}
        self.cat={'marks':[dict(facts(self.old)[0],owned=True,memo='keep')]}
        self.base={'prefecture_ids':{'13':[1,2]}}
        self.progress={'verified_pages':{},'pending_review':[{'source':S,'reason':'end-of-use or period requires review'}]}
        self.approval={'detail':1,'prior':2,'type':'old_different'}
    def apply(self):
        return stage(self.cat,self.base,self.progress,{'pending_review':[]},[self.old,self.new],[self.approval],'2026-12-29')
    def test_distinct_design_preserves_old(self):
        c,p,r=self.apply();self.assertEqual(c['marks'][0],self.cat['marks'][0]);self.assertEqual(c['marks'][1]['start'],'2020-01-02');self.assertEqual(c['marks'][1]['status'],'不明');self.assertEqual(p['pending_review'],[])
    def test_equal_description_refused(self):
        self.new['fields']['意匠図案説明']='山'
        with self.assertRaises(ValueError):self.apply()
    def test_missing_start_corroboration(self):
        self.new['fields']['備考']=self.new['fields']['備考'].replace('使用開始日の2020年1月2日(木)の日付','希望日')
        with self.assertRaises(ValueError):self.apply()
    def test_wrong_address(self):
        self.old['fields']['開設場所']='東京都千代田区8-9-1'
        with self.assertRaises(ValueError):self.apply()
    def retire(self):
        self.old['fields']['備考']='※この風景印は2020年1月1日をもって廃止いたしました※ 旧意匠押印希望'
        self.old['image_urls']=[]
        self.cat['marks'][0]=dict(retired_fact(self.old,as_of='2026-12-29'),owned=True,memo='keep')
    def test_old_missing_image_not_assigned_new(self):
        self.retire();self.approval['type']='old_retired';c,p,r=self.apply();self.assertEqual(c['marks'][0],self.cat['marks'][0])
    def test_paired_date_metadata_false_positive(self):
        self.retire();self.approval['type']='paired_dates';self.progress['pending_review'][0]['reason']='official start field is not first-use date'
        self.new['fields']['備考']='更改に伴い、2020年1月2日(木)より図案を改正します。 窓口での押印開始は、2020年1月2日(木)の郵便窓口開始時間です。 新意匠風景印で使用開始日(2020年1月2日(木))、旧意匠風景印で廃止日(2020年1月1日(水))の日付で押印。'
        c,p,r=self.apply();self.assertEqual(c['marks'][1]['start'],'2020-01-02')
        self.new['fields']['備考']+=' 使用開始日が最終押印日です。'
        with self.assertRaises(ValueError):self.apply()
    def separate_new_start(self):
        self.approval['type']='separate_new_start'
        self.old['fields'].pop('使用開始日')
        self.old['fields']['廃止年月日']='2020年1月2日'
        self.old['fields']['備考']='※この風景印は2020年1月2日をもって廃止いたしました※ 2020年1月2日(木)からに意匠図案を変更するため、現在使用 している風景印は2020年1月1日(水)をもって廃止します。'
        self.cat['marks'][0]=dict(retired_fact(self.old,as_of='2026-12-29'),owned=True,memo='keep')
        self.new['fields']['備考']='2020年1月2日(木)から新意匠の風景印を使用します。 意匠の変更に伴い、現在使用している旧意匠の風景印は2020年1月1日(水)をもって廃止します。 使用開始日の2020年1月2日(木)「2.1.2」の日付での押印。'
    def test_separate_new_start_holds_prior_discrepancy(self):
        self.separate_new_start()
        c,p,r=self.apply();self.assertEqual(c['marks'][0],self.cat['marks'][0])
        self.assertEqual(c['marks'][1]['start'],'2020-01-02')
        self.assertEqual(r[0]['prior_date_discrepancy_held'],{'announcement_date':'2020-01-01','existing_abolished':'2020-01-02'})
    def test_separate_new_start_requires_both_notices(self):
        self.separate_new_start()
        self.old['fields']['備考']=self.old['fields']['備考'].replace('2020年1月1日(水)','2019年12月31日(火)')
        with self.assertRaises(ValueError):self.apply()
    def test_separate_new_start_refuses_shared_image(self):
        self.separate_new_start();self.old['image_urls']=self.new['image_urls']
        with self.assertRaises(ValueError):self.apply()
    def test_separate_new_start_requires_own_date_repeated(self):
        self.separate_new_start()
        self.new['fields']['備考']=self.new['fields']['備考'].replace('使用開始日の2020年1月2日(木)','使用開始日の2020年1月3日(金)')
        with self.assertRaises(ValueError):self.apply()
if __name__=='__main__':unittest.main()
