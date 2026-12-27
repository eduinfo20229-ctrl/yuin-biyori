import unittest
from copy import deepcopy
from plan_landscape_pages import plan
from review_terminal_pages import page_url

def fixture():
    base={'prefecture_ids':{str(i):list(range(i*1000,i*1000+40)) for i in range(1,48)}}
    p={'verified_pages':{},'held_pages':[]}
    return base,p

class PlanTests(unittest.TestCase):
    def test_breadth_first_and_no_repeat(self):
        b,p=fixture();p['verified_pages']['1']={'2':list(range(1040,1080))}
        q,r=plan(b,p,4)
        self.assertEqual(q,{'tasks':[{'prefecture_id':str(i),'page':2} for i in range(2,6)],'max_details':160})
        self.assertFalse(r['nationwide_complete'])
    def test_short_and_held_pages_not_repeated(self):
        b,p=fixture();p['verified_pages']['1']={'2':[1040]};p['held_pages']=[{'prefecture_id':'2','page':2}]
        q,r=plan(b,p)
        self.assertEqual(q['tasks'][0],{'prefecture_id':'3','page':2})
        self.assertEqual(r['short_page_candidates'],[{'prefecture_id':'1','last_verified_page':2,'count':1,'terminal_not_confirmed':True}])
        self.assertEqual(r['held_or_limited'][0]['prefecture_id'],'2')
    def test_reject_unsafe_progress(self):
        for case in ('gap','overlap','interrupted','bad_baseline'):
            with self.subTest(case=case):
                b,p=fixture()
                if case=='gap':p['verified_pages']['1']={'3':[1080]}
                if case=='overlap':p['verified_pages']['1']={'2':[1001]}
                if case=='interrupted':p['blocked_batch']={'run':1}
                if case=='bad_baseline':b['prefecture_ids'].pop('2')
                with self.assertRaises(ValueError):plan(b,p)
    def test_terminal_evidence_must_match_current_snapshot(self):
        b,p=fixture();p['verified_pages']['1']={'2':[1040]}
        p['confirmed_terminal_pages']={'1':{'last_verified_page':2,'first_ids':b['prefecture_ids']['1'][:],'last_ids':[1040],'next_page':3,'provenance':{'run':1}}}
        q,r=plan(b,p);self.assertEqual(len(r['confirmed_terminal_pages']),1);self.assertFalse(r['short_page_candidates'])
        b['prefecture_ids']['1'][0]=999
        q,r=plan(b,p);self.assertEqual(len(r['confirmed_terminal_pages']),0);self.assertEqual(len(r['short_page_candidates']),1)
    def test_full_page_hold_can_be_probed_and_confirmed(self):
        b,p=fixture();last=list(range(1040,1080));p['verified_pages']['1']={'2':last}
        p['held_pages']=[{'prefecture_id':'1','page':3,'status':'empty-or-overlap-review','source':page_url('1',3),'count':0,'overlap':0}]
        q,r=plan(b,p);self.assertEqual(r['held_terminal_candidates'][0]['prefecture_id'],'1')
        p['held_pages'][0]['overlap']=1
        q,r=plan(b,p);self.assertEqual(r['held_terminal_candidates'],[])
        p['held_pages']=[];p['confirmed_terminal_pages']={'1':{'last_verified_page':2,'first_ids':b['prefecture_ids']['1'],'last_ids':last,'next_page':3,'provenance':{'run':1}}}
        q,r=plan(b,p);self.assertEqual(len(r['confirmed_terminal_pages']),1);self.assertFalse(any(t['prefecture_id']=='1' for t in q['tasks']))
    def test_limit(self):
        b,p=fixture()
        for x in (0,5,True):
            with self.assertRaises(ValueError):plan(b,p,x)
if __name__=='__main__':unittest.main()
