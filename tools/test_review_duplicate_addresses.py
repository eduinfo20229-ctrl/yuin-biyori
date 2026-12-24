import unittest
from copy import deepcopy
from review_duplicate_addresses import review
from stage_landscape import ROOT

class ReviewAddresses(unittest.TestCase):
    def test_verified_prefix_only(self):
        source=ROOT+'detail.php?id=1'
        row={'id':'1','name':'試験郵便局','kind':'風景印','pref':'東京都','address':'東京都東京都千代田区1-2','source':source,'owned':True,'memo':'keep','photo':'keep'}
        c={'marks':[row]};r={'source':source,'prefecture_ids':['13'],'fields':{'郵便局名':row['name'],'開設場所':'〒100-0001 東京都東京都千代田区1-2'}}
        n,a=review(c,[r]);self.assertEqual(n['marks'][0],dict(row,address='東京都千代田区1-2'));self.assertEqual(len(a),1)
        for bad in (dict(r,prefecture_ids=['12']),dict(r,source=ROOT+'detail.php?id=2'),dict(r,fields=dict(r['fields'],開設場所='東京都東京都新宿区1-2'))):
            n,a=review(c,[bad]);self.assertEqual(n,c);self.assertEqual(a,[])
        n,a=review(c,[]);self.assertEqual(n,c);self.assertEqual(a,[])
if __name__=='__main__':unittest.main()
