import unittest
from audit_landscape_coverage import audit
from stage_landscape import ROOT


def src(i):
    return ROOT + 'detail.php?id=' + str(i)


class CoverageTest(unittest.TestCase):
    def test_initial_and_later_holds_accounted_for(self):
        baseline={'prefecture_ids': {str(i): [i] for i in range(1,48)}}
        progress={'verified_pages': {}, 'pending_review':[{'source':src(2),'reason':'new'}]}
        original={'pending_review':[{'source':src(1),'reason':'old'}, {'source':src(2),'reason':'prior'}, {'source':src(3),'reason':'resolved'}]}
        catalog={'marks':[{'id':str(i),'kind':'風景印','source':src(i)} for i in range(3,48)]}
        result=audit(catalog,baseline,progress,original)
        self.assertEqual(result['indexed_published_detail_urls'],45)
        self.assertEqual(result['indexed_held_detail_urls'],2)
        self.assertEqual(result['held_reasons'],{'new':1,'old':1})
        self.assertTrue(result['all_indexed_details_accounted_for'])
        self.assertFalse(result['official_index_traversal_complete'])

    def test_unaccounted_is_not_mistaken_for_hold_or_small_mark(self):
        baseline={'prefecture_ids':{str(i):[i] for i in range(1,48)}}
        progress={'verified_pages':{},'pending_review':[]}
        catalog={'marks':[{'kind':'風景印','source':src(i)} for i in range(2,48)]+[{'kind':'小型印','source':src(1)}]}
        result=audit(catalog,baseline,progress,{'pending_review':[]})
        self.assertEqual(result['unaccounted_sources'],[src(1)])
        self.assertFalse(result['all_indexed_details_accounted_for'])


if __name__=='__main__':
    unittest.main()
