#!/usr/bin/env python3
"""Descarga cartas de Detective Conan y las traduce con DeepL."""

import argparse
import json
import os
import re
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from xml.sax.saxutils import escape

from dotenv import dotenv_values


ROOT = Path(__file__).resolve().parent
SITE = "https://www.takaratomy.co.jp/products/conan-cardgame/"
SEARCH_URL = urljoin(SITE, "cardlist/")
CARDS_URL = urljoin(SITE, "cardlist/cards")
IMAGE_URL = urljoin(SITE, "storage/card/")
ABILITY_FIELDS = ("feature", "hirameki", "cut_in", "henso")
EXTRA_ABILITY_FIELDS = ABILITY_FIELDS[1:]
TRANSLATED_FIELDS = ("name", "type", "color", "category") + ABILITY_FIELDS
CARD_FIELDS = ("card_id", "type", "type_en", "color", "color_en",
               "category", "category_en", "feature", "feature_en")
OPTIONAL_CARD_FIELDS = ("name", "name_en")
EXTRA_CARD_FIELDS = tuple(field + suffix for field in EXTRA_ABILITY_FIELDS for suffix in ("", "_en"))
STAT_FIELDS = ("level", "ap", "lp")
LINK_FIELDS = ("source_url", "image_url", "local_image_url")
JAPANESE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]")
BRACKETED_TERM = re.compile(r"【[^【】〚〛［］]+】|〚[^【】〚〛［］]+〛|［[^【】〚〛［］]+］")
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")
DECK_SPECIAL_LINE = re.compile(r"(partner|case)\s*:\s*(\S+)", re.IGNORECASE)
DECK_COUNT_LINE = re.compile(r"(\S+)\s+x(\d+)", re.IGNORECASE)


class CardListParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_list = False
        self.last_page = None
        self.cards = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "ul" and attrs.get("id") == "cardList":
            self.in_list = True
            self.last_page = int(attrs["data-last-page"])
        elif self.in_list and tag == "img" and attrs.get("data"):
            self.cards.append(json.loads(attrs["data"]))

    def handle_endtag(self, tag):
        if tag == "ul" and self.in_list:
            self.in_list = False


def request_bytes(url, *, data=None, headers=None):
    request = Request(url, data=data, headers={
        "User-Agent": "ConanCardCollector/1.0 (personal card catalogue)",
        **(headers or {}),
    })
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                return response.read()
        except HTTPError as exc:
            if (exc.code == 429 or 500 <= exc.code <= 599) and attempt < 2:
                time.sleep(2 ** attempt)
                continue
            trace = exc.headers.get("X-Trace-ID")
            suffix = f" (X-Trace-ID: {trace})" if trace else ""
            raise RuntimeError(f"HTTP {exc.code} al consultar {url}{suffix}") from exc
        except URLError as exc:
            raise RuntimeError(f"No se pudo consultar {url}: {exc.reason}") from exc
    raise RuntimeError(f"No se pudo consultar {url}")


def find_card(card_id):
    query = urlencode({"freeword": card_id})
    parser = CardListParser()
    parser.feed(request_bytes(f"{SEARCH_URL}?{query}").decode("utf-8"))
    if parser.last_page is None:
        raise ValueError("La pagina no contiene la lista de cartas esperada")
    for card in parser.cards:
        if card.get("card_id") == card_id:
            return card
    for page in range(2, parser.last_page + 1):
        time.sleep(0.3)
        result = json.loads(request_bytes(f"{CARDS_URL}?page={page}&{query}"))
        for card in result["data"]:
            if card.get("card_id") == card_id:
                return card
    return None


