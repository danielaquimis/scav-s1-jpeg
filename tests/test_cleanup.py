"""The volume never grows without limit."""
import os
import time

import pytest

from app import config
from app.cleanup import StorageFull, make_room


@pytest.fixture
def storage(tmp_path, monkeypatch):
    """An empty storage with a limit of 1000 bytes."""
    videos, streams = tmp_path / "videos", tmp_path / "streams"
    videos.mkdir()
    streams.mkdir()
    monkeypatch.setattr(config, "VIDEOS", videos)
    monkeypatch.setattr(config, "STREAMS", streams)
    monkeypatch.setattr(config, "MAX_STORAGE_BYTES", 1000)
    return videos


def add(folder, name, size, hours):
    """Create a file of a given size and age."""
    path = folder / name
    path.write_bytes(b"x" * size)
    then = time.time() - hours * 3600
    os.utime(path, (then, then))
    return path


def test_under_the_limit_nothing_is_deleted(storage):
    old = add(storage, "old.mp4", 900, hours=100)
    make_room()
    assert old.exists()


def test_big_and_old_goes_first(storage):
    big_old = add(storage, "a.mp4", 600, hours=10)
    small_old = add(storage, "b.mp4", 100, hours=10)
    big_new = add(storage, "c.mp4", 600, hours=1)
    make_room()
    assert not big_old.exists()
    assert small_old.exists() and big_new.exists()


def test_the_video_in_use_is_kept(storage):
    in_use = add(storage, "a.mp4", 900, hours=10)
    other = add(storage, "b.mp4", 200, hours=1)
    make_room(keep=in_use)
    assert in_use.exists() and not other.exists()


def test_nothing_is_deleted_while_a_job_runs(storage):
    video = add(storage, "a.mp4", 2000, hours=10)
    with pytest.raises(StorageFull):
        make_room(busy=True)
    assert video.exists()


def test_attack_fill_the_disk(client, video_file, monkeypatch):
    """Many uploads: the old ones disappear and the volume stays small."""
    body = video_file.read_bytes()
    monkeypatch.setattr(config, "MAX_STORAGE_BYTES", len(body) * 3)
    for _ in range(8):
        answer = client.post("/videos", files={"file": body})
        assert answer.status_code == 201
    used = sum(f.stat().st_size for f in config.VIDEOS.iterdir())
    assert used <= len(body) * 4  # the limit plus the last upload
