import json,tempfile,unittest
from pathlib import Path
from review_index_changes import HOST,ROOT,ROBOTS,SMALL,index_url,analyze_index,review

def sample(pref='40'):
    return '<a href="detail.php?id=2">二</a><a href="detail.php?id=3">三</a><a href="https://example.com/enjoy/culture/stamp/fuke/detail.php?id=4">bad</a><a href="item.php?pref_id='+pref+'&amp;page=1">次</a>'

class IndexReview(unittest.TestCase):
    def test_first_page_change_not_retirement(self):
        r=analyze_index('40',sample(),[1,2])
        self.assertEqual(r['new_to_first_page'],[3]);self.assertEqual(r['removed_from_first_page'],[1])
        self.assertTrue(r['pagination_link_present']);self.assertTrue(r['review_only'])
        self.assertFalse(r['same_as_baseline'])
        self.assertNotIn('abolished',r)
    def test_bad_html(self):
        with self.assertRaises(ValueError):analyze_index('40','<html>error</html>',[1,2])
    def test_review_rate_and_scope(self):
        events=[]
        def get(url):
            events.append(url)
            return {ROBOTS:'User-agent: *\nCrawl-delay: 10\n',index_url('40'):sample(),SMALL:'<h1>小型印</h1>'}[url]
        with tempfile.TemporaryDirectory() as tmp:
            report=review({'prefecture_ids':['40'],'include_small':True},{'40':[1,2]},Path(tmp),get,lambda s:events.append(s))
            self.assertTrue(report['complete']);self.assertEqual(events,[ROBOTS,10,index_url('40'),10,SMALL])
            self.assertTrue((Path(tmp)/'small-index.html').exists())
    def test_robots_denied_stops(self):
        events=[]
        def get(url):
            events.append(url);return 'User-agent: *\nDisallow: /enjoy/'
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(PermissionError):review({'prefecture_ids':['40'],'include_small':True},{'40':[1]},Path(tmp),get,lambda _:None)
            self.assertEqual(events,[ROBOTS])
            self.assertFalse(json.loads((Path(tmp)/'index-review.json').read_text())['complete'])
    def test_error_stops_before_next_page(self):
        calls=[]
        def get(url):
            calls.append(url)
            if url==ROBOTS:return 'User-agent: *\n'
            raise TimeoutError('test error')
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(TimeoutError):review({'prefecture_ids':['40','46'],'include_small':True},{'40':[1],'46':[2]},Path(tmp),get,lambda _:None)
            self.assertEqual(calls,[ROBOTS,index_url('40')])
    def test_rejects_invalid_queue(self):
        for prefs in ([],['40','40'],['48'],[40]):
            with self.subTest(prefs=prefs), tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises(ValueError):review({'prefecture_ids':prefs,'include_small':True},{},Path(tmp),lambda _:self.fail('network'))
if __name__=='__main__':unittest.main()
