import unittest
from copy import deepcopy
from review_same_office_successors import stage
from stage_landscape import ROOT
from stage_retired import retired_fact
S=ROOT+'detail.php?id=1'; O=ROOT+'detail.php?id=2'
IMG='https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/'
class SameOfficeTests(unittest.TestCase):
    def setUp(self):
        self.old={'source':O,'headings':['試験町郵便局'],'prefecture_ids':['13'],'image_urls':[IMG+'old.png'],'fields':{'郵便局名':'試験町郵便局','開設場所':'東京都千代田区1-2-3','備考':'※この風景印は2020年1月1日をもって廃止いたしました※ 図案改正に伴い、現在使用している風景印を廃止します。'}}
        self.new={'source':S,'headings':['試験町郵便局'],'prefecture_ids':['13'],'image_urls':[IMG+'new.png'],'fields':{'郵便局名':'試験町郵便局','開設場所':'東京都千代田区1-2-3','使用開始日':'2020年1月2日','意匠図案説明':'新たな建物','備考':'2020年1月2日から新意匠の風景印を使用します。 意匠の変更に伴い、現在使用している旧意匠の風景印は2020年1月1日をもって廃止します。'}}
        self.cat={'marks':[dict(retired_fact(self.old,as_of='2026-12-28'),owned=True,memo='keep')]}
        self.baseline={'prefecture_ids':{'13':[1,2]}}
        self.progress={'verified_pages':{},'pending_review':[{'source':S,'reason':'end-of-use or period requires review'}]}
    def apply(self):
        return stage(self.cat,self.baseline,self.progress,{'pending_review':[]},[self.old,self.new],[(1,2)],'2026-12-28')
    def test_positive(self):
        c,p,r=self.apply();self.assertEqual(c['marks'][0],self.cat['marks'][0]);self.assertEqual(c['marks'][1]['start'],'2020-01-02');self.assertEqual(c['marks'][1]['status'],'不明');self.assertEqual(p['pending_review'],[])
    def test_refuse_wrong_start_or_abolition(self):
        original=deepcopy(self.new)
        for key,val in [('使用開始日','2020年1月3日'),('備考',original['fields']['備考'].replace('1月1日','1月2日'))]:
            self.new=deepcopy(original);self.new['fields'][key]=val
            with self.assertRaises(ValueError):self.apply()
    def test_refuse_other_address(self):
        self.new['fields']['開設場所']='東京都千代田区4-5-6'
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_old_page_without_change(self):
        self.old['fields']['備考']='※この風景印は2020年1月1日をもって廃止いたしました※'
        with self.assertRaises(ValueError):self.apply()
    def partial_notice(self):
        self.old['fields']['備考']+=' 最終押印日は2020年1月1日です。'
        self.cat['marks'][0].update(retired_fact(self.old,as_of='2026-12-28'))
        self.new['fields']['備考']='新規で使用する風景印のデザインを掲載します。 それに伴い、現在使用している風景印は1月1日(水)で廃止します。'
    def test_partial_date_with_confirmed_next_day(self):
        self.partial_notice()
        c,p,r=self.apply()
        self.assertEqual(c['marks'][1]['start'],'2020-01-02')
        self.assertEqual(c['marks'][0],self.cat['marks'][0])
    def test_partial_date_refuses_conflict(self):
        self.partial_notice()
        self.new['fields']['備考']=self.new['fields']['備考'].replace('1月1日','1月2日')
        with self.assertRaises(ValueError):self.apply()
    def test_partial_date_refuses_gap(self):
        self.partial_notice()
        self.new['fields']['使用開始日']='2020年1月3日'
        with self.assertRaises(ValueError):self.apply()
    def test_partial_date_refuses_unconfirmed_end(self):
        self.partial_notice()
        self.old['fields']['備考']=self.old['fields']['備考'].replace(' 最終押印日は2020年1月1日です。','')
        self.cat['marks'][0].update(retired_fact(self.old,as_of='2026-12-28'))
        with self.assertRaises(ValueError):self.apply()
    def test_malformed_year_not_corrected(self):
        self.partial_notice()
        self.new['fields']['備考']=self.new['fields']['備考'].replace('1月1日','220年1月1日')
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_same_image(self):
        self.new['image_urls']=self.old['image_urls']
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_current_duplicate(self):
        self.cat['marks'].append(dict(id='existing',kind='風景印',name='試験町郵便局',pref='東京都',address='東京都千代田区3-4-5'))
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_unverified_predecessor(self):
        self.baseline['prefecture_ids']['13']=[1]
        with self.assertRaises((ValueError,KeyError)):self.apply()
if __name__=='__main__':unittest.main()
