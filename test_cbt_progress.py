import unittest
from cbt_progress import attach_progress, progress_for_attempt, LEGACY_TITLE

def package(i,title,count=20,integrated=True):
    return {"id":i,"title":title,"question_count":count,"integrated":integrated}
def attempt(i,title,c,n,subjects=(),levels=()):
    return {"exam_id":i,"title":title,"correct":c,"total":n,"subjects":subjects,"levels":levels}

class ProgressTests(unittest.TestCase):
    def test_threshold_and_unknown(self):
        self.assertEqual(progress_for_attempt(None)["kind"],"new")
        self.assertEqual(progress_for_attempt(attempt("a","A",15,20,[(15,20)]))["kind"],"passed")
        self.assertEqual(progress_for_attempt(attempt("a","A",14,20))["kind"],"remedial")
        self.assertEqual(progress_for_attempt(attempt("a","A",15,20))["kind"],"passed_total")
        self.assertEqual(progress_for_attempt(attempt("a","A",1,0))["kind"],"unknown")
    def test_failing_breakdown_needs_remedial_even_when_total_passes(self):
        self.assertEqual(progress_for_attempt(attempt("a","A",16,20,[(6,10),(10,10)]))["kind"],"remedial")
        self.assertEqual(progress_for_attempt(attempt("a","A",16,20,[(16,20)],[(6,10),(10,10)]))["kind"],"remedial")
    def test_partial_breakdown_not_used(self):
        self.assertEqual(progress_for_attempt(attempt("a","A",16,20,[(5,10)]))["kind"],"passed_total")
    def test_same_title_new_attempts_do_not_mix(self):
        p=[package("a","A"),package("b","A")]
        attach_progress(p,[attempt("a","A",19,20,[(19,20)]),attempt("b","A",10,20)],"hadziq")
        self.assertEqual([x["progress"]["kind"] for x in p],["passed","remedial"])
    def test_latest_attempt_and_rename(self):
        p=[package("a","Renamed")]
        attach_progress(p,[attempt("a","Old",10,20),attempt("a","Old",20,20)],"hadziq")
        self.assertEqual(p[0]["progress"]["score"],50)
    def test_legacy_title_matches_only_unique_and_same_count(self):
        p=[package("a","A"),package("b","B",10),package("c","C"),package("d","C"),package("e","E",integrated=False)]
        attach_progress(p,[attempt(None,"A",15,20),attempt(None,"B",16,20),attempt(None,"C",15,20)],"hadziq")
        self.assertEqual([x["progress"]["kind"] for x in p],["passed_total","unknown","unknown","unknown","untracked"])
    def test_reserved_legacy_match(self):
        l=[{"key":"trensains"}]
        attach_progress([], [attempt(None,LEGACY_TITLE,38,50)],"hadziq",l)
        self.assertEqual(l[0]["progress"]["kind"],"passed_total")
        p=[package("a",LEGACY_TITLE,50)]
        attach_progress(p,[attempt(None,LEGACY_TITLE,38,50)],"hadziq",l)
        self.assertEqual(p[0]["progress"]["kind"],"unknown")
        self.assertEqual(l[0]["progress"]["kind"],"unknown")

if __name__=="__main__": unittest.main()