def read_inputs(root):
    deck_dir = root / "decks"
    paths = sorted(deck_dir.glob("*.txt"), key=lambda path: path.name.casefold())
    decks = {}
    ids = {}
    for path in paths:
        deck = {"partner": None, "case": None, "cards": {}}
        seen = set()
        for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            special = DECK_SPECIAL_LINE.fullmatch(line)
            counted = DECK_COUNT_LINE.fullmatch(line)
            if special:
                role, card_id = special.group(1).lower(), special.group(2)
                if deck[role] is not None:
                    raise ValueError(f"{path}, linea {number}: {role} duplicado")
                deck[role] = card_id
            elif counted:
                card_id, copies = counted.group(1), int(counted.group(2))
                if not 1 <= copies <= 3:
                    raise ValueError(f"{path}, linea {number}: cantidad debe estar entre 1 y 3")
                deck["cards"][card_id] = copies
            else:
                raise ValueError(f"{path}, linea {number}: linea invalida: {line!r}")
            if not ID_PATTERN.fullmatch(card_id):
                raise ValueError(f"{path}, linea {number}: ID invalido: {card_id!r}")
            if card_id in seen:
                raise ValueError(f"{path}, linea {number}: ID duplicado: {card_id!r}")
            seen.add(card_id)
            ids[card_id] = None
        if not deck["partner"] or not deck["case"] or sum(deck["cards"].values()) != 40:
            raise ValueError(f"{path}: se requiere un partner, un case y exactamente 40 cartas")
        decks[path.stem] = deck
    loose = root / "Cartas sueltas.txt"
    if loose.is_file():
        for number, line in enumerate(loose.read_text(encoding="utf-8-sig").splitlines(), 1):
            card_id = line.strip()
            if not card_id or card_id.startswith("#"):
                continue
            if not ID_PATTERN.fullmatch(card_id):
                raise ValueError(f"{loose}, linea {number}: ID invalido: {card_id!r}")
            ids[card_id] = None
    return ids, decks


def load_cache(path):
    if not path.exists():
        return {}
    cache = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cache, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in cache.items()
    ):
        raise ValueError(f"Cache de traduccion invalida: {path}")
    return cache


def save_cache(path, cache):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def load_terms(path):
    terms = load_cache(path)
    if not path.is_file() or not terms or any(not key.strip() or not value.strip() for key, value in terms.items()):
        raise ValueError(f"Diccionario de terminos vacio o invalido: {path}")
    return terms


def prepare_translation(text, terms):
    pattern = re.compile("|".join(re.escape(term) for term in sorted(terms, key=len, reverse=True)))
    pieces = []
    replacements = []
    remaining = []
    position = 0
    for match in pattern.finditer(text):
        part = text[position:match.start()]
        remaining.append(part)
        pieces.append(escape(part))
        value = terms[match.group()]
        pieces.append(f'<x id="{len(replacements)}">{escape(value)}</x>')
        replacements.append(value)
        position = match.end()
    remaining.append(text[position:])
    pieces.append(escape(text[position:]))
    return "<text>" + "".join(pieces) + "</text>", replacements, "".join(remaining)


def finish_translation(text, replacements):
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as exc:
        raise ValueError("DeepL devolvio XML de traduccion invalido") from exc
    if root.tag != "text" or root.attrib:
        raise ValueError("DeepL modifico la estructura de la traduccion")
    seen = set()
    result = root.text or ""
    for child in root:
        marker = child.get("id")
        if (child.tag != "x" or set(child.attrib) != {"id"} or marker is None
                or not marker.isascii() or not marker.isdigit()
                or str(int(marker)) != marker or int(marker) >= len(replacements)
                or marker in seen or len(child) or child.text != replacements[int(marker)]):
            raise ValueError("DeepL modifico o perdio un termino protegido")
        seen.add(marker)
        result += child.text + (child.tail or "")
    if len(seen) != len(replacements):
        raise ValueError("DeepL modifico o perdio un termino protegido")
    return re.sub(r"(?:(?<=[\]\)])(?=[A-Za-z0-9\[(])|(?<=[A-Za-z0-9])(?=\())", " ", result)


