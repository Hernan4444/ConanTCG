import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import conan_cartas
import descargar_imagenes


JPEG = b"\xff\xd8\xfftest\xff\xd9"


class ImageTests(unittest.TestCase):
    def card(self, card_id, image_url):
        card = conan_cartas.card_row({"card_id": card_id}, {}, decks=["Deck"])
        card["image_url"] = image_url
        return card

    def test_downloads_progressively_reuses_images_and_reports_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "docs" / "cartas.json"
            cards = {
                "A": self.card("A", "https://example.com/a.jpg"),
                "a": self.card("a", "https://example.com/b.jpg"),
                "C": self.card("C", "https://example.com/c.jpg"),
            }
            conan_cartas.write_cards(output, cards)
            with patch.object(descargar_imagenes, "request_bytes", side_effect=[JPEG, JPEG, b"not a jpeg"]), \
                    patch.object(descargar_imagenes.time, "sleep"):
                self.assertEqual(descargar_imagenes.download_images(output), 1)
            saved = conan_cartas.load_cards(output)
            self.assertNotEqual(saved["A"]["local_image_url"].lower(), saved["a"]["local_image_url"].lower())
            for card_id in ("A", "a"):
                self.assertEqual((output.parent / saved[card_id]["local_image_url"]).read_bytes(), JPEG)
                self.assertEqual(saved[card_id]["mazos"], ["Deck"])
            self.assertNotIn("local_image_url", saved["C"])
            with patch.object(descargar_imagenes, "request_bytes", return_value=JPEG) as request, \
                    patch.object(descargar_imagenes.time, "sleep"):
                self.assertEqual(descargar_imagenes.download_images(output), 0)
            request.assert_called_once_with("https://example.com/c.jpg")

    def test_failure_does_not_replace_existing_image_or_card_data(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "docs" / "cartas.json"
            card = self.card("A", "https://example.com/a.jpg")
            card["local_image_url"] = "imagenes/A-41.jpg"
            conan_cartas.write_cards(output, {"A": card})
            image = output.parent / card["local_image_url"]
            image.parent.mkdir()
            image.write_bytes(b"truncated")
            with patch.object(descargar_imagenes, "request_bytes", side_effect=RuntimeError("offline")):
                self.assertEqual(descargar_imagenes.download_images(output), 1)
            self.assertEqual(image.read_bytes(), b"truncated")
            self.assertEqual(json.loads(output.read_text(encoding="utf-8"))[0], card)

    def test_card_refresh_keeps_or_invalidates_local_url(self):
        old = self.card("0121", conan_cartas.IMAGE_URL + "old.jpg")
        old["local_image_url"] = "imagenes/0121-30313231.jpg"
        same = conan_cartas.card_row({"card_id": "0121", "main_path": "old.jpg"}, {}, old)
        changed = conan_cartas.card_row({"card_id": "0121", "main_path": "new.jpg"}, {}, old)
        missing = conan_cartas.card_row({"card_id": "0121"}, {}, old)
        self.assertEqual(same["local_image_url"], old["local_image_url"])
        self.assertEqual(missing["local_image_url"], old["local_image_url"])
        self.assertEqual(changed["local_image_url"], "")

    def test_link_refresh_invalidates_changed_image(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "cartas.json"
            card = self.card("0121", conan_cartas.IMAGE_URL + "old.jpg")
            card["local_image_url"] = "imagenes/0121-30313231.jpg"
            conan_cartas.write_cards(output, {"0121": card})
            with patch.object(conan_cartas, "find_card", return_value={"main_path": "new.jpg"}), \
                    patch.object(conan_cartas.time, "sleep"):
                self.assertEqual(conan_cartas.update_links(output), 0)
            self.assertEqual(conan_cartas.load_cards(output)["0121"]["local_image_url"], "")


if __name__ == "__main__":
    unittest.main()
