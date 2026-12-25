import unittest
from copy import deepcopy
from stage_small_index import stage,extract,text_has_date

HTML='''<table class="k_waku"><tr><td class="k_t">試験郵便局</td></tr>
<tr><td>使用期間:</td><td>2027年01月06日(水)〜2027年03月30日(火)</td></tr>
<tr><td>記念事項名称:</td><td>試験記念</td></tr>
<tr><td>開設場所:</td><td>試験郵便局</td></tr>
<tr><td>郵便局住所:</td><td>〒100-0001<br>東京都千代田区1-2-3</td></tr>
<tr><td>備考:</td><td>初日印は2026年12月31日到着分まで</td></tr></table>'''
APP={'office':'試験郵便局','event':'試験記念','pref':'東京都','address':'東京都千代田区1-2-3','address_evidence':['東京都千代田区1-2-3'],'start':'2027-01-06','end':'2027-03-30','firstDeadline':'2026-12-31'}

class SmallReview(unittest.TestCase):
    def test_reviewed_addition(self):
        old={'marks':[{'id':'other','kind':'風景印','owned':True,'memo':'keep'}]}
        new,report=stage(old,HTML,[APP],'2026-12-25')
        self.assertEqual(new['marks'][0],old['marks'][0]);self.assertEqual(len(report),1)
        self.assertEqual(new['marks'][1]['firstDeadline'],'2026-12-31')
        self.assertEqual(new['marks'][1]['status'],'使用予定')
        self.assertFalse(new['marks'][1]['owned'])
        with self.assertRaises(ValueError):stage(new,HTML,[APP],'2026-12-25')
    def test_reject_bad_approvals(self):
        for key,value in [('end','2027-04-01'),('address','東京都千代田区2-3-4'),('firstDeadline','2026-12-30'),('pref','大阪府')]:
            with self.subTest(key=key):
                a=dict(APP,**{key:value})
                with self.assertRaises(ValueError):stage({'marks':[]},HTML,[a],'2026-12-25')
    def test_no_partial_date_match(self):
        self.assertFalse(text_has_date('2027/1/10到着','2027-01-01'))
    def test_bad_or_duplicate_index(self):
        for text in ('<html>error</html>',HTML+HTML):
            with self.assertRaises(ValueError):extract(text)
if __name__=='__main__':unittest.main()
