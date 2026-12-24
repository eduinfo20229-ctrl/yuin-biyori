import copy
import unittest
from review_paged_batch import review
from stage_landscape import ROOT

def fixtures():
    source=ROOT+'detail.php?id=42'
    catalog={'marks':[{'id':'old','name':'旧郵便局','kind':'風景印','pref':'東京都','owned':True,'memo':'keep','source':ROOT+'detail.php?id=1'}],'photos':[{'mark':'old'}]}
    first={'13':[1]}
    progress={'verified_pages':{},'pending_review':[]}
    queue={'tasks':[{'prefecture_id':'13','page':2}],'max_details':40}
    pagination={'tasks':[{'prefecture_id':'13','page':2,'status':'collected','source':ROOT+'item.php?pref_id=13&page=2','count':1,'overlap':0,'new_details':1,'ids':[42]}]}
    links={source:['13']}
    records=[{'source':source,'headings':['試験郵便局'],'prefecture_ids':['13'],'fields':{'郵便局名':'試験郵便局','開設場所':'東京都千代田区1-2-3','使用開始日':'2020年1月1日'}}]
    summary={'mode':'batch','complete':True,'errors':0,'expected':1,'success':1}
    return [catalog,first,progress,queue,pagination,links,records,summary,1,2]
class BatchReview(unittest.TestCase):
    def test_preserves_data_and_records_page(self):
        f=fixtures();original=copy.deepcopy(f[0]);c,p,r=review(*f)
        self.assertEqual(c['marks'][0],original['marks'][0])
        self.assertEqual(c['photos'],original['photos'])
        self.assertEqual(f[0],original)
        self.assertEqual(p['verified_pages']['13']['2'],[42])
        self.assertEqual(r['counts']['added'],1)
    def test_incomplete_stops(self):
        f=fixtures();f[7]['complete']=False
        with self.assertRaises(ValueError):review(*f)
    def test_wrong_prefecture_stops(self):
        f=fixtures();f[6][0]['prefecture_ids']=['12']
        with self.assertRaises(ValueError):review(*f)
    def test_overlapping_page_stops(self):
        f=fixtures();f[1]['13']=[42]
        with self.assertRaises(ValueError):review(*f)
    def test_bad_source_stops(self):
        f=fixtures();f[4]['tasks'][0]['source']='https://example.com'
        with self.assertRaises(ValueError):review(*f)
    def test_empty_page_is_not_recorded_as_verified(self):
        f=fixtures();f[4]['tasks'][0]={'prefecture_id':'13','page':2,'status':'empty-or-overlap-review','count':0}
        f[5]={};f[6]=[];f[7]['expected']=f[7]['success']=0
        _,p,r=review(*f)
        self.assertNotIn('2',p['verified_pages']['13'])
        self.assertEqual(len(r['held_pages']),1)
if __name__=='__main__':unittest.main()