def translate_batches(texts, key, pro, cache, cache_path, terms, force=False, tag_bodies=False):
    missing = list(dict.fromkeys(text for text in texts if force or text not in cache))
    endpoint = "https://api.deepl.com/v2/translate" if pro else "https://api-free.deepl.com/v2/translate"
    while missing:
        batch = []
        prepared = []
        batch_replacements = []
        while missing and len(batch) < 50:
            original = missing[0]
            text = original[1:-1] if tag_bodies else original
            markup, replacements, remaining = prepare_translation(text, terms)
            if not JAPANESE.search(remaining):
                translated = finish_translation(markup, replacements)
                if tag_bodies:
                    if not translated.strip():
                        raise ValueError(f"Traduccion vacia para {original}")
                    translated = f"[{translated.strip()}]"
                cache[original] = translated
                save_cache(cache_path, cache)
                missing.pop(0)
                continue
            candidate = prepared + [markup]
            payload = json.dumps({
                "text": candidate, "source_lang": "JA", "target_lang": "EN",
                "tag_handling": "xml", "ignore_tags": ["x"],
            }, ensure_ascii=False).encode("utf-8")
            if len(payload) > 100_000:
                if not batch:
                    raise ValueError("Un texto de carta supera el limite de la solicitud a DeepL")
                break
            batch.append(missing.pop(0))
            prepared.append(markup)
            batch_replacements.append(replacements)
        if not batch:
            continue
        payload = json.dumps({
            "text": prepared, "source_lang": "JA", "target_lang": "EN",
            "tag_handling": "xml", "ignore_tags": ["x"],
        }, ensure_ascii=False).encode("utf-8")
        result = json.loads(request_bytes(endpoint, data=payload, headers={
            "Authorization": f"DeepL-Auth-Key {key}",
            "Content-Type": "application/json",
        }))
        translations = result.get("translations")
        if not isinstance(translations, list) or len(translations) != len(batch):
            raise ValueError("La respuesta de DeepL no contiene todas las traducciones")
        translated = [item["text"] for item in translations]
        if not all(isinstance(item, str) and item for item in translated):
            raise ValueError("DeepL devolvio una traduccion vacia o invalida")
        translated = [finish_translation(value, replacements)
                      for value, replacements in zip(translated, batch_replacements)]
        if not all(value.strip() for value in translated):
            raise ValueError("DeepL devolvio una traduccion vacia o invalida")
        if tag_bodies:
            translated = [f"[{value.strip()}]" for value in translated]
        cache.update(zip(batch, translated))
        save_cache(cache_path, cache)


def translate_texts(texts, key, pro, cache, cache_path, terms, force=False):
    missing = list(dict.fromkeys(text for text in texts if force or text not in cache))
    pattern = re.compile("|".join(
        [re.escape(term) for term in sorted(terms, key=len, reverse=True)]
        + [BRACKETED_TERM.pattern]
    ))
    tags = dict.fromkeys(
        match.group()
        for text in missing
        for match in pattern.finditer(text)
        if match.group() not in terms and BRACKETED_TERM.fullmatch(match.group())
        and JAPANESE.search(match.group())
    )
    translate_batches(tags, key, pro, cache, cache_path, terms, tag_bodies=True)
    tag_terms = {tag: cache[tag] for tag in tags}
    tag_terms.update(terms)
    translate_batches(missing, key, pro, cache, cache_path, tag_terms, force=force)


def update_translations(cards, output, cache, cache_path, terms, key, pro):
    texts = dict.fromkeys(cache)
    for card in cards.values():
        for field in TRANSLATED_FIELDS:
            value = card.get(field, "")
            if JAPANESE.search(value):
                texts[value] = None
    for index, text in enumerate(texts, 1):
        print(f"Actualizando traduccion {index}/{len(texts)}...", flush=True)
        translate_texts([text], key, pro, cache, cache_path, terms, force=True)
        for card in cards.values():
            for field in TRANSLATED_FIELDS:
                if card.get(field) == text:
                    card[f"{field}_en"] = cache[text]
        write_cards(output, cards)


