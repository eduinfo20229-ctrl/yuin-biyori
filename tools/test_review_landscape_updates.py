import unittest,tempfile
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
from review_landscape_updates import parse_detail,classify,collect,plan,MAX_DETAILS
from review_index_changes import ROBOTS,analyze_index
from stage_landscape import ROOT
import test_reconcile_postal_index

BASE='<h1>試験郵便局</h1><dl><dt>郵便局名</dt><dd>試験郵便局</dd><dt>開設場所</dt><dd>東京都千代田区1-2-3</dd><dt>使用開始日</dt><dd>2027年1月3日</dd><dt>備考</dt><dd>新規で使用する風景印のデザインを掲載します。</dd></dl><img alt="風景印" src="/mark.jpg">'
RETIRED='<h1>試験郵便局</h1><dl><dt>郵便局名</dt><dd>試験郵便局</dd><dt>開設場所</dt><dd>東京都千代田区1-2-3</dd><dt>廃止年月日</dt><dd>2026年12月20日</dd><dt>備考</dt><dd>※この風景印は2026年12月20日をもって廃止いたしました※ 最終使用日は2026年12月19日です。</dd></dl>'
URL=ROOT+'detail.php?id=5'
DAY='2026-12-28'
CAT={'marks':[dict(id='jp-fuke-5',kind='風景印',name='試験郵便局',pref='東京都',address='東京都千代田区1-2-3',source=URL,start='2020-01-01',status='使用中',memo='keep',owned=True)]}
PLAN={'review_only':True,'checked_date_jst':DAY,'tasks':[dict(source=URL,prefecture_id='13',reason='unseen-first-page-detail')]}
REPORT={'checked_at':'2026-12-28T04:00:00+00:00','minimum_delay_seconds':8}
class LandscapeTests(unittest.TestCase):
    def test_identity_and_new_review(self):
        r=parse_detail(URL,BASE,'13')
        self.assertEqual(r['image_urls'],['https://www.post.japanpost.jp/mark.jpg'])
        x=classify({'marks':[]},r,DAY)
        self.assertEqual(x['status'],'new-detail-review')
        self.assertEqual(x['observed']['status'],'使用予定')
        self.assertEqual(classify({'marks':[dict(CAT['marks'][0],source=ROOT+'detail.php?id=6')]},r,DAY)['status'],'possible-design-variant-review')
    def test_abolition_requires_explicit_notice_and_no_mutation(self):
        old=deepcopy(CAT)
        x=classify(CAT,parse_detail(URL,RETIRED,'13'),DAY)
        self.assertTrue(x['explicit_abolition']);self.assertEqual(x['changes']['abolished']['official'],'2026-12-20')
        self.assertEqual(x['changes']['end']['official'],'2026-12-19')
        self.assertEqual(CAT,old)
        r=parse_detail(URL,RETIRED.replace('※この風景印は2026年12月20日をもって廃止いたしました※',''), '13')
        self.assertEqual(classify(CAT,r,DAY)['status'],'ambiguous-detail-review')
    def test_robots_delay_and_stop(self):
        calls=[];sleeps=[]
        def get(u):calls.append(u);return 'User-agent: *\nCrawl-delay: 12\nDisallow:' if u==ROBOTS else BASE
        with tempfile.TemporaryDirectory() as tmp:
            r=collect(CAT,PLAN,REPORT,Path(tmp),get,sleeps.append)
            self.assertTrue(r['complete']);self.assertEqual(calls,[ROBOTS,URL]);self.assertEqual(sleeps,[8,12])
            self.assertEqual(r['details'][0]['html_sha256'],sha256(BASE.encode()).hexdigest())
        calls=[]
        def blocked(u):calls.append(u);return 'User-agent: *\nDisallow: /enjoy/'
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):collect(CAT,PLAN,REPORT,Path(tmp),blocked,lambda x:None)
        self.assertEqual(calls,[ROBOTS])
    def test_no_candidates_no_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=collect(CAT,dict(PLAN,tasks=[]),REPORT,Path(tmp),lambda u:self.fail('network'),lambda x:self.fail('sleep'))
        self.assertTrue(r['complete'])
    def test_plan_uses_authenticated_index_only(self):
        fixture=test_reconcile_postal_index.ReconcileTests();fixture.setUp()
        try:
            r=plan(fixture.catalog,fixture.base,fixture.progress,fixture.report,fixture.raw)
            # The already published detail moving to the first page warrants
            # review even when the recorded dates are not recent. The previously
            # indexed, unpublished ID 4 remains held.
            self.assertEqual([x['source'] for x in r['tasks']],[URL,ROOT+'detail.php?id=3'])
            self.assertEqual([x['reason'] for x in r['tasks']],
                ['unseen-first-page-detail','published-detail-new-to-first-page'])
            fixture.catalog['marks'][0]['end']='2027-01-01'
            r=plan(fixture.catalog,fixture.base,fixture.progress,fixture.report,fixture.raw)
            self.assertEqual([x['source'] for x in r['tasks']],[URL,ROOT+'detail.php?id=3'])
            self.assertLessEqual(len(r['tasks']),MAX_DETAILS)
            # An ambiguous catalog source is not a safe recheck target.
            fixture.catalog['marks'].append(dict(fixture.catalog['marks'][0],id='duplicate-source'))
            r=plan(fixture.catalog,fixture.base,fixture.progress,fixture.report,fixture.raw)
            self.assertEqual([x['source'] for x in r['tasks']],[URL])
        finally:fixture.tearDown()

    def test_plan_prioritizes_new_details_and_preserves_limit(self):
        fixture=test_reconcile_postal_index.ReconcileTests();fixture.setUp()
        try:
            # Eight unknown details plus a long-known published detail.
            html=''.join(f'<a href="detail.php?id={i}">x</a>' for i in [3,*range(10,18)])
            fixture.report['prefectures']=[dict(analyze_index('1',html,[1,2]),
                html_sha256=fixture.save('pref-1.html',html))]
            r=plan(fixture.catalog,fixture.base,fixture.progress,fixture.report,fixture.raw)
            self.assertEqual(len(r['tasks']),MAX_DETAILS)
            self.assertTrue(all(x['reason']=='unseen-first-page-detail' for x in r['tasks']))
            self.assertEqual(len(r['deferred']),3)
            self.assertEqual(r['deferred'][-1]['reason'],'published-detail-new-to-first-page')
            self.assertEqual(r['deferred'][-1]['source'],ROOT+'detail.php?id=3')
            fixture.catalog['marks'][0]['status']='使用終了'
            r=plan(fixture.catalog,fixture.base,fixture.progress,fixture.report,fixture.raw)
            self.assertEqual(len(r['tasks']),MAX_DETAILS)
            self.assertEqual(len(r['deferred']),2)
        finally:fixture.tearDown()

if __name__=='__main__':unittest.main()
