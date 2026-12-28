import json,tempfile,unittest
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from review_index_changes import analyze_index,SMALL
from reconcile_postal_index import reconcile
from test_stage_small_index import HTML,APP

class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.raw=Path(self.temp.name)
        self.base={'prefecture_ids':{'1':[1,2]}}
        self.progress={'verified_pages':{'1':{'2':[3,4]}}}
        self.catalog={'marks':[{'id':'one','kind':'風景印','source':'https://www.post.japanpost.jp/enjoy/culture/stamp/fuke/detail.php?id=3','owned':True,'memo':'keep','photo':'original'},
                               {'id':'other','kind':'小型印','name':'試験郵便局｜試験記念','start':'2027-01-06','end':'2027-03-30','address':'東京都千代田区1-2-3'},
                               {'id':'unlisted','kind':'小型印','name':'別郵便局｜記念','start':'2027-01-01','end':'2027-01-02'}]}
        html=''.join(f'<a href="detail.php?id={i}">x</a>' for i in (2,3,4,5))
        self.report={'complete':True,'review_only':True,'errors':[],'checked_at':'2026-12-28T04:20:00+00:00',
            'prefectures':[dict(analyze_index('1',html,[1,2]),html_sha256=self.save('pref-1.html',html))],
            'small':{'source':SMALL,'review_only':True,'html_sha256':self.save('small-index.html',HTML)}}
    def tearDown(self):self.temp.cleanup()
    def save(self,name,s):
        data=s.encode();(self.raw/name).write_bytes(data);return sha256(data).hexdigest()
    def run_review(self):
        return reconcile(self.catalog,self.base,self.progress,self.report,self.raw)
    def test_separate_known_and_unknown(self):
        orig=deepcopy(self.catalog);r=self.run_review();x=r['landscape'][0]
        self.assertEqual(x['already_published'],[3])
        self.assertEqual(x['previously_indexed_unpublished'],[4])
        self.assertEqual(x['unknown_detail_ids'],[5])
        self.assertEqual(x['removed_from_first_page'],[1])
        self.assertEqual(r['small']['items'][0]['status'],'matched')
        self.assertEqual(r['small']['not_listed_active_or_upcoming'],['unlisted'])
        self.assertEqual(self.catalog,orig)
    def test_changed_end_not_overwritten(self):
        self.catalog['marks'][1]['end']='2027-03-29'
        item=self.run_review()['small']['items'][0]
        self.assertEqual(item['status'],'end-date-review')
        self.assertEqual(item['published_end'],'2027-03-29')
    def test_new_and_possible_period(self):
        self.catalog['marks'][1]['start']='2027-01-07'
        self.assertEqual(self.run_review()['small']['items'][0]['status'],'possible-period-change-review')
        self.catalog['marks'].pop(1)
        self.assertEqual(self.run_review()['small']['items'][0]['status'],'new-small-mark-review')
    def test_integrity_and_report(self):
        self.report['prefectures'][0]['new_to_first_page']=[]
        with self.assertRaises(ValueError): self.run_review()
        self.report['prefectures'][0]['new_to_first_page']=[3,4,5]
        self.save('small-index.html',HTML+' ')
        with self.assertRaises(ValueError): self.run_review()
    def test_incomplete_fails(self):
        self.report['complete']=False
        with self.assertRaises(ValueError): self.run_review()
if __name__=='__main__':unittest.main()
