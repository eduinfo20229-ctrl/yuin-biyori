import unittest
from copy import deepcopy
from review_design_pairs import stage_pairs
from stage_landscape import ROOT
from stage_retired import retired_fact

def setup():
    old={'source':ROOT+'detail.php?id=1','headings':['試験郵便局'],'prefecture_ids':['13'],
         'image_urls':['https://www.post.japanpost.jp/kitte_hagaki/stamp/preview/img/fuke/a.jpg'],
         'fields':{'郵便局名':'試験郵便局','開設場所':'東京都千代田区1-2','廃止年月日':'2020年1月31日',
                   '備考':'※この風景印は2020年1月31日をもって廃止いたしました※','意匠図案説明':'旧図案'}}
    new=deepcopy(old);new['source']=ROOT+'detail.php?id=2';new['image_urls']=[old['image_urls'][0].replace('a.jpg','b.jpg')]
    new['fields'].pop('廃止年月日');new['fields'].update({'使用開始日':'2020年2月3日','備考':'風景印デザインを変更します。','意匠図案説明':'新図案'})
    row=dict(retired_fact(old),owned=True,memo='keep',photo='keep',tags='keep')
    catalog={'marks':[row]}
    progress={'verified_pages':{'13':{'2':[1,2]}},'pending_review':[{'source':new['source'],'reason':'possible duplicate or unconfirmed office version'}]}
    return catalog,progress,old,new

class PairTests(unittest.TestCase):
    def test_confirmed_pair(self):
        c,p,o,n=setup(); result,nextp,report=stage_pairs(c,p,[o,n])
        self.assertEqual(result['marks'][0],c['marks'][0]);self.assertEqual(len(report),1)
        self.assertEqual(result['marks'][1]['id'],'jp-fuke-2'); self.assertFalse(result['marks'][1]['owned'])
        self.assertEqual(nextp['pending_review'],[]);self.assertEqual(len(p['pending_review']),1)
        again,_,report=stage_pairs(result,nextp,[o,n]);self.assertEqual(again,result);self.assertEqual(report,[])
    def test_refuse_unclear(self):
        for case in ('same_image','missing_description','no_change','old_start','wrong_address','other_version','unverified','wrong_old_date','duplicate_record','unknown_start','different_pref'):
            with self.subTest(case=case):
                c,p,o,n=setup(); records=[o,n]
                if case=='same_image': n['image_urls']=o['image_urls']
                if case=='missing_description': n['fields'].pop('意匠図案説明')
                if case=='no_change': n['fields']['備考']='郵頼について'
                if case=='old_start': n['fields']['使用開始日']='2020年1月30日'
                if case=='wrong_address': n['fields']['開設場所']='東京都千代田区2-3'
                if case=='other_version': c['marks'].append(dict(c['marks'][0],id='other',source=ROOT+'detail.php?id=8'))
                if case=='unverified': p['verified_pages']['13']['2']=[2]
                if case=='wrong_old_date': c['marks'][0]['abolished']='2020-01-30'
                if case=='duplicate_record': records.append(deepcopy(n))
                if case=='unknown_start': n['fields']['使用開始日']='不明'
                if case=='different_pref': n['prefecture_ids']=['12']
                result,nextp,report=stage_pairs(c,p,records)
                self.assertEqual(result,c); self.assertEqual(report,[]); self.assertEqual(nextp['pending_review'],p['pending_review'])

if __name__=='__main__': unittest.main()
