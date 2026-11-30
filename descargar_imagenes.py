#!/usr/bin/env python3
"""Descarga las imagenes de las cartas guardadas para el catalogo web."""

import argparse
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from conan_cartas import ROOT, load_cards, request_bytes, write_cards


def is_jpeg(data):
    return data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9")


def download_images(output):
    cards = load_cards(output)
    if not cards:
        raise ValueError(f"No hay cartas en {output}")
    image_dir = output.parent / "imagenes"
    image_dir.mkdir(parents=True, exist_ok=True)
    failed = []
    for card_id, card in cards.items():
        filename = f"{card_id}-{card_id.encode('ascii').hex()}.jpg"
        local_url = f"imagenes/{filename}"
        destination = image_dir / filename
        if card.get("local_image_url") == local_url and destination.is_file() and is_jpeg(destination.read_bytes()):
            print(f"Imagen de {card_id} ya disponible.", flush=True)
            continue
        url = card["image_url"]
        print(f"Descargando imagen de {card_id}...", flush=True)
        try:
            parts = urlsplit(url)
            if parts.scheme not in ("http", "https") or not parts.netloc:
                raise ValueError("No hay una URL de imagen HTTP valida")
            data = request_bytes(url)
            if not is_jpeg(data):
                raise ValueError("La respuesta no es un JPG completo")
        except (RuntimeError, ValueError) as exc:
            print(f"No se pudo descargar {card_id}: {exc}", file=sys.stderr)
            failed.append(card_id)
            continue
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=image_dir, suffix=".tmp", delete=False) as file:
                temporary = Path(file.name)
                file.write(data)
            temporary.replace(destination)
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()
        card["local_image_url"] = local_url
        write_cards(output, cards)
        time.sleep(0.3)
    print(f"Imagenes guardadas: {len(cards) - len(failed)}/{len(cards)}")
    return 1 if failed else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directorio", type=Path, default=ROOT, help="Carpeta que contiene docs/cartas.json")
    args = parser.parse_args(argv)
    try:
        return download_images(args.directorio.resolve() / "docs" / "cartas.json")
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
