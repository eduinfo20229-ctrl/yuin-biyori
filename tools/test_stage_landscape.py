import unittest
from stage_landscape import stage, ROOT

def record(id=42, start="2020年1月2日", note="", address="〒100-0001 東京都千代田区1-2-3"):
    return {"source":ROOT+f"detail.php?id={id}","headings":["試験郵便局"],"prefecture_ids":["13"],
            "fields":{"郵便局名":"試験郵便局","開設場所":address,"使用開始日":start,"備考":note}}

def legacy(**kw):
    return dict({"id":"legacy-42","name":"試験郵便局","kind":"風景印","pref":"東京都",
                 "start":"2020-01-02","source":ROOT+"result_pre.php?pref_id=13","owned":True,
                 "memo":"保存必須","photo":"保存必須","tags":"既存タグ"}, **kw)

class StageTests(unittest.TestCase):
    def test_unknown_date(self):
        result, report = stage({"marks":[]}, [record(start="2003年12月31日",note="使用開始日は不明です。")])
        self.assertEqual(result["marks"][0]["start"],"")
        self.assertEqual(result["marks"][0]["status"],"不明")
        self.assertEqual(report["counts"]["added"],1)
    def test_legacy_identity_and_personal_data(self):
        original={"marks":[legacy()],"photos":[{"markId":"legacy-42"}]}
        result, report = stage(original,[record()])
        self.assertEqual(report["counts"]["updated"],1)
        row=result["marks"][0]
        self.assertEqual(row["id"],"legacy-42")
        for k in ("owned","memo","photo","tags"): self.assertEqual(row[k],original["marks"][0][k])
        self.assertEqual(result["photos"],original["photos"])
        self.assertNotIn("address",original["marks"][0])
    def test_ambiguous_legacy_quarantined(self):
        original={"marks":[legacy(start="")]}
        result, report=stage(original,[record()])
        self.assertEqual(result,original)
        self.assertEqual(report["counts"]["review"],1)
    def test_date_conflict(self):
        original={"marks":[legacy(id="jp-fuke-42",source=ROOT+"detail.php?id=42")]}
        result, report=stage(original,[record(start="2021年1月2日")])
        self.assertEqual(result,original)
        self.assertEqual(report["counts"]["review"],1)
    def test_distinct_old_and_new_designs_preserved(self):
        original={"marks":[legacy(id="jp-fuke-41",source=ROOT+"detail.php?id=41")]}
        result, report=stage(original,[record(start="2021年1月2日")])
        self.assertEqual(report["counts"]["added"],1)
        self.assertEqual(result["marks"][0],original["marks"][0])
    def test_invalid_source_or_prefecture(self):
        rec=record();rec["source"]="https://example.com/detail.php?id=42"
        rec2=record();rec2["prefecture_ids"]=["12"]
        result,report=stage({"marks":[]},[rec,rec2])
        self.assertEqual(result["marks"],[])
        self.assertEqual(report["counts"]["review"],2)
    def test_address_conflict(self):
        original={"marks":[legacy(id="jp-fuke-42",source=ROOT+"detail.php?id=42",address="東京都千代田区12-3")]}
        result,report=stage(original,[record()])
        self.assertEqual(result,original)
        self.assertEqual(report["counts"]["review"],1)
    def test_duplicate_prefecture_only(self):
        result,report=stage({"marks":[]},[record(address="〒100-0001 東京都東京都千代田区1-2-3")])
        self.assertEqual(result["marks"][0]["address"],"東京都千代田区1-2-3")
        orig={"marks":[legacy(id="jp-fuke-42",source=ROOT+"detail.php?id=42",address="東京都東京都千代田区1-2-3")]}
        result,report=stage(orig,[record()])
        self.assertEqual(report["counts"]["updated"],1)
        self.assertEqual(result["marks"][0],dict(orig["marks"][0], address="東京都千代田区1-2-3"))
        result,report=stage(orig,[record(address="東京都新宿区1-2-3")])
        self.assertEqual(result,orig)
        self.assertEqual(report["counts"]["review"],1)
    def test_abolition_needs_review(self):
        for field in ("廃止日","廃止年月日","最終使用日"):
            with self.subTest(field=field):
                rec=record();rec["fields"][field]="2026年1月1日"
                result,report=stage({"marks":[]},[rec])
                self.assertEqual(result["marks"],[])
                self.assertEqual(report["counts"]["review"],1)
    def test_publication_date_is_not_first_use(self):
        rec=record(note="使用開始年月日はHP掲載日です。使用開始日は平成2年3月30日です。")
        a,b=stage({"marks":[]},[rec]);self.assertEqual(a["marks"],[]);self.assertEqual(b["counts"]["review"],1)
if __name__=="__main__":
    unittest.main()
