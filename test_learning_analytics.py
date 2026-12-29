import unittest
from learning_analytics import build_dashboard
from cbt_subjects import insert_subject_scores, get_subjects, KNOWN_SUBJECTS

class AnalyticsTests(unittest.TestCase):
    def test_weighted_score_target_and_topics(self):
        data = [
            dict(title="A", subject="Matematika - SPLDV", correct=5, total=10, levels=[["Sulit",1,5]]),
            dict(title="B", subject="Matematika - Pecahan", correct=90, total=100),
            dict(title="C", subject="English", correct=7, total=10),
        ]
        result=build_dashboard(data, [], "hadziq")
        self.assertEqual(result["subjects"][0]["name"],"Bahasa Inggris")
        self.assertEqual(result["subjects"][1]["score"],86.4)
        self.assertEqual(result["progress"],50)
        self.assertEqual(result["gaps"][0]["name"],"SPLDV · Sulit")
        self.assertEqual(result["gaps"][0]["gap"],55)
    def test_mixed_not_invented(self):
        data=[dict(title="Mix",subject="Matematika, IPA",correct=7,total=10)]
        result=build_dashboard(data, [], "dzaky")
        self.assertIsNone(result["progress"])
        self.assertEqual(result["unclassified"],1)
        self.assertFalse(result["gaps"])
    def test_verified_breakdown(self):
        data=[dict(title="Mix",subject="Matematika, IPA",correct=7,total=10,subjects=[["Matematika",3,5],["IPA",4,5]])]
        result=build_dashboard(data, [], "fiori")
        self.assertEqual([s["score"] for s in result["subjects"]],[60,80])
        self.assertEqual(result["progress"],50)
        self.assertEqual(result["unclassified"],0)
    def test_incomplete_breakdown_not_counted(self):
        data=[dict(title="Mix",subject="Matematika, IPA",correct=7,total=10,subjects=[["Matematika",3,5]])]
        self.assertEqual(build_dashboard(data, [], "hazel")["assessed"],0)
    def test_zero_and_empty(self):
        result=build_dashboard([dict(title="A",subject="IPA",correct=0,total=10)], [], "hazel")
        self.assertEqual(result["subjects"][0]["gap"],75)
        self.assertEqual(result["progress"],0)
        self.assertIsNone(build_dashboard([], [], "hazel")["progress"])
    def test_subject_scoring(self):
        class Cursor:
            def __init__(self): self.calls=[]
            def execute(self, sql, args=None): self.calls.append(args)
        cur=Cursor()
        self.assertTrue(insert_subject_scores(cur, 7, {"answer_keys":["A","B","C"],"question_subjects":["Matematika","IPA","IPA"]}, ["A","C","C"]))
        self.assertEqual(cur.calls[1:],[(7,"Matematika",1,1),(7,"IPA",1,2)])
    def test_legacy_patterns_match_keys(self):
        for key, subjects in KNOWN_SUBJECTS.items():
            self.assertEqual(len(key),len(subjects))

if __name__=="__main__": unittest.main()
