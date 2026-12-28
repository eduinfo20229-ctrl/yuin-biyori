import unittest,tempfile
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
from stage_daily_catalog import propose
from review_landscape_updates import plan,parse_detail,classify
from review_index_changes import analyze_index
from stage_landscape import ROOT
from test_review_landscape_updates import BASE,RETIRED,CAT,URL

class DailyProposalTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.raw=Path(self.temp.name)
        (self.raw/'landscape-detail').mkdir()
        self.robots=b'User-agent: *\nDisallow: \n'
        (self.raw/'landscape-detail/robots.txt').write_bytes(self.robots)
        self.baseline={'prefecture_ids':{'13':[1]}}
        self.progress={'verified_pages':{}}
        self.report={'complete':True,'review_only':True,'errors':[],'checked_at':'2026-12-28T04:00:00+00:00','prefectures':[],'small':None}
        self.catalog={'marks':[]}
    def tearDown(self):self.temp.cleanup()
    def fixture(self,body):
        html='<a href="detail.php?id=5">x</a>'
        (self.raw/'pref-13.html').write_bytes(html.encode())
        self.report['prefectures']=[dict(analyze_index('13',html,[1]),html_sha256=sha256(html.encode()).hexdigest())]
        p=plan(self.catalog,self.baseline,self.progress,self.report,self.raw)
        self.assertEqual(len(p['tasks']),1)
        rec=parse_detail(URL,body,'13')
        (self.raw/'landscape-detail/detail-5.html').write_bytes(body.encode())
        return {'complete':True,'review_only':True,'errors':[],'plan':p,'robots_sha256':sha256(self.robots).hexdigest(),'details':[
            dict(task=p['tasks'][0],html_sha256=sha256(body.encode()).hexdigest(),
                record=dict(rec,retrieved_at='2026-12-28T04:01:00+00:00'),
                classification=classify(self.catalog,rec,'2026-12-28'))]}
    def run_stage(self,artifact):
        return propose(self.catalog,self.baseline,self.progress,self.report,self.raw,artifact)
    def test_explicit_new_addition(self):
        artifact=self.fixture(BASE);d,r=self.run_stage(artifact)
        self.assertEqual(r['eligible_changes'],1);self.assertEqual(d['marks'][0]['status'],'使用予定')
        self.assertEqual(d['marks'][0]['id'],'jp-fuke-5');self.assertFalse(d['marks'][0]['owned'])
        self.assertEqual(self.catalog,{'marks':[]})
    def test_conditions_hold(self):
        artifact=self.fixture(BASE.replace('掲載します。','掲載します。郵頼については別途確認。'))
        d,r=self.run_stage(artifact)
        self.assertEqual(d,self.catalog);self.assertEqual(r['eligible_changes'],0)
    def test_existing_abolition_exact_identity(self):
        self.catalog=deepcopy(CAT);self.catalog['marks'][0]['end']='2026-12-19'
        before=deepcopy(self.catalog);d,r=self.run_stage(self.fixture(RETIRED))
        self.assertEqual(r['eligible_changes'],1)
        self.assertEqual(d['marks'][0]['status'],'使用終了')
        self.assertEqual(d['marks'][0]['abolished'],'2026-12-20')
        self.assertEqual(d['marks'][0]['memo'],'keep');self.assertTrue(d['marks'][0]['owned'])
        self.assertEqual(self.catalog,before)
    def test_long_established_mark_resurfacing_with_explicit_retirement(self):
        self.catalog=deepcopy(CAT)
        self.catalog['marks'][0]['start']='1975-01-01'
        self.catalog['marks'][0]['end']=''
        before=deepcopy(self.catalog)
        artifact=self.fixture(RETIRED)
        self.assertEqual(artifact['plan']['tasks'][0]['reason'],'published-detail-new-to-first-page')
        d,r=self.run_stage(artifact)
        self.assertEqual(r['eligible_changes'],1)
        self.assertEqual(d['marks'][0]['id'],before['marks'][0]['id'])
        self.assertEqual(d['marks'][0]['start'],'1975-01-01')
        self.assertEqual(d['marks'][0]['end'],'2026-12-19')
        self.assertEqual(d['marks'][0]['abolished'],'2026-12-20')
        self.assertTrue(d['marks'][0]['owned'])
        self.assertEqual(d['marks'][0]['memo'],'keep')
        self.assertEqual(self.catalog,before)
    def test_conflicting_date_hold(self):
        self.catalog=deepcopy(CAT);self.catalog['marks'][0]['end']='2027-01-02'
        d,r=self.run_stage(self.fixture(RETIRED))
        self.assertEqual(d,self.catalog);self.assertEqual(r['eligible_changes'],0)
    def test_same_office_variant_hold(self):
        self.catalog=deepcopy(CAT);self.catalog['marks'][0]['source']=ROOT+'detail.php?id=6';self.catalog['marks'][0]['id']='jp-fuke-6'
        d,r=self.run_stage(self.fixture(BASE));self.assertEqual(d,self.catalog);self.assertEqual(r['eligible_changes'],0)
    def test_two_unseen_designs_same_office_both_held(self):
        html='<a href="detail.php?id=5">x</a><a href="detail.php?id=6">x</a>'
        (self.raw/'pref-13.html').write_bytes(html.encode())
        self.report['prefectures']=[dict(analyze_index('13',html,[1]),html_sha256=sha256(html.encode()).hexdigest())]
        p=plan(self.catalog,self.baseline,self.progress,self.report,self.raw)
        entries=[]
        for task in p['tasks']:
            source=task['source'];rid=source.split('=')[-1];body=BASE
            (self.raw/'landscape-detail'/('detail-'+rid+'.html')).write_bytes(body.encode())
            rec=parse_detail(source,body,'13')
            entries.append(dict(task=task,html_sha256=sha256(body.encode()).hexdigest(),record=dict(rec,retrieved_at='2026-12-28T04:01:00+00:00'),classification=classify(self.catalog,rec,'2026-12-28')))
        report={'complete':True,'review_only':True,'errors':[],'plan':p,'robots_sha256':sha256(self.robots).hexdigest(),'details':entries}
        d,r=self.run_stage(report);self.assertEqual(d,self.catalog);self.assertEqual(len(r['landscape']['held']),2)
    def test_tampering_rejected(self):
        artifact=self.fixture(BASE);artifact['details'][0]['record']['fields']['郵便局名']='別郵便局'
        with self.assertRaises(ValueError):self.run_stage(artifact)
        artifact=self.fixture(BASE);(self.raw/'landscape-detail/detail-5.html').write_text(BASE+' ')
        with self.assertRaises(ValueError):self.run_stage(artifact)
if __name__=='__main__':unittest.main()
