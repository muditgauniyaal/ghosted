import os, pathlib, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ghosted

ANDROID = """01/12/2026, 08:59 - Messages and calls are end-to-end encrypted. No one outside of this chat can read them.
01/12/2026, 09:02 - Alex: morning! how did it go?
01/12/2026, 09:20 - Alex: also, coffee?
01/12/2026, 13:05 - Sam: haha nice
02/12/2026, 02:14 - Alex: cant sleep
second line of the same message
02/12/2026, 09:00 - Sam: <Media omitted>
"""
IOS = """[12/1/2026, 9:02:30 AM] Alex: morning!
[12/1/2026, 1:05:00 PM] Sam: haha nice
"""

class Parse(unittest.TestCase):
    def test_android_and_multiline_and_system_skip(self):
        msgs = ghosted.parse(ANDROID)
        self.assertEqual(len(msgs), 5)
        self.assertIn("second line", msgs[3]["text"])

    def test_ios_ampm(self):
        msgs = ghosted.parse(IOS, date_order="mdy")
        self.assertEqual([m["sender"] for m in msgs], ["Alex", "Sam"])
        self.assertEqual(msgs[1]["when"].hour, 13)

    def test_day_first_auto(self):
        msgs = ghosted.parse("13/12/2026, 09:02 - Alex: hi\n")
        self.assertEqual((msgs[0]["when"].day, msgs[0]["when"].month), (13, 12))

class Analyze(unittest.TestCase):
    def test_chaser_detected(self):
        r = ghosted.analyze(ghosted.parse(ANDROID))
        self.assertEqual(r["chaser"], "Alex")
        self.assertEqual(r["people"]["Alex"]["double_texts"], 1)
        self.assertEqual(r["people"]["Alex"]["night"], 1)
        self.assertEqual(r["people"]["Sam"]["media"], 1)

    def test_card_escapes_names(self):
        msgs = ghosted.parse("01/12/2026, 09:02 - <b>Alex</b>: hi\n"
                             "01/12/2026, 09:05 - Sam: yo\n")
        card = ghosted.render_card(ghosted.analyze(msgs))
        self.assertNotIn("<b>Alex</b>", card)
        self.assertTrue(card.startswith("<svg"))

class Privacy(unittest.TestCase):
    def test_no_network_or_storage_code(self):
        src = pathlib.Path(ghosted.__file__).read_text()
        for banned in ("socket", "urllib", "requests", "http.client",
                       "subprocess", "os.system", "eval(", "exec("):
            self.assertNotIn(banned, src, f"privacy promise broken: {banned}")

if __name__ == "__main__":
    unittest.main()
