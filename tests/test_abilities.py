import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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

    def test_extracts_and_translates_card_name(self):
        card = {"card_id": "0119", "title": "怪盗キッド"}
        row = conan_cartas.card_row(card, {"怪盗キッド": "Kaito Kid"})
        self.assertEqual(row["name"], "怪盗キッド")
        self.assertEqual(row["name_en"], "Kaito Kid")

    def test_old_records_and_unchanged_translations_are_preserved(self):
        card = {"card_id": "0121", "feature": "通常", "hirameki": "ヒラメキ"}
        previous = conan_cartas.card_row(card, {"通常": "Main", "ヒラメキ": "Inspiration"})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cards.json"
            legacy = {key: value for key, value in previous.items()
                      if key not in conan_cartas.EXTRA_CARD_FIELDS + conan_cartas.OPTIONAL_CARD_FIELDS}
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

    def test_stats_are_saved_without_translation_and_legacy_cards_load(self):
        source = {"card_id": "0119", "title": "怪盗キッド", "cost": "8", "ap": "7000", "lp": "2",
                  "feature": "能力"}
        old = conan_cartas.card_row({"card_id": "0119", "feature": "能力"},
                                    {"能力": "Ability"})
        for field in conan_cartas.STAT_FIELDS:
            del old[field]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "docs" / "cartas.json"
            conan_cartas.write_cards(output, {"0119": old})
            (root / "Cartas sueltas.txt").write_text("0119\n", encoding="utf-8")
            with patch.object(conan_cartas, "find_card", return_value=source), \
                    patch.object(conan_cartas, "translate_texts") as translate, \
                    patch.object(conan_cartas.time, "sleep"):
                self.assertEqual(conan_cartas.main([
                    "--directorio", str(root), "--sin-traduccion", "--actualizar-cartas"
                ]), 0)
            translate.assert_not_called()
            saved = conan_cartas.load_cards(output)["0119"]
            self.assertEqual([saved[field] for field in conan_cartas.STAT_FIELDS],
                             ["8", "7000", "2"])
            self.assertEqual(saved["card_id"], "0119")
            self.assertEqual(saved["name"], "怪盗キッド")
            self.assertEqual(saved["feature_en"], "Ability")
            self.assertFalse(any(f"{field}_en" in saved for field in conan_cartas.STAT_FIELDS))

    def test_existing_cards_are_skipped_while_new_cards_are_downloaded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "docs" / "cartas.json"
            existing = conan_cartas.card_row({"card_id": "A"}, {})
            conan_cartas.write_cards(output, {"A": existing})
            (root / "Cartas sueltas.txt").write_text("A\nB\n", encoding="utf-8")
            source = {"card_id": "B", "title": "Nueva carta"}
            with patch.object(conan_cartas, "find_card", return_value=source) as find_card, \
                    patch.object(conan_cartas.time, "sleep"):
                self.assertEqual(conan_cartas.main([
                    "--directorio", str(root), "--sin-traduccion"
                ]), 0)
            find_card.assert_called_once_with("B")
            saved = conan_cartas.load_cards(output)
            self.assertEqual(set(saved), {"A", "B"})
            with patch.object(conan_cartas, "find_card") as find_card, \
                    patch.object(conan_cartas.time, "sleep"):
                self.assertEqual(conan_cartas.main([
                    "--directorio", str(root), "--sin-traduccion"
                ]), 0)
            find_card.assert_not_called()

    def test_absent_and_invalid_stats(self):
        row = conan_cartas.card_row({"card_id": "P004", "cost": None, "ap": None, "lp": "0"}, {})
        self.assertEqual([row[field] for field in conan_cartas.STAT_FIELDS], ["", "", "0"])
        with self.assertRaises(ValueError):
            conan_cartas.card_row({"card_id": "P004", "ap": 1000}, {})
        row["lp"] = 1
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cards.json"
            path.write_text(json.dumps([row]), encoding="utf-8")
            with self.assertRaises(ValueError):
                conan_cartas.load_cards(path)


if __name__ == "__main__":
    unittest.main()
