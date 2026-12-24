import unittest
from stage_retired import stage_retired
from stage_landscape import ROOT
def record(last=''):
    return {'source':ROOT+'detail.php?id=42','headings':['試験郵便局'],'prefecture_ids':['13'],'fields':{'郵便局名':'試験郵便局','開設場所':'東京都千代田区1-2-3','廃止年月日':'2020年1月2日','備考':'※この風景印は2020年1月2日をもって廃止いたしました※ '+last}}
class Retirement(unittest.TestCase):
    def test_abolition_not_imputed_last_date(self):
        a,b=stage_retired({'marks':[]},[record()]);self.assertEqual(a['marks'][0]['end'],'');self.assertEqual(a['marks'][0]['abolished'],'2020-01-02');self.assertEqual(a['marks'][0]['status'],'使用終了')
    def test_explicit_last_use(self):
        a,b=stage_retired({'marks':[]},[record('最終使用日は2020年1月1日です。')]);self.assertEqual(a['marks'][0]['end'],'2020-01-01')
    def test_conflicting_record_held(self):
        a,b=stage_retired({'marks':[]},[record('最終使用日は2020年1月3日です。')]);self.assertEqual(b['counts']['review'],1);self.assertEqual(a['marks'],[])
    def test_preserves_user_data(self):
        r=record(); old={'marks':[dict(id='jp-fuke-42',source=r['source'],kind='風景印',pref='東京都',name='試験郵便局',owned=True,memo='keep',status='不明')],'photos':[{'mark':'jp-fuke-42'}]}
        a,b=stage_retired(old,[r]);self.assertEqual(a['marks'][0]['id'],'jp-fuke-42');self.assertTrue(a['marks'][0]['owned']);self.assertEqual(a['marks'][0]['memo'],'keep');self.assertEqual(a['photos'],old['photos']);self.assertEqual(b['counts']['updated'],1)
    def test_new_version_distinct(self):
        old={'marks':[dict(id='new',source=ROOT+'detail.php?id=43',kind='風景印',pref='東京都',name='試験郵便局',start='2020-01-03',owned=True)]}
        a,b=stage_retired(old,[record()]);self.assertEqual(b['counts']['added'],1);self.assertEqual(a['marks'][0],old['marks'][0])
    def test_ambiguous_version_held(self):
        old={'marks':[dict(id='old',source=ROOT+'result_pre.php?pref_id=13',kind='風景印',pref='東京都',name='試験郵便局',owned=True)]}
        a,b=stage_retired(old,[record()]);self.assertEqual(a,old);self.assertEqual(b['counts']['review'],1)
    def test_start_field_reused_as_end(self):
        r=record();r['fields']['使用開始日']='2020年1月2日';r['fields']['備考']+=' 使用開始年月日は、使用終了日を表示しています。'
        a,b=stage_retired({'marks':[]},[r]);self.assertEqual(a['marks'][0]['start'],'');self.assertEqual(a['marks'][0]['end'],'2020-01-02')
    def test_era_last_date_conflict_held(self):
        r=record('最終押印日は令和2年1月3日です。');r['fields']['使用開始日']='2020年1月2日'
        a,b=stage_retired({'marks':[]},[r]);self.assertEqual(a['marks'],[]);self.assertEqual(b['counts']['review'],1)
if __name__=='__main__': unittest.main()
