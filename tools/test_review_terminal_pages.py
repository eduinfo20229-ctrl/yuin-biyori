import unittest,tempfile
from pathlib import Path
from review_terminal_pages import review,ROBOTS,index_url,page_url,ROOT
class TestReview(unittest.TestCase):
    def run_case(self,next_body='',changed=False,blocked=False,held=False,overlap=0):
        calls=[];sleep=[];last=list(range(2,42)) if held else [2]
        def get(url):
            calls.append(url)
            if url==ROBOTS:return 'User-agent: *\nDisallow: /enjoy/culture/stamp/fuke/item.php' if blocked else 'User-agent: *\nDisallow:'
            if url==index_url('41'):return '<a href="item.php?pref_id=41&page=1">more</a><a href="detail.php?id='+('5' if changed else '1')+'">first</a>'
            if url==page_url('41',2):return ''.join(f'<a href="detail.php?id={i}">last</a>' for i in last)
            if url==page_url('41',3):return next_body
            raise AssertionError(url)
        with tempfile.TemporaryDirectory() as d:
            progress={'verified_pages':{'41':{'2':last}}}
            if held:progress['held_pages']=[{'prefecture_id':'41','page':3,'status':'empty-or-overlap-review','source':page_url('41',3),'count':0,'overlap':overlap}]
            r=review({'tasks':[{'prefecture_id':'41','last_verified_page':2}]},{'prefecture_ids':{'41':[1]}},progress,Path(d),get,sleep.append)
        return r,calls,sleep
    def test_empty_not_completion(self):
        r,c,s=self.run_case();self.assertEqual(r['tasks'][0]['status'],'no-detail-links-review');self.assertFalse(r['tasks'][0]['terminal_confirmed']);self.assertEqual(len(c),4);self.assertEqual(s,[8]*3)
    def test_next_data(self):
        r,_,_=self.run_case('<a href="detail.php?id=3">new</a>');self.assertEqual(r['tasks'][0]['next']['ids'],[3])
    def test_changed_stops(self):
        r,c,_=self.run_case(changed=True);self.assertEqual(r['tasks'][0]['status'],'first-page-changed');self.assertEqual(len(c),2)
    def test_exact_empty_hold_can_be_reviewed_without_detail_fetches(self):
        r,c,s=self.run_case(held=True);self.assertEqual(r['tasks'][0]['status'],'no-detail-links-review');self.assertEqual(len(c),4);self.assertEqual(s,[8]*3)
        with self.assertRaises(ValueError):self.run_case(held=True,overlap=1)
    def test_robots(self):
        with self.assertRaises(PermissionError):self.run_case(blocked=True)
if __name__=='__main__':unittest.main()