def load_cards(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, list):
        raise ValueError(f"El archivo {path} debe contener una lista de cartas")
    cards = {}
    for row in data:
        if (not isinstance(row, dict)
                or not set(CARD_FIELDS) <= set(row)
                or not set(row) <= set(CARD_FIELDS) | set(OPTIONAL_CARD_FIELDS) | set(EXTRA_CARD_FIELDS) | set(STAT_FIELDS) | set(LINK_FIELDS) | {"mazos", "copias"}
                or not all(isinstance(row[field], str) for field in CARD_FIELDS)
                or not all(isinstance(row.get(field, ""), str) for field in OPTIONAL_CARD_FIELDS)
                or not all(isinstance(row.get(field, ""), str) for field in EXTRA_CARD_FIELDS)
                or not all(isinstance(row.get(field, ""), str) for field in STAT_FIELDS)
                or not all(isinstance(row.get(field, ""), str) for field in LINK_FIELDS)
                or not ID_PATTERN.fullmatch(row["card_id"])
                or not isinstance(row.get("mazos", []), list)
                or not all(isinstance(deck, str) and deck for deck in row.get("mazos", []))
                or len(row.get("mazos", [])) != len(set(row.get("mazos", [])))
                or not isinstance(row.get("copias", {}), dict)
                or not all(isinstance(deck, str) and type(n) is int and n > 0 for deck, n in row.get("copias", {}).items())):
            raise ValueError(f"Carta invalida en {path}; no se modifico el JSON")
        row.pop("mazos", None)
        row.pop("copias", None)
        card_id = row["card_id"]
        row.setdefault("source_url", source_url(card_id))
        row.setdefault("image_url", "")
        if card_id in cards:
            raise ValueError(f"ID duplicado {card_id} en {path}; no se modifico el JSON")
        cards[card_id] = row
    return cards


def source_url(card_id):
    return f"{SEARCH_URL}?{urlencode({'freeword': card_id})}"


def image_url(card):
    path = card.get("main_path")
    return urljoin(IMAGE_URL, path) if path else ""


def card_row(card, cache, previous=None):
    row = {
        "card_id": card["card_id"],
        "name": card.get("title") or "",
        "source_url": source_url(card["card_id"]),
        "image_url": image_url(card) or (previous.get("image_url", "") if previous else ""),
        "type": card.get("type") or "",
        "color": card.get("color") or "",
        "category": ", ".join(card.get(f"category{i}") or "" for i in range(1, 4) if card.get(f"category{i}")),
        "feature": card.get("feature") or "",
    }
    for field, source_field in (("level", "cost"), ("ap", "ap"), ("lp", "lp")):
        value = card.get(source_field)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"Valor invalido para {source_field} de {card['card_id']}")
        row[field] = value if value is not None else ""
    if previous and "local_image_url" in previous:
        row["local_image_url"] = previous["local_image_url"] if row["image_url"] == previous["image_url"] else ""
    for field in EXTRA_ABILITY_FIELDS:
        row[field] = card.get(field) or ""
    for field in TRANSLATED_FIELDS:
        value = row[field]
        translated = cache.get(value, "" if JAPANESE.search(value) else value)
        if not translated and previous and previous.get(field, "") == value:
            translated = previous.get(f"{field}_en", "")
        row[f"{field}_en"] = translated
    return row


