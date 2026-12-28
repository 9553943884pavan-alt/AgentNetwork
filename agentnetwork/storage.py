"""Protected local object store for development. Swap to durable object storage for deploy."""
from pathlib import Path
import os
import uuid
from .placement import sha


def store_dataset(root: Path, blob: bytes) -> str:
    folder = root / "datasets"
    folder.mkdir(parents=True, exist_ok=True)
    name = str(uuid.uuid4()) + ".csv"
    path = folder / name
    with path.open("xb") as handle:
        handle.write(blob)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return name


def read_dataset(root: Path, ref: str, expected_sha: str) -> bytes:
    # DB-controlled random UUID object references only, not supplied filesystem paths.
    if not ref.endswith(".csv"):
        raise ValueError("INVALID_OBJECT_REF")
    uuid.UUID(ref[:-4])
    path = root / "datasets" / ref
    blob = path.read_bytes()
    if sha(blob) != expected_sha:
        raise ValueError("DATASET_HASH_MISMATCH")
    return blob
