import unittest
from unittest.mock import Mock
from cbt_live import overlay_live, fetch_live, touch_session, finish_session, LEGACY_KEY, LIVE_MINUTES

class LiveTests(unittest.TestCase):
    def test_overlay_preserves_prior_score(self):
        packages=[{"id":"one","progress":{"kind":"passed","score":90}},{"id":"two","progress":{"kind":"new"}}]
        overlay_live(packages,[],{"one"})
        self.assertEqual(packages[0]["progress"]["kind"],"in_progress")
        self.assertEqual(packages[0]["progress"]["score"],90)
        self.assertEqual(packages[1]["progress"]["kind"],"new")

    def test_legacy(self):
        legacy=[{"key":"trensains","progress":{"kind":"remedial"}}]
        overlay_live([],legacy,{LEGACY_KEY})
        self.assertEqual(legacy[0]["progress"]["kind"],"in_progress")

    def test_expiry_and_child_scope(self):
        cur=Mock()
        cur.fetchall.return_value=[("one",)]
        packages=[{"id":"one"},{"id":"two","progress":{"kind":"passed"}}]
        fetch_live(cur,"fiori",packages,[])
        sql,params=cur.execute.call_args.args
        self.assertIn("NOT finished",sql)
        self.assertIn("last_seen >",sql)
        self.assertEqual(params,("fiori",LIVE_MINUTES))
        self.assertEqual(packages[1]["progress"]["kind"],"passed")

    def test_heartbeat_does_not_replace_or_restart(self):
        cur=Mock(rowcount=1)
        self.assertTrue(touch_session(cur,"dzaky","one","session","heartbeat"))
        sql,params=cur.execute.call_args.args
        self.assertIn("session_id=%s AND NOT finished",sql)
        self.assertEqual(params,("dzaky","one","session"))

    def test_finish_only_matching_session(self):
        cur=Mock()
        finish_session(cur,"hazel","one","session")
        sql,params=cur.execute.call_args.args
        self.assertIn("finished=TRUE",sql)
        self.assertEqual(params,("hazel","one","session"))

    def test_start_does_not_restart_finished_same_session(self):
        cur=Mock(rowcount=0)
        self.assertFalse(touch_session(cur,"hadziq","one","session","start"))
        sql,params=cur.execute.call_args.args
        self.assertIn("OR NOT cbt_live_sessions.finished",sql)
        self.assertEqual(params,("hadziq","one","session"))

if __name__ == "__main__":
    unittest.main()
