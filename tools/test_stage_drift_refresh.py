import unittest
from copy import deepcopy
from stage_drift_refresh import stage_drift,first_deadline
from stage_landscape import ROOT
def fixture():
    pref='13';src=lambda i:ROOT+'detail.php?id='+str(i)
    cat={'marks':[{'id':'old','source':src(1),'kind':'風景印','pref':'東京都','name':'旧郵便局','owned':True,'memo':'keep'},{'id':'old2','source':src(3),'kind':'風景印','pref':'東京都','name':'別郵便局','owned':False}]}
    baseline={'prefecture_ids':{pref:[1]}}
    prov={'new_sources':[src(2)]}
    progress={'index_refresh_pending':prov,'verified_pages':{pref:{'2':[3]}},'held_pages':[{'prefecture_id':pref,'page':3,'status':'first-page-changed-or-no-pagination'}],'pending_review':[]}
    man={'reconciliation_required':True,'review_only':True,'complete':True,'errors':[],'provenance':prov,'prefectures':[{'prefecture_id':pref,'source':ROOT+'result_pre.php?pref_id=13','pagination_link_present':True,'ids':[2],'baseline_ids':[1],'new_to_first_page':[2],'removed_from_first_page':[1]}]}
    rec={'source':src(2),'prefecture_ids':[pref],'headings':['試験郵便局'],'fields':{'郵便局名':'試験郵便局','開設場所':'東京都千代田区1-2-3','使用開始日':'2027年2月10日','備考':'新規で使用する風景印のデザインを掲載します。 使用開始日の2027年2月10日(水)の日付で押印をご希望のお客さまは、2027年1月20日(水)までに必着'}}
    summ={'mode':'refresh','complete':True,'errors':0,'expected':1,'success':1}
    return [cat,baseline,progress,man,{src(2):[pref]},[rec],summ,[],{'run':2},'2026-12-26']
class Tests(unittest.TestCase):
    def test_rebase(self):
        a=fixture();c,b,g,r=stage_drift(*a)
        self.assertEqual(c['marks'][:2],a[0]['marks']);self.assertEqual(c['marks'][2]['firstDeadline'],'2027-01-20');self.assertEqual(c['marks'][2]['status'],'使用予定')
        self.assertEqual(b['prefecture_ids']['13'],[2]);self.assertEqual(g['verified_pages']['13'],{})
        self.assertEqual(g['archived_pagination'][0]['verified_pages'],{'2':[3]});self.assertEqual(g['held_pages'],[])
        self.assertNotIn('index_refresh_pending',g);self.assertEqual(a[1]['prefecture_ids']['13'],[1])
    def test_unconfirmed_stops(self):
        for case in ('missing','pref','prior','hold','baseline','source'):
            with self.subTest(case=case):
                a=fixture()
                if case=='missing':a[6]['complete']=False
                if case=='pref':a[5][0]['prefecture_ids']=['12']
                if case=='prior':a[0]['marks'].pop()
                if case=='hold':a[2]['held_pages']=[]
                if case=='baseline':a[1]['prefecture_ids']['13']=[9]
                if case=='source':a[3]['prefectures'][0]['new_to_first_page']=[5]
                with self.assertRaises(ValueError):stage_drift(*a)
    def test_ambiguous_office_remains_pending(self):
        a=fixture();a[0]['marks'][0]['name']='試験郵便局';c,b,g,r=stage_drift(*a)
        self.assertEqual(c,a[0]);self.assertEqual(len(r['pending']),1)
    def test_explicit_old_and_new_design_versions(self):
        a=fixture()
        old=a[0]['marks'][0]
        old.update(name='試験郵便局',address='東京都千代田区1丁目2-3',end='2027-01-29',abolished='2027-01-29',status='使用中')
        a[5][0]['fields']['意匠図案説明']='新しい図'
        image='https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/'
        a[5][0]['image_urls']=[image+'new.jpg']
        prev={'source':old['source'],'prefecture_ids':['13'],'headings':['試験郵便局'],'image_urls':[image+'old.jpg'],'fields':{'郵便局名':'試験郵便局','開設場所':old['address'],'使用開始日':'1979年11月1日','廃止年月日':'2027年1月29日','意匠図案説明':'旧図','備考':'※この風景印は2027年1月29日をもって廃止いたします※ 窓口での最終押印は2027年1月29日までです。'}}
        a[7]=[prev];c,b,g,r=stage_drift(*a)
        self.assertEqual(len(r['added']),1);self.assertEqual(r['added'][0]['predecessor_id'],'old');self.assertEqual(c['marks'][0],old)
        prev['image_urls']=a[5][0]['image_urls'];c,b,g,r=stage_drift(*a)
        self.assertEqual(len(r['added']),0);self.assertEqual(len(r['pending']),1)
    def test_deadline_context(self):
        self.assertEqual(first_deadline('2027年1月20日までに必着','2027-02-10','2026-12-26'),'')
if __name__=='__main__':unittest.main()
