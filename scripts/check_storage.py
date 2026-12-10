import io

from app.services.storage import get_storage

storage = get_storage()
storage.save("check/storage.txt", io.BytesIO(b"bonjour"))
with storage.local_path("check/storage.txt") as path:
    print(type(storage).__name__, path.read_bytes())
storage.delete("check/storage.txt")
