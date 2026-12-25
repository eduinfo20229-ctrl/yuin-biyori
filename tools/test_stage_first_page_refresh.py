import unittest
from copy import deepcopy
from stage_first_page_refresh import stage_refresh
from stage_landscape import ROOT
SRC=ROOT+'detail.php?id=2'
def fixture():
    base={'prefecture_ids':{'13':[1]}}
    provenance={'run':1,'artifact':2,'new_sources':[SRC]}
    progress={'index_refresh_pending':provenance,'verified_pages':{'13':{}},'pending_review':[]}
    manifest={'complete':True,'review_only':True,'errors':[],'provenance':provenance,'prefectures':[{'prefecture_id':'13','ids':[2],'baseline_ids':[1],'new_to_first_page':[2],'pagination_link_present':True}]}
    links={SRC:['13']}
    rec={'source':SRC,'prefecture_ids':['13'],'headings':['試験郵便局'],'fields':{'郵便局名':'試験郵便局','開設場所':'東京都千代田区1-2-3','使用開始日':'2027年1月1日','備考':'新規で使用する風景印のデザインを掲載します。'}}
    catalog={'marks':[{'id':'old','kind':'風景印','name':'別郵便局','pref':'東京都','source':ROOT+'detail.php?id=1','owned':True,'memo':'keep'}]}
    summary={'mode':'refresh','complete':True,'errors':0,'success':1,'expected':1}
    return catalog,base,progress,manifest,links,[rec],summary
class RefreshTests(unittest.TestCase):
    def test_safe_refresh(self):
        args=fixture();catalog,base,progress,report=stage_refresh(*args,'2026-12-25')
        self.assertEqual(catalog['marks'][0],args[0]['marks'][0])
        self.assertEqual(catalog['marks'][1]['status'],'使用予定')
        self.assertEqual(base['prefecture_ids']['13'],[2])
        self.assertEqual(args[1]['prefecture_ids']['13'],[1])
        self.assertNotIn('index_refresh_pending',progress)
    def test_fail_closed(self):
        for case in ('missing','bad_pref','conflicting_office','later_pages','baseline_changed','bad_manifest'):
            with self.subTest(case=case):
                a=list(fixture())
                if case=='missing':a[6]['complete']=False
                if case=='bad_pref':a[5][0]['prefecture_ids']=['12']
                if case=='conflicting_office':a[0]['marks'][0]['name']='試験郵便局'
                if case=='later_pages':a[2]['verified_pages']['13']['2']=[3]
                if case=='baseline_changed':a[1]['prefecture_ids']['13']=[4]
                if case=='bad_manifest':a[3]['complete']=False
                with self.assertRaises(ValueError):stage_refresh(*a,'2026-12-25')
if __name__=='__main__':unittest.main()
