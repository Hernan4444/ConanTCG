import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import conan_cartas as app


class CardCollectorTests(unittest.TestCase):
    def test_dotenv_key_used_even_with_other_input_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inputs = root / "inputs"
            inputs.mkdir()
            (root / ".env").write_text("DEEPL_API_KEY='test-key'\n", encoding="utf-8")
            (inputs / "Cartas sueltas.txt").write_text("0903\n", encoding="utf-8")
            card = {"card_id": "0903", "type": "日本"}
            with patch.object(app, "ROOT", root), \
                    patch.dict(app.os.environ, {}, clear=True), \
                    patch.object(app, "find_card", return_value=card), \
                    patch.object(app, "translate_texts") as translate, \
                    patch.object(app.time, "sleep"):
                self.assertEqual(app.main(["--directorio", str(inputs)]), 0)
            self.assertEqual(translate.call_args.args[1], "test-key")

    def test_environment_key_takes_precedence(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".env").write_text("DEEPL_API_KEY=file-key\n", encoding="utf-8")
            (root / "Cartas sueltas.txt").write_text("0903\n", encoding="utf-8")
            with patch.object(app, "ROOT", root), \
                    patch.dict(app.os.environ, {"DEEPL_API_KEY": "env-key"}), \
                    patch.object(app, "find_card", return_value={"card_id": "0903"}), \
                    patch.object(app, "translate_texts") as translate, \
                    patch.object(app.time, "sleep"):
                self.assertEqual(app.main(["--directorio", str(root)]), 0)
            self.assertEqual(translate.call_args.args[1], "env-key")

    def test_empty_key_reports_error_before_search(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".env").write_text("DEEPL_API_KEY=\n", encoding="utf-8")
            (root / "Cartas sueltas.txt").write_text("0903\n", encoding="utf-8")
            with patch.object(app, "ROOT", root), \
                    patch.dict(app.os.environ, {}, clear=True), \
                    patch.object(app, "find_card") as find_card:
                self.assertEqual(app.main(["--directorio", str(root)]), 1)
            find_card.assert_not_called()

    def test_free_key_with_pro_option_fails_before_search(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Cartas sueltas.txt").write_text("0903\n", encoding="utf-8")
            with patch.dict(app.os.environ, {"DEEPL_API_KEY": "test-key:fx"}), \
                    patch.object(app, "find_card") as find_card:
                self.assertEqual(app.main(["--directorio", str(root), "--deepl-pro"]), 1)
            find_card.assert_not_called()
            self.assertFalse((root / "web" / "cartas.json").exists())

    def test_exact_id_and_first_variant(self):
        html = """<ul id="cardList" data-last-page="1">
        <li><img data='{"card_id":"10903","title":"other"}'></li>
        <li><img data='{"card_id":"0903","title":"first"}'></li>
        <li><img data='{"card_id":"0903","title":"second"}'></li></ul>"""
        with patch.object(app, "request_bytes", return_value=html.encode()):
            self.assertEqual(app.find_card("0903")["title"], "first")
            self.assertIsNone(app.find_card("9999"))

    def test_searches_additional_pages(self):
        html = b'<ul id="cardList" data-last-page="2"></ul>'
        page = json.dumps({"data": [{"card_id": "0903", "title": "found"}]}).encode()
        with patch.object(app, "request_bytes", side_effect=[html, page]), patch.object(app.time, "sleep"):
            self.assertEqual(app.find_card("0903")["title"], "found")

    def test_inputs_and_json_keep_only_requested_fields_and_deduplicate_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Mazos").mkdir()
            (root / "Mazos" / "Deck.txt").write_text("# comment\n0903\n0903\n", encoding="utf-8")
            (root / "Mazos" / "Otro.txt").write_text("0903\n", encoding="utf-8")
            (root / "Cartas sueltas.txt").write_text("0903\n", encoding="utf-8")
            ids = app.read_inputs(root)
            self.assertEqual(ids, {"0903": ["Deck", "Otro"]})
            card = {"card_id": "0903", "type": "キャラ", "category1": "警察",
                    "category2": "長野県警", "feature": "能力", "title": "not saved"}
            cache = {"キャラ": "Character", "警察, 長野県警": "Police, Nagano police", "能力": "Ability"}
            app.write_cards(root / "cartas.json", {"0903": app.card_row(card, cache, decks=ids["0903"])})
            rows = json.loads((root / "cartas.json").read_text(encoding="utf-8"))
            self.assertEqual(set(rows[0]), set(app.CARD_FIELDS) | set(app.LINK_FIELDS) | {"mazos"})
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["card_id"], "0903")
            self.assertEqual(rows[0]["category"], "警察, 長野県警")
            self.assertEqual(rows[0]["category_en"], "Police, Nagano police")
            self.assertEqual(rows[0]["feature_en"], "Ability")
            self.assertEqual(rows[0]["mazos"], ["Deck", "Otro"])

    def test_translation_reuses_cache_and_persists_batches(self):
        with tempfile.TemporaryDirectory() as temp:
            cache_path = Path(temp) / "cache.json"
            cache = {"既存": "existing"}
            response = json.dumps({"translations": [{"text": "new"}]}).encode()
            with patch.object(app, "request_bytes", return_value=response) as request:
                app.translate_texts(["既存", "新規", "新規"], "secret", False, cache, cache_path)
            payload = json.loads(request.call_args.kwargs["data"])
            self.assertEqual(payload["text"], ["新規"])
            self.assertEqual(app.load_cache(cache_path), {"既存": "existing", "新規": "new"})

    def test_translation_failure_keeps_japanese_json(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Cartas sueltas.txt").write_text("0903\n", encoding="utf-8")
            card = {"card_id": "0903", "type": "日本"}
            with patch.dict(app.os.environ, {"DEEPL_API_KEY": "secret"}), \
                    patch.object(app, "find_card", return_value=card), \
                    patch.object(app, "translate_texts", side_effect=RuntimeError("DeepL error")), \
                    patch.object(app.time, "sleep"):
                self.assertEqual(app.main(["--directorio", str(root)]), 1)
            row = json.loads((root / "web" / "cartas.json").read_text(encoding="utf-8"))[0]
            self.assertEqual(row["type"], "日本")
            self.assertEqual(row["type_en"], "")

    def test_download_failure_preserves_previous_cards_and_saved_progress(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Cartas sueltas.txt").write_text("0903\n0904\n", encoding="utf-8")
            previous = app.card_row({"card_id": "0001", "type": "旧"}, {"旧": "old"})
            app.write_cards(root / "web" / "cartas.json", {"0001": previous})
            with patch.object(app, "find_card", side_effect=[
                {"card_id": "0903", "type": "新"},
                RuntimeError("network error"),
            ]), patch.object(app.time, "sleep"):
                self.assertEqual(app.main(["--directorio", str(root), "--sin-traduccion"]), 1)
            cards = app.load_cards(root / "web" / "cartas.json")
            self.assertEqual(list(cards), ["0001", "0903"])
            self.assertEqual(cards["0903"]["type"], "新")
            self.assertEqual(cards["0001"]["type_en"], "old")

    def test_translation_failure_preserves_earlier_translation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Cartas sueltas.txt").write_text("0903\n0904\n", encoding="utf-8")

            def translate(texts, key, pro, cache, cache_path):
                if "二" in texts:
                    raise RuntimeError("translation error")
                cache["一"] = "one"

            with patch.dict(app.os.environ, {"DEEPL_API_KEY": "test-key"}), \
                    patch.object(app, "find_card", side_effect=[
                        {"card_id": "0903", "type": "一"},
                        {"card_id": "0904", "type": "二"},
                    ]), patch.object(app, "translate_texts", side_effect=translate), \
                    patch.object(app.time, "sleep"):
                self.assertEqual(app.main(["--directorio", str(root)]), 1)
            cards = app.load_cards(root / "web" / "cartas.json")
            self.assertEqual(cards["0903"]["type_en"], "one")
            self.assertEqual(cards["0904"]["type"], "二")
            self.assertEqual(cards["0904"]["type_en"], "")

    def test_existing_json_decks_sync_before_network_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Mazos").mkdir()
            (root / "Mazos" / "Alfa.txt").write_text("0903\n0903\n", encoding="utf-8")
            (root / "Mazos" / "Beta.txt").write_text("0903\n", encoding="utf-8")
            (root / "Cartas sueltas.txt").write_text("0903\n0904\n", encoding="utf-8")
            old = app.card_row({"card_id": "0903", "type": "日本"}, {"日本": "Japan"}, decks=["Antiguo"])
            loose = app.card_row({"card_id": "0904"}, {})
            removed = app.card_row({"card_id": "0905"}, {}, decks=["Antiguo"])
            app.write_cards(root / "web" / "cartas.json", {"0903": old, "0904": loose, "0905": removed})
            with patch.object(app, "find_card", side_effect=RuntimeError("network error")):
                self.assertEqual(app.main(["--directorio", str(root), "--sin-traduccion"]), 1)
            cards = app.load_cards(root / "web" / "cartas.json")
            self.assertEqual(cards["0903"]["mazos"], ["Alfa", "Beta"])
            self.assertEqual(cards["0903"]["type_en"], "Japan")
            self.assertEqual(cards["0904"]["mazos"], [])
            self.assertEqual(cards["0905"]["mazos"], [])

    def test_download_preserves_decks_after_translation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Mazos").mkdir()
            (root / "Mazos" / "Alfa.txt").write_text("0903\n", encoding="utf-8")
            (root / "Mazos" / "Beta.txt").write_text("0903\n", encoding="utf-8")
            def translate(texts, key, pro, cache, cache_path):
                cache["日本"] = "Japan"
            with patch.dict(app.os.environ, {"DEEPL_API_KEY": "test-key"}), \
                    patch.object(app, "find_card", return_value={"card_id": "0903", "type": "日本"}), \
                    patch.object(app, "translate_texts", side_effect=translate), \
                    patch.object(app.time, "sleep"):
                self.assertEqual(app.main(["--directorio", str(root)]), 0)
            card = app.load_cards(root / "web" / "cartas.json")["0903"]
            self.assertEqual(card["mazos"], ["Alfa", "Beta"])
            self.assertEqual(card["type_en"], "Japan")

    def test_invalid_json_does_not_get_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Cartas sueltas.txt").write_text("0903\n", encoding="utf-8")
            path = root / "web" / "cartas.json"
            path.parent.mkdir()
            path.write_text('[{"card_id":"0903"}]', encoding="utf-8")
            with patch.object(app, "find_card") as find_card:
                self.assertEqual(app.main(["--directorio", str(root), "--sin-traduccion"]), 1)
            find_card.assert_not_called()
            self.assertEqual(path.read_text(encoding="utf-8"), '[{"card_id":"0903"}]')

    def test_links_in_download_and_translation(self):
        card = {"card_id": "0903", "type": "日本", "main_path": "example.jpg"}
        old = app.card_row(card, {})
        result = app.card_row(card, {"日本": "Japan"}, old, ["Alfa"])
        self.assertEqual(result["source_url"], app.SEARCH_URL + "?freeword=0903")
        self.assertEqual(result["image_url"], app.IMAGE_URL + "example.jpg")
        self.assertEqual(result["type_en"], "Japan")
        self.assertEqual(result["mazos"], ["Alfa"])
        self.assertEqual(app.card_row({"card_id": "0903"}, {}, old)["image_url"], old["image_url"])

    def test_update_links_preserves_data_and_saves_before_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "web" / "cartas.json"
            first = app.card_row({"card_id": "0903", "type": "日本"}, {"日本": "Japan"}, decks=["Deck"])
            second = app.card_row({"card_id": "0904"}, {})
            app.write_cards(path, {"0903": first, "0904": second})
            with patch.object(app, "find_card", side_effect=[
                {"card_id": "0903", "main_path": "first.jpg"}, RuntimeError("network error"),
            ]), patch.object(app.time, "sleep"):
                self.assertEqual(app.main(["--directorio", str(root), "--actualizar-enlaces"]), 1)
            cards = app.load_cards(path)
            self.assertEqual(cards["0903"]["image_url"], app.IMAGE_URL + "first.jpg")
            self.assertEqual(cards["0903"]["source_url"], app.source_url("0903"))
            self.assertEqual(cards["0903"]["mazos"], ["Deck"])
            self.assertEqual(cards["0903"]["type_en"], "Japan")
            self.assertEqual(cards["0904"]["image_url"], "")

    def test_update_links_reports_missing_image(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "web" / "cartas.json"
            card = app.card_row({"card_id": "0903", "main_path": "existing.jpg"}, {})
            app.write_cards(path, {"0903": card})
            with patch.object(app, "find_card", return_value={"card_id": "0903"}), \
                    patch.object(app.time, "sleep"):
                self.assertEqual(app.main(["--directorio", str(root), "--actualizar-enlaces"]), 1)
            self.assertEqual(app.load_cards(path)["0903"]["image_url"], card["image_url"])

    def test_saving_catalog_uses_one_web_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            card = app.card_row({"card_id": "0903", "type": "日本"}, {"日本": "Japan"}, decks=["Deck"])
            app.write_cards(root / "web" / "cartas.json", {"0903": card})
            self.assertEqual(app.load_cards(root / "web" / "cartas.json")["0903"], card)
            self.assertFalse((root / "cartas.json").exists())

    def test_legacy_json_is_not_ignored_or_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Cartas sueltas.txt").write_text("0903\n", encoding="utf-8")
            old = root / "traducciones.json"
            old.write_text('{"日本": "Japan"}', encoding="utf-8")
            with patch.object(app, "find_card") as find_card:
                self.assertEqual(app.main(["--directorio", str(root), "--sin-traduccion"]), 1)
            find_card.assert_not_called()
            self.assertEqual(old.read_text(encoding="utf-8"), '{"日本": "Japan"}')

    def test_main_reads_and_writes_web_translation_cache(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Cartas sueltas.txt").write_text("0903\n", encoding="utf-8")
            web = root / "web"
            web.mkdir()
            app.save_cache(web / "traducciones.json", {"日本": "Japan"})
            with patch.dict(app.os.environ, {"DEEPL_API_KEY": "test-key"}), \
                    patch.object(app, "find_card", return_value={"card_id": "0903", "type": "日本", "color": "青"}), \
                    patch.object(app, "request_bytes", return_value=b'{"translations":[{"text":"Blue"}]}') as request, \
                    patch.object(app.time, "sleep"):
                self.assertEqual(app.main(["--directorio", str(root)]), 0)
            self.assertEqual(request.call_count, 1)
            self.assertEqual(app.load_cards(web / "cartas.json")["0903"]["type_en"], "Japan")
            self.assertEqual(app.load_cache(web / "traducciones.json"), {"日本": "Japan", "青": "Blue"})
            self.assertFalse((root / "cartas.json").exists())
            self.assertFalse((root / "traducciones.json").exists())


if __name__ == "__main__":
    unittest.main()
