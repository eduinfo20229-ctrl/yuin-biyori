import unittest,tempfile
from pathlib import Path
from hashlib import sha256
from stage_terminal_evidence import stage
from review_terminal_pages import index_url,page_url
class TestStage(unittest.TestCase):
    def run_case(self,body,damaged=False):
        with tempfile.TemporaryDirectory() as path:
            raw=Path(path);t={'prefecture_id':'41','last_verified_page':2,'status':'no-detail-links-review'}
            for name,url,html,ids in [('first',index_url('41'),'<a href="item.php?pref_id=41&page=1">more</a><a href="detail.php?id=1">first</a>',None),('last',page_url('41',2),'<a href="detail.php?id=2">last</a>',[2]),('next',page_url('41',3),body,[])]:
                b=html.encode();(raw/f'41-{name}.html').write_bytes(b);t[name]={'source':url,'sha256':sha256(b).hexdigest(),'bytes':len(b)}
                if ids is not None:t[name]['ids']=ids
            if damaged:(raw/'41-next.html').write_text('changed')
            p={'verified_pages':{'41':{'2':[2]}}}
            return stage({'prefecture_ids':{'41':[1]}},p,{'tasks':[{'prefecture_id':'41','last_verified_page':2}]},{'tasks':[t],'checked_at':'2026-12-26','complete':True,'review_only':True},raw,{'run':1})
    def test_exact_empty_template(self):
        p,r=self.run_case(' <div class="stampBlock">\n </div><!-- .stampBlock -->\n')
        self.assertEqual(r[0]['status'],'terminal-confirmed');self.assertIn('41',p['confirmed_terminal_pages'])
    def test_reject_error_or_unknown(self):
        for b in ('','<html>Error</html>','<div class="stampBlock">error</div><!-- .stampBlock -->'):
            p,r=self.run_case(b);self.assertEqual(r[0]['status'],'further-review-required');self.assertEqual(p['confirmed_terminal_pages'],{})
    def test_integrity(self):
        with self.assertRaises(ValueError):self.run_case('',damaged=True)
if __name__=='__main__':unittest.main()
