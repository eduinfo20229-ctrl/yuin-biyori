import unittest
from copy import deepcopy
from review_named_variants import stage_named
from test_stage_landscape import record, legacy

def fixture():
    r=record(note='局名変更')
    r['fields']['郵便局名']='試験郵便局(旧試験支店)'
    r['headings']=[r['fields']['郵便局名']]
    r['image_urls']=['https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/42.jpg']
    return r,{'verified_pages':{'13':{'2':[42]}},'pending_review':[{'source':r['source'],'reason':'office name and heading differ'}]}

class NamedVariants(unittest.TestCase):
    def test_exact_alias_preserving_catalog(self):
        r,p=fixture()
        old={'marks':[legacy(name='別局郵便局')],'photos':[{'id':'photo'}]}
        a,b,c=stage_named(old,p,[r])
        self.assertEqual(len(c),1)
        self.assertEqual(a['marks'][:-1],old['marks'])
        self.assertEqual(a['photos'],old['photos'])
        self.assertEqual(a['marks'][-1]['name'],r['fields']['郵便局名'])
        self.assertEqual(b['pending_review'],[])
        self.assertEqual(len(p['pending_review']),1)
    def test_existing_base_held(self):
        r,p=fixture()
        old={'marks':[legacy()]}
        self.assertEqual(stage_named(old,p,[r]),(old,dict(p,resolved_named_variants=[],published_total_if_deploy_succeeds=1),[]))
    def test_conflicting_or_unverified_held(self):
        for change in ('heading','pref','date','duplicate','unverified','image','name','reason','no_change'):
            with self.subTest(change=change):
                r,p=fixture()
                if change=='heading':r['headings']=['別郵便局']
                if change=='pref':r['prefecture_ids']=['12']
                if change=='date':r['fields']['使用開始日']='不明'
                if change=='unverified':p['verified_pages']={}
                if change=='image':r['image_urls']=['https://example.com/img.jpg']
                if change=='name':r['headings']=['不明名称'];r['fields']['郵便局名']='不明名称'
                if change=='reason':p['pending_review'][0]['reason']='other'
                if change=='no_change':r['fields']['備考']=''
                a,b,c=stage_named({'marks':[]},p,[r,r] if change=='duplicate' else [r])
                self.assertFalse(c)
                self.assertEqual(b['pending_review'],p['pending_review'])
    def test_retired_branch(self):
        r,p=fixture()
        r['fields']['郵便局名']='試験郵便局駅分室'
        r['headings']=[r['fields']['郵便局名']]
        r['fields']['備考']='※この風景印は2021年1月2日をもって廃止いたしました※'
        r['fields']['廃止年月日']='2021年1月2日'
        a,b,c=stage_named({'marks':[]},p,[r])
        self.assertEqual(len(c),1)
        self.assertEqual(a['marks'][0]['status'],'使用終了')
        self.assertEqual(a['marks'][0]['abolished'],'2021-01-02')
if __name__=='__main__':unittest.main()
