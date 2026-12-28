import unittest
from copy import deepcopy
from review_initial_holds import review
from test_review_design_pairs import setup


class InitialHoldTest(unittest.TestCase):
    def test_verified_first_page_and_immutable_progress(self):
        catalog,progress,old,new = setup()
        initial = {'pending_review':deepcopy(progress['pending_review'])}
        progress = {'verified_pages':{},'pending_review':[]}
        links = {old['source']:['13'],new['source']:['13']}
        baseline = {'prefecture_ids':{'13':[1,2]}}
        c,p,r = review(catalog,baseline,progress,initial,links,[old,new],[])
        self.assertEqual(len(r['pair_resolutions']),1)
        self.assertEqual(c['marks'][:1],catalog['marks'])
        self.assertEqual(p['verified_pages'],progress['verified_pages'])
        self.assertEqual(p['pending_review'],progress['pending_review'])
        self.assertEqual(len(initial['pending_review']),1)
        c2,p2,r2 = review(c,baseline,p,initial,links,[old,new],[])
        self.assertEqual(c2,c)
        self.assertFalse(r2['pair_resolutions'])

    def test_removed_or_different_prefecture_not_eligible(self):
        c,p,o,n = setup()
        initial={'pending_review':deepcopy(p['pending_review'])}
        p={'verified_pages':{},'pending_review':[]}
        links={o['source']:['13'],n['source']:['13']}
        for baseline in ({'prefecture_ids':{'13':[2]}},{'prefecture_ids':{'12':[1,2]}}):
            result,_,report=review(c,baseline,p,initial,links,[o,n],[])
            self.assertEqual(result,c)
            self.assertFalse(report['pair_resolutions'])


if __name__=='__main__':
    unittest.main()
