import unittest

from speech_edit_engine.takes import detect_paragraph_repeats, scan_repeated_ngrams


class TestRepeatScanner(unittest.TestCase):
    def test_scan_repeated_ngrams_detects_mixed_take_overlap(self):
        words = [
            {"raw_text": "kitchen", "rec_in": 0},
            {"raw_text": "table", "rec_in": 30},
            {"raw_text": "And", "rec_in": 60},
            {"raw_text": "Stolas", "rec_in": 90},
            {"raw_text": "shows", "rec_in": 120},
            {"raw_text": "her", "rec_in": 150},
            {"raw_text": "all", "rec_in": 180},
            {"raw_text": "his", "rec_in": 210},
            {"raw_text": "little", "rec_in": 240},
            {"raw_text": "And", "rec_in": 270},
            {"raw_text": "Stolas", "rec_in": 300},
            {"raw_text": "shows", "rec_in": 330},
            {"raw_text": "her", "rec_in": 360},
            {"raw_text": "all", "rec_in": 390},
            {"raw_text": "his", "rec_in": 420},
            {"raw_text": "little", "rec_in": 450},
            {"raw_text": "tricks.", "rec_in": 480},
        ]
        hits = scan_repeated_ngrams(words, n=3, max_word_dist=20, record_fps=60.0)
        self.assertTrue(any(h["ngram"] == "and stolas shows" for h in hits))

    def test_detect_paragraph_repeats_catches_multi_take_restart(self):
        takes = [
            {"take_id": "T_0027", "norm_text": "and that is the hero select"},
            {"take_id": "T_0028", "norm_text": "in the damage row weve got an unusually nice comparison between genji and shion"},
            {"take_id": "T_0029", "norm_text": "genji was already doing well before season six"},
            {"take_id": "T_0030", "norm_text": "shion got a weapon buff that changes some actual damage breakpoints"},
            {"take_id": "T_0031", "norm_text": "her kira pistols went from thirty five to thirty eight damage per instance"},
            {"take_id": "T_0032", "norm_text": "with two hundred fifty health thats seven damage instances instead of eight"},
            {"take_id": "T_0033", "norm_text": "that last attack is sometimes the one you dont get to make"},
            {"take_id": "T_0034", "norm_text": "the target gets behind a wall or somebody heals them"},
            {"take_id": "T_0035", "norm_text": "shions early win rate went from just over forty nine to fifty two and a half"},
            {"take_id": "T_0036", "norm_text": "despite reduction to joyrides knockback"},
            {"take_id": "T_0037", "norm_text": "in the damage roll weve got an unusually nice comparison between genji and shion"},
            {"take_id": "T_0038", "norm_text": "shion got a weapon buff that changes some actual damage breakpoints"},
            {"take_id": "T_0039", "norm_text": "her kira pistols went from thirty five to thirty eight damage per instance"},
            {"take_id": "T_0040", "norm_text": "that last attack is sometimes the one you dont get to make"},
            {"take_id": "T_0041", "norm_text": "the target gets behind a wall or somebody heals them"},
        ]
        repeats = detect_paragraph_repeats(takes)
        self.assertEqual(len(repeats), 1)
        self.assertEqual(repeats[0]["type"], "multi_take_paragraph_repeat")
        self.assertIn("T_0028", repeats[0]["first_span_take_ids"])
        self.assertIn("T_0037", repeats[0]["repeat_span_take_ids"])

    def test_detect_paragraph_repeats_ignores_distinct_takes(self):
        takes = [
            {"take_id": "T_0001", "norm_text": "winston has a weaker bubble that takes longer to come back"},
            {"take_id": "T_0002", "norm_text": "hazard weapon is less lethal and blizzard fixed an oversized hit area"},
            {"take_id": "T_0003", "norm_text": "reinhardt lost his hammer knockback which hurts displacement"},
        ]
        self.assertEqual(detect_paragraph_repeats(takes), [])


if __name__ == "__main__":
    unittest.main()
