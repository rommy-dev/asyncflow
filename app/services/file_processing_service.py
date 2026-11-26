from PIL import Image
import csv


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