def write_cards(path, cards):
    content = json.dumps(list(cards.values()), ensure_ascii=False, indent=2) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def write_decks(path, decks):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(decks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def update_links(output):
    cards = load_cards(output)
    if not cards:
        raise ValueError(f"No hay cartas en {output}")
    missing = []
    for card_id, row in cards.items():
        print(f"Buscando enlaces de {card_id}...", flush=True)
        card = find_card(card_id)
        if card is None:
            print(f"No se encontro el ID exacto {card_id}.", file=sys.stderr)
            missing.append(card_id)
        else:
            url = image_url(card)
            if not url:
                print(f"No hay imagen para {card_id} en el catalogo.", file=sys.stderr)
                missing.append(card_id)
            row["source_url"] = source_url(card_id)
            if url:
                if row["image_url"] != url and "local_image_url" in row:
                    row["local_image_url"] = ""
                row["image_url"] = url
            write_cards(output, cards)
        time.sleep(0.3)
    print(f"Enlaces guardados en {output}")
    return 1 if missing else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sin-traduccion", action="store_true", help="Descargar solo los datos japoneses")
    parser.add_argument("--deepl-pro", action="store_true", help="Usar el endpoint de DeepL API Pro")
    mode.add_argument("--actualizar-enlaces", action="store_true", help="Actualizar enlaces del JSON sin traducir")
    mode.add_argument("--actualizar-traducciones", action="store_true", help="Volver a traducir la cache y las cartas guardadas")
    mode.add_argument("--actualizar-mazos", action="store_true", help="Regenerar decks.json sin descargar cartas")
    parser.add_argument("--actualizar-cartas", action="store_true", help="Volver a descargar las cartas incluidas en los TXT")
    parser.add_argument("--directorio", type=Path, default=ROOT, help="Carpeta que contiene decks y Cartas sueltas.txt")
    args = parser.parse_args(argv)
    if args.actualizar_cartas and (args.actualizar_enlaces or args.actualizar_traducciones or args.actualizar_mazos):
        parser.error("--actualizar-cartas no se puede combinar con otros modos de actualizacion")
    root = args.directorio.resolve()
    output = root / "docs" / "cartas.json"
    cache_path = root / "docs" / "traducciones.json"
    try:
        for name in ("cartas.json", "traducciones.json"):
            for old_path in (root / name, root / "web" / name):
                if old_path.exists():
                    raise ValueError(f"Se encontro {old_path}; mueve o compara el archivo con {root / 'docs' / name} antes de continuar")
        if args.actualizar_enlaces:
            return update_links(output)
        ids, decks = read_inputs(root) if not args.actualizar_traducciones else ({}, {})
        if args.actualizar_mazos:
            write_decks(root / "docs" / "decks.json", decks)
            print(f"Mazos guardados en {root / 'docs' / 'decks.json'}")
            return 0
        if not ids and not args.actualizar_traducciones:
            raise ValueError("No hay IDs en decks/*.txt ni en Cartas sueltas.txt")
        key = ""
        if not args.sin_traduccion:
            if "DEEPL_API_KEY" in os.environ:
                key = os.environ["DEEPL_API_KEY"].strip()
            else:
                key = (dotenv_values(ROOT / ".env").get("DEEPL_API_KEY") or "").strip()
            if not key:
                raise ValueError("Configura DEEPL_API_KEY en .env o usa --sin-traduccion")
            if args.deepl_pro and key.endswith(":fx"):
                raise ValueError("La clave es de DeepL API Free; ejecuta el script sin --deepl-pro")
        cache = load_cache(cache_path) if not args.sin_traduccion else {}
        terms = load_terms(ROOT / "terminos.json") if not args.sin_traduccion else {}
        cards = load_cards(output)
        if args.actualizar_traducciones:
            if not cards:
                raise ValueError(f"No hay cartas en {output}")
            update_translations(cards, output, cache, cache_path, terms, key, args.deepl_pro)
            print(f"Traducciones guardadas en {output}")
            return 0
        if cards:
            write_cards(output, cards)
        write_decks(root / "docs" / "decks.json", decks)
        missing = []
        found = 0
        for card_id in ids:
            if card_id in cards and not args.actualizar_cartas:
                found += 1
                print(f"{card_id} ya esta guardada; se omite.", flush=True)
                continue
            print(f"Buscando {card_id}...", flush=True)
            card = find_card(card_id)
            if card is None:
                missing.append(card_id)
                print(f"No se encontro el ID exacto {card_id}.", file=sys.stderr)
            else:
                found += 1
                previous = cards.get(card_id)
                cards[card_id] = card_row(card, cache, previous)
                if not image_url(card):
                    print(f"No hay imagen para {card_id} en el catalogo.", file=sys.stderr)
                write_cards(output, cards)
                if not args.sin_traduccion:
                    texts = [cards[card_id][field] for field in TRANSLATED_FIELDS
                             if JAPANESE.search(cards[card_id][field])]
                    try:
                        translate_texts(texts, key, args.deepl_pro, cache, cache_path, terms)
                    finally:
                        cards[card_id] = card_row(card, cache, previous)
                        write_cards(output, cards)
                print(f"Guardada {card_id} en {output}", flush=True)
            time.sleep(0.3)
        if not found:
            raise ValueError("No se encontro ninguna carta en el catalogo")
        print(f"Guardado: {output}")
        return 1 if missing else 0
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
