import unittest
from copy import deepcopy
from review_integration_variants import stage
from stage_landscape import ROOT
IMG='https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/'
def record(i,old,underline):
    name='試験郵便局(旧'+old+')'
    return {'source':ROOT+'detail.php?id='+str(i),'prefecture_ids':['13'],'headings':[name],'fields':{'郵便局名':name,'開設場所':'東京都千代田区1-2-3','使用開始日':'2012年10月1日','意匠図案説明':'山と川','備考':'統合後の旧'+old+'分は年活字の下線'+underline+'です。'},'image_urls':[IMG+str(i)+'.jpg']}
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.rec=[record(1,'試験支店','なし'),record(2,'試験郵便局','あり')]
        self.cat={'marks':[{'id':'keep','name':'別郵便局','kind':'風景印','pref':'東京都','address':'東京都千代田区9-9-9','owned':True,'memo':'keep'}]}
        self.base={'prefecture_ids':{'13':[1,2]}}
        self.progress={'verified_pages':{},'pending_review':[{'source':r['source'],'reason':'office name and heading differ'} for r in self.rec]}
    def apply(self):
        return stage(self.cat,self.base,self.progress,{'pending_review':[]},self.rec,[(1,2)],'2026-12-29')
    def test_paired_variants(self):
        c,p,r=self.apply();self.assertEqual(c['marks'][0],self.cat['marks'][0]);self.assertEqual(len(c['marks']),3);self.assertEqual([x['year_underline'] for x in r],['なし','あり']);self.assertEqual(p['pending_review'],[])
    def test_refuse_missing_distinction(self):
        self.rec[1]['fields']['備考']='統合後の旧試験郵便局分は年活字の下線なしです。'
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_duplicate_image(self):
        self.rec[1]['image_urls']=self.rec[0]['image_urls']
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_same_office_existing(self):
        self.cat['marks'].append(dict(self.cat['marks'][0],id='other',name='試験郵便局'))
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_unverified_other_version(self):
        self.rec.append(record(3,'試験郵便局','あり'))
        with self.assertRaises(ValueError):self.apply()
    def test_refuse_different_address(self):
        self.rec[1]['fields']['開設場所']='東京都千代田区8-9-1'
        with self.assertRaises(ValueError):self.apply()
if __name__=='__main__':unittest.main()
