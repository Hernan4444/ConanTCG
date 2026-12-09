import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import conan_cartas


def valid_deck():
    return "partner: P001\ncase: 0104\n" + "".join(
        f"{i:04d} x3\n" for i in range(1, 14)
    ) + "0020 x1\n"


class DeckTests(unittest.TestCase):
    def test_independent_generation_and_catalog_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "decks").mkdir()
            (root / "decks" / "Deck.txt").write_text(valid_deck(), encoding="utf-8")
            (root / "Cartas sueltas.txt").write_text("0099\n", encoding="utf-8")
            ids, decks = conan_cartas.read_inputs(root)
            self.assertIn("0099", ids)
            self.assertEqual(decks["Deck"]["partner"], "P001")
            self.assertEqual(decks["Deck"]["case"], "0104")
            self.assertEqual(decks["Deck"]["cards"]["0001"], 3)
            self.assertEqual(sum(decks["Deck"]["cards"].values()), 40)
            with patch.object(conan_cartas, "find_card", side_effect=AssertionError("network")):
                self.assertEqual(conan_cartas.main(["--directorio", directory, "--actualizar-mazos"]), 0)
            self.assertEqual(json.loads((root / "docs" / "decks.json").read_text(encoding="utf-8")), decks)
            row = conan_cartas.card_row({"card_id": "0001"}, {})
            row["mazos"] = ["Deck"]
            row["copias"] = {"Deck": 3}
            catalog = root / "docs" / "cartas.json"
            catalog.write_text(json.dumps([row]), encoding="utf-8")
            cards = conan_cartas.load_cards(catalog)
            conan_cartas.write_cards(catalog, cards)
            saved = json.loads(catalog.read_text(encoding="utf-8"))[0]
            self.assertNotIn("mazos", saved)
            self.assertNotIn("copias", saved)
            self.assertEqual(saved["card_id"], "0001")

    def test_invalid_decks_do_not_replace_existing_json(self):
        invalid = [
            valid_deck().replace("partner: P001\n", ""),
            valid_deck() + "case: 0105\n",
            valid_deck().replace("0020 x1", "0020 x2"),
            valid_deck().replace("0020 x1", "0001 x1"),
            valid_deck().replace("0001 x3", "0001 x4"),
            valid_deck().replace("case: 0104", "case: P001"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "decks").mkdir()
            (root / "docs").mkdir()
            output = root / "docs" / "decks.json"
            output.write_text("unchanged", encoding="utf-8")
            deck = root / "decks" / "Deck.txt"
            for text in invalid:
                with self.subTest(text=text):
                    deck.write_text(text, encoding="utf-8")
                    self.assertEqual(conan_cartas.main(["--directorio", directory, "--actualizar-mazos"]), 1)
                    self.assertEqual(output.read_text(encoding="utf-8"), "unchanged")


if __name__ == "__main__":
    unittest.main()
