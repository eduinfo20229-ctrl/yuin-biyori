import unittest
from copy import deepcopy
from hashlib import sha256
from stage_auto_small_index import propose
from stage_small_index import SOURCE
from test_stage_small_index import HTML

NORMAL=HTML.replace('初日印は2026年12月31日到着分まで','特になし')
class AutoSmallTests(unittest.TestCase):
    def setUp(self):
        self.old={'marks':[{'id':'existing','kind':'風景印','owned':True,'photo':'keep','memo':'keep'}]}
    def review(self,html,old=None):
        r={'review_only':True,'complete':True,'errors':[],'checked_at':'2026-12-28T04:00:00+00:00',
           'small':{'source':SOURCE,'review_only':True,'html_sha256':sha256(html.encode()).hexdigest()}}
        return propose(self.old if old is None else old,html,r)
    def test_strict_new_addition_and_idempotent(self):
        orig=deepcopy(self.old);d,r=self.review(NORMAL)
        self.assertEqual(self.old,orig);self.assertEqual(d['marks'][0],orig['marks'][0])
        self.assertEqual(len(r['eligible_additions']),1)
        self.assertEqual(d['marks'][1]['address'],'東京都千代田区1-2-3')
        self.assertFalse(d['marks'][1]['owned'])
        same,r2=self.review(NORMAL,d)
        self.assertEqual(same,d);self.assertEqual(r2['already_matched'],1)
    def test_deadline_or_offsite_holds(self):
        for html,why in ((HTML,'conditions-or-deadline-require-review'),(NORMAL.replace('<td>試験郵便局</td>','<td>別会場</td>'),'not-explicitly-single-office')):
            d,r=self.review(html);self.assertEqual(d,self.old);self.assertEqual(r['held'][0]['reason'],why)
    def test_existing_variant_change_never_overwrites(self):
        d,_=self.review(NORMAL)
        for html,why in ((NORMAL.replace('2027年03月30日','2027年03月31日'),'published-period-differs'),(NORMAL.replace('2027年01月06日','2027年01月07日'),'possible-period-or-design-variant')):
            same,r=self.review(html,d);self.assertEqual(same,d);self.assertEqual(r['held'][0]['reason'],why)
    def test_ambiguous_address(self):
        for a in ('東京都東京都千代田区1-2-3','東京都千代田区1-2-3、別館4','東京都千代田区','東京都1-2-3'):
            d,r=self.review(NORMAL.replace('東京都千代田区1-2-3',a))
            self.assertEqual(d,self.old);self.assertEqual(r['held'][0]['reason'],'ambiguous-address')
    def test_unverified_snapshot_rejected(self):
        r={'review_only':True,'complete':True,'errors':[],'small':{'source':SOURCE,'review_only':True,'html_sha256':'wrong'}}
        with self.assertRaises(ValueError):propose(self.old,NORMAL,r)
    def test_daily_limit(self):
        html=''.join(NORMAL.replace('試験郵便局',f'試験{i}郵便局').replace('試験記念',f'記念{i}') for i in range(11))
        d,r=self.review(html);self.assertEqual(len(r['eligible_additions']),10);self.assertEqual(r['held'][0]['reason'],'daily-addition-limit')
if __name__=='__main__':unittest.main()
