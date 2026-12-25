import unittest
from copy import deepcopy
from verify_catalog import verify

class CatalogSafety(unittest.TestCase):
    def setUp(self):
        self.old={'marks':[{'id':'a','kind':'風景印','owned':True,'tags':'旧','memo':'保管','photo':'ref','address':'旧住所'},
                           {'id':'b','kind':'小型印','owned':False}], 'photos':[{'mark':'a'}]}
        self.new=deepcopy(self.old)
    def test_allows_official_correction_and_addition(self):
        self.new['marks'][0]['address']='新住所'
        self.new['marks'].append({'id':'c','kind':'風景印'})
        self.assertEqual(verify(self.old,self.new),(2,1))
    def test_rejects_id_removal_and_replacement(self):
        self.new['marks'][0]['id']='replacement'
        with self.assertRaisesRegex(ValueError,'existing IDs removed'):verify(self.old,self.new)
    def test_rejects_duplicate_id(self):
        self.new['marks'].append(deepcopy(self.new['marks'][0]))
        with self.assertRaisesRegex(ValueError,'Duplicate'):verify(self.old,self.new)
    def test_rejects_collection_changes(self):
        for field in ['owned','tags','memo','photo']:
            with self.subTest(field=field):
                n=deepcopy(self.old);del n['marks'][0][field]
                with self.assertRaisesRegex(ValueError,'collection field'):verify(self.old,n)
    def test_rejects_top_level_change(self):
        self.new['photos']=[]
        with self.assertRaisesRegex(ValueError,'collection field'):verify(self.old,self.new)
    def test_rejects_kind_change(self):
        self.new['marks'][0]['kind']='小型印'
        with self.assertRaisesRegex(ValueError,'kind changed'):verify(self.old,self.new)
    def test_rejects_unsupported_kind(self):
        self.new['marks'].append({'id':'c','kind':'切手'})
        with self.assertRaisesRegex(ValueError,'Unsupported'):verify(self.old,self.new)

if __name__=='__main__': unittest.main()
