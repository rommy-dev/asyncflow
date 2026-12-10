import csv
import tempfile
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from app.services.storage import Storage


def resize_image(input_path: str, output_path: str, size=(800, 800)) -> dict:
    with Image.open(input_path) as img:
        img.thumbnail(size)
        img.save(output_path)
    return {"output_path": output_path, "final_size": img.size}


def analyze_text(input_path: str) -> dict:
    with open(input_path, "r", encoding="utf-8") as f:
        content = f.read()
    words = content.split()
    return {"word_count": len(words), "char_count": len(content)}


def analyze_csv(input_path: str) -> dict:
    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    columns = reader.fieldnames or []
    return {"row_count": len(rows), "columns": columns}


def inspect_image(input_path: str) -> dict:
    with Image.open(input_path) as img:
        return {"format": img.format, "original_size": img.size}


def process_stored_file(
    storage: Storage, key: str, analyze: Callable[[str], dict]
) -> dict:
    """Give `analyze` a real local path to the stored file."""
    with storage.local_path(key) as path:
        return analyze(str(path))


def resize_stored_image(
    storage: Storage, input_key: str, output_key: str, size=(800, 800)
) -> dict:
    """Resize a stored image and save the result back to the storage."""
    with (
        storage.local_path(input_key) as source,
        tempfile.TemporaryDirectory() as folder,
    ):
        output = Path(folder) / Path(output_key).name
        result = resize_image(str(source), str(output), size)
        with output.open("rb") as buffer:
            storage.save(output_key, buffer)
    return {"output_key": output_key, "final_size": result["final_size"]}
