import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import conan_cartas


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.terms = {
            "【タグ】": "[Tag]",
            "【タグ追加】": "[Long tag]",
            "（説明）": "(Explanation)",
        }

    def test_longest_match_and_local_translation_do_not_call_deepl(self):
        text = "【タグ追加】【タグ】AP2000（説明）"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"
            cache = {}
            with patch.object(conan_cartas, "request_bytes") as request:
                conan_cartas.translate_texts([text, text], "key", False, cache, path, self.terms)
            request.assert_not_called()
            self.assertEqual(cache[text], "[Long tag] [Tag] AP2000 (Explanation)")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), cache)

    def test_deepl_translates_remaining_context_and_cache_is_reused(self):
        text = "【タグ】カードを引く。（未知）& <"
        cache = {}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"

            def response(url, *, data, headers):
                payload = json.loads(data)
                self.assertEqual(payload["ignore_tags"], ["x"])
                self.assertEqual(payload["tag_handling"], "xml")
                self.assertNotIn("【タグ】", payload["text"][0])
                self.assertIn("（未知）", payload["text"][0])
                markup = payload["text"][0].replace("カードを引く。（未知）", "Draw a card. (Unknown)")
                return json.dumps({"translations": [{"text": markup}]}).encode()

            with patch.object(conan_cartas, "request_bytes", side_effect=response) as request:
                conan_cartas.translate_texts([text], "key", False, cache, path, self.terms)
                conan_cartas.translate_texts([text], "key", False, cache, path, self.terms)
                self.assertEqual(request.call_count, 1)
            self.assertEqual(cache[text], "[Tag] Draw a card. (Unknown)& <")

    def test_unknown_bracketed_terms_are_translated_once_and_reused(self):
        first = "【未知】【タグ】カードを引く。"
        second = "【未知】〚奇策〛カードを捨てる。"
        cache = {}
        payloads = []
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cache.json"

            def response(url, *, data, headers):
                payload = json.loads(data)
                payloads.append(payload["text"])
                translations = []
                for text in payload["text"]:
                    for source, target in (("未知", "Unknown"), ("奇策", "Tactic"),
                                           ("カードを引く。", "Draw a card."),
                                           ("カードを捨てる。", "Discard a card.")):
                        text = text.replace(source, target)
                    translations.append({"text": text})
                return json.dumps({"translations": translations}).encode()

            with patch.object(conan_cartas, "request_bytes", side_effect=response):
                conan_cartas.translate_texts([first, second], "key", False, cache, path, self.terms)
                conan_cartas.translate_texts(["【未知】別のカード"], "key", False, cache, path, self.terms)
            self.assertEqual(payloads[0], ["<text>未知</text>", "<text>奇策</text>"])
            self.assertEqual(len(payloads), 3)
            self.assertNotIn("未知", "".join(payloads[1] + payloads[2]))
            self.assertEqual(cache["【未知】"], "[Unknown]")
            self.assertEqual(cache["〚奇策〛"], "[Tactic]")
            self.assertEqual(cache[first], "[Unknown] [Tag] Draw a card.")
            self.assertEqual(cache[second], "[Unknown] [Tactic] Discard a card.")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), cache)

    def test_refresh_reuses_tag_cache_and_manual_terms_override_it(self):
        first = "【未知】（説明）"
        second = "【未知】【タグ】"
        cache = {"【未知】": "[Fixed]", "【タグ】": "[Outdated]", first: "Old", second: "Old"}
        cards = {
            "1": conan_cartas.card_row({"card_id": "1", "feature": first}, {}),
            "2": conan_cartas.card_row({"card_id": "2", "feature": second}, {}),
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(conan_cartas, "request_bytes") as request:
                conan_cartas.update_translations(cards, root / "cards.json", cache,
                                                 root / "cache.json", self.terms, "key", False)
            request.assert_not_called()
            self.assertEqual(cache["【未知】"], "[Fixed]")
            self.assertEqual(cache["【タグ】"], "[Tag]")
            self.assertEqual(cards["1"]["feature_en"], "[Fixed] (Explanation)")
            self.assertEqual(cards["2"]["feature_en"], "[Fixed] [Tag]")

    def test_longer_manual_term_containing_brackets_is_not_split(self):
        terms = {"前【未知】後": "Whole term"}
        with tempfile.TemporaryDirectory() as directory:
            cache = {}
            with patch.object(conan_cartas, "request_bytes") as request:
                conan_cartas.translate_texts(["前【未知】後"], "key", False, cache,
                                             Path(directory) / "cache.json", terms)
            request.assert_not_called()
            self.assertEqual(cache, {"前【未知】後": "Whole term"})

    def test_missing_or_changed_marker_fails_without_overwriting_cache(self):
        text = "【タグ】文章"
        for result in ('<text>Text</text>', '<text><x id="0">Changed</x>Text</text>',
                       '<text><x id="0">[Tag]</x><x id="0">[Tag]</x></text>'):
            with self.subTest(result=result), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "cache.json"
                cache = {text: "Old translation"}
                response = json.dumps({"translations": [{"text": result}]}).encode()
                with patch.object(conan_cartas, "request_bytes", return_value=response):
                    with self.assertRaises(ValueError):
                        conan_cartas.translate_texts([text], "key", False, cache, path, self.terms, force=True)
                self.assertEqual(cache[text], "Old translation")
                self.assertFalse(path.exists())

    def test_existing_cache_and_card_translations_are_regenerated(self):
        text = "【タグ】（説明）"
        card = conan_cartas.card_row({"card_id": "0121", "feature": text}, {})
        cards = {"0121": card}
        cache = {text: "Old", "【タグ】": "Outdated"}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(conan_cartas, "request_bytes") as request:
                conan_cartas.update_translations(cards, root / "cards.json", cache,
                                                 root / "cache.json", self.terms, "key", False)
            request.assert_not_called()
            self.assertEqual(cache[text], "[Tag] (Explanation)")
            self.assertEqual(cache["【タグ】"], "[Tag]")
            saved = json.loads((root / "cards.json").read_text(encoding="utf-8"))
            self.assertEqual(saved[0]["feature_en"], cache[text])

    def test_interrupted_refresh_keeps_completed_translations(self):
        first = "【タグ】"
        second = "【タグ】文章"
        cards = {
            "1": conan_cartas.card_row({"card_id": "1", "feature": first}, {first: "Old 1"}),
            "2": conan_cartas.card_row({"card_id": "2", "feature": second}, {second: "Old 2"}),
        }
        cache = {first: "Old 1", second: "Old 2"}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(conan_cartas, "request_bytes", side_effect=RuntimeError("offline")):
                with self.assertRaises(RuntimeError):
                    conan_cartas.update_translations(cards, root / "cards.json", cache,
                                                    root / "cache.json", self.terms, "key", False)
            saved = json.loads((root / "cards.json").read_text(encoding="utf-8"))
            self.assertEqual([card["feature_en"] for card in saved], ["[Tag]", "Old 2"])
            self.assertEqual(json.loads((root / "cache.json").read_text(encoding="utf-8")),
                             {first: "[Tag]", second: "Old 2"})

    def test_invalid_terms_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "terms.json"
            for content in ('{}', '{"": "Empty"}', '{"【タグ】": ""}', '{"【タグ】": 1}'):
                path.write_text(content, encoding="utf-8")
                with self.subTest(content=content), self.assertRaises(ValueError):
                    conan_cartas.load_terms(path)


if __name__ == "__main__":
    unittest.main()
