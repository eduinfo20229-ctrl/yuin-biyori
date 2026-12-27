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

    def test_old_description_missing_requires_explicit_old_design_change(self):
        c,p,o,n=setup();o['fields'].pop('意匠図案説明')
        a,b,r=stage_pairs(c,p,[o,n])
        self.assertEqual(a,c);self.assertFalse(r)
        o['fields']['備考']+=' 図案改正に伴い旧意匠を廃止します。'
        a,b,r=stage_pairs(c,p,[o,n])
        self.assertEqual(len(r),1);self.assertEqual(a['marks'][0],c['marks'][0])
        self.assertIn('old description omitted',r[0]['evidence'])
        self.assertEqual(b['pending_review'],[])
        n['fields'].pop('意匠図案説明')
        a,b,r=stage_pairs(c,p,[o,n])
        self.assertEqual(a,c);self.assertFalse(r)

    def explicit(self):
        c,p,o,n=setup()
        p['pending_review'][0]['reason']='end-of-use or period requires review'
        n['fields']['備考']='新デザインの風景印を掲載します。 旧デザインの風景印（現在使用している風景印）は2020年1月31日（金）で廃止します。'
        o['fields']['備考']+=' 新デザインの風景印は2020年2月3日（月）使用開始です。'
        return c,p,o,n
    def test_explicit_both_pages(self):
        c,p,o,n=self.explicit();result,nextp,report=stage_pairs(c,p,[o,n])
        self.assertEqual(result['marks'][0],c['marks'][0])
        self.assertEqual(result['marks'][1]['start'],'2020-02-03')
        self.assertEqual(len(report),1)
        self.assertEqual(nextp['pending_review'],[])
    def date_only(self):
        c,p,o,n=setup()
        o['fields'].pop('備考');o['fields'].pop('意匠図案説明')
        n['fields']['使用開始日']='2020年2月1日'; n['fields'].pop('備考')
        from stage_landscape import facts
        c={'marks':[dict(facts(n)[0],owned=True,memo='keep',photo='keep',tags='keep')]}
        p['pending_review']=[{'source':o['source'],'reason':'end-of-use or period requires review'}]
        return c,p,o,n
    def test_date_only_retired_predecessor(self):
        c,p,o,n=self.date_only();a,b,r=stage_pairs(c,p,[o,n])
        self.assertEqual(a['marks'][0],c['marks'][0]);self.assertEqual(len(r),1)
        self.assertEqual(a['marks'][1]['abolished'],'2020-01-31')
        self.assertEqual(a['marks'][1]['start'],'');self.assertEqual(a['marks'][1]['end'],'')
        self.assertEqual(a['marks'][1]['status'],'使用終了');self.assertEqual(b['pending_review'],[])
    def test_date_only_refuses_ambiguity(self):
        for case in ('same_image','missing_image','conflict','different_address','different_start','unknown_image','unverified','extra_version','wrong_catalog_date','future'):
            with self.subTest(case=case):
                c,p,o,n=self.date_only()
                if case=='same_image':o['image_urls']=n['image_urls']
                if case=='missing_image':o['image_urls']=[]
                if case=='conflict':o['fields']['使用開始日']='2020年1月31日'
                if case=='different_address':o['fields']['開設場所']='東京都千代田区2-3'
                if case=='different_start':o['fields']['廃止年月日']='2020年1月30日'
                if case=='unknown_image':n['fields'].pop('意匠図案説明')
                if case=='unverified':p['verified_pages']['13']['2']=[1]
                if case=='extra_version':c['marks'].append(dict(c['marks'][0],id='other',source=ROOT+'detail.php?id=8'))
                if case=='wrong_catalog_date':c['marks'][0]['start']='2020-02-02'
                if case=='future':o['fields']['廃止年月日']='2099年1月1日'
                a,b,r=stage_pairs(c,p,[o,n])
                self.assertEqual(a,c);self.assertEqual(b['pending_review'],p['pending_review']);self.assertEqual(r,[])
    def test_explicit_refuses_unconfirmed(self):
        for case in ('different_old_date','no_old_start','wrong_old_start','no_new_announcement','new_retired','extra_cancellation','same_image','different_address'):
            with self.subTest(case=case):
                c,p,o,n=self.explicit()
                if case=='different_old_date':n['fields']['備考']=n['fields']['備考'].replace('1月31日','1月30日')
                if case=='no_old_start':o['fields']['備考']=o['fields']['備考'].split(' 新デザイン')[0]
                if case=='wrong_old_start':o['fields']['備考']=o['fields']['備考'].replace('2月3日','2月4日')
                if case=='no_new_announcement':n['fields']['備考']=n['fields']['備考'].split('。',1)[1]
                if case=='new_retired':n['fields']['備考']+=' この新図案は廃止します。'
                if case=='extra_cancellation':n['fields']['備考']+=' 現在使用している風景印は2020年2月1日で廃止します。'
                if case=='same_image':n['image_urls']=o['image_urls']
                if case=='different_address':n['fields']['開設場所']='東京都千代田区3-4'
                a,b,r=stage_pairs(c,p,[o,n])
                self.assertEqual(a,c);self.assertFalse(r);self.assertEqual(b['pending_review'],p['pending_review'])

if __name__=='__main__': unittest.main()
