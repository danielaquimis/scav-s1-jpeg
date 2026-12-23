"""Keep the shared volume under a size limit (P1 ex 9 and 10).

Without this, anyone could fill the disk by uploading videos.
"""
import shutil
import time

from app import config


class StorageFull(RuntimeError):
    """There is no space left and nothing can be deleted now."""


def size_of(path):
    """Bytes of a file, or of everything inside a folder (HLS streams)."""
    if path.is_dir():
        return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return path.stat().st_size


def make_room(busy=False, keep=None):
    """Delete videos and streams until the volume is under the limit.

    Big AND old goes first: the order is size x age.
    busy: a job is running and may need any file, so nothing is deleted.
    keep: a path that must survive (the video we are about to use).
    """
    now = time.time()
    items = []
    for folder in (config.VIDEOS, config.STREAMS):
        for path in folder.iterdir():
            age = max(now - path.stat().st_mtime, 0)
            items.append((size_of(path), age, path))
    total = sum(size for size, _, _ in items)
    items.sort(key=lambda item: item[0] * item[1], reverse=True)
    for size, _, path in items:
        if total <= config.MAX_STORAGE_BYTES or busy:
            break
        if path == keep:
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        total -= size
    if total > config.MAX_STORAGE_BYTES:
        raise StorageFull("Storage is full, try again later")
