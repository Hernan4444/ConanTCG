import json
import tempfile
import unittest
from pathlib import Path

import conan_cartas


class AbilityTests(unittest.TestCase):
    def test_extracts_and_translates_extra_abilities_independently(self):
        card = {
            "card_id": "0121",
            "feature": "通常",
            "hirameki": "ヒラメキ",
            "cut_in": "カットイン",
            "henso": "変装",
        }
        cache = {"通常": "Main", "ヒラメキ": "Inspiration", "カットイン": "Cut-in", "変装": "Disguise"}
        row = conan_cartas.card_row(card, cache)
        for field in conan_cartas.ABILITY_FIELDS:
            self.assertEqual(row[field], card[field])
            self.assertEqual(row[f"{field}_en"], cache[card[field]])

    def test_old_records_and_unchanged_translations_are_preserved(self):
        card = {"card_id": "0121", "feature": "通常", "hirameki": "ヒラメキ"}
        previous = conan_cartas.card_row(card, {"通常": "Main", "ヒラメキ": "Inspiration"})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cards.json"
            legacy = {key: value for key, value in previous.items()
                      if key not in conan_cartas.EXTRA_CARD_FIELDS}
            path.write_text(json.dumps([legacy]), encoding="utf-8")
            loaded = conan_cartas.load_cards(path)["0121"]
            row = conan_cartas.card_row(card, {}, loaded)
            self.assertEqual(row["feature_en"], "Main")
            self.assertEqual(row["hirameki_en"], "")
            self.assertEqual(conan_cartas.card_row(card, {}, previous)["hirameki_en"], "Inspiration")
            card["hirameki"] = "別の能力"
            self.assertEqual(conan_cartas.card_row(card, {}, previous)["hirameki_en"], "")

    def test_invalid_extra_field_is_rejected(self):
        card = conan_cartas.card_row({"card_id": "0121"}, {})
        card["cut_in"] = ["invalid"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cards.json"
            path.write_text(json.dumps([card]), encoding="utf-8")
            with self.assertRaises(ValueError):
                conan_cartas.load_cards(path)


if __name__ == "__main__":
    unittest.main()
