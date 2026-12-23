"""P1 endpoints."""
import pytest

from app import config, deps


def probe(client_bytes, extension):
    """ffprobe the bytes of an answer."""
    path = config.TMP / f"answer.{extension}"
    path.write_bytes(client_bytes)
    data = deps.ffmpeg.probe(path, "-show_streams",
                             formats="png_pipe,jpeg_pipe,image2")
    return data["streams"][0]


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_resize_keeps_aspect_ratio(client, image):
    answer = client.post("/image/resize", files={"file": image},
                         data={"factor": 2})
    assert answer.status_code == 200
    stream = probe(answer.content, "png")
    assert (stream["width"], stream["height"]) == (160, 120)


@pytest.mark.parametrize("mode,pix_fmt", [
    ("4:4:4", "yuvj444p"), ("4:2:2", "yuvj422p"), ("4:2:0", "yuvj420p")])
def test_chroma(client, image, mode, pix_fmt):
    answer = client.post("/image/chroma", files={"file": image},
                         data={"mode": mode})
    assert probe(answer.content, "jpg")["pix_fmt"] == pix_fmt


def test_battle_hits_the_target(client, image):
    result = client.post("/battle", files={"file": image},
                         data={"target_kb": 12}).json()
    # Fair battle: JPEG2000 never gets more bytes than JPEG
    assert result["jpeg2000"]["size_bytes"] <= result["jpeg"]["size_bytes"]
    for codec in ("jpeg", "jpeg2000"):
        assert result[codec]["target_reached"]
        assert result[codec]["size_bytes"] <= 12 * 1024
        assert result[codec]["psnr_db"] > 20
        assert 0 < result[codec]["ssim"] <= 1


def test_battle_says_when_target_is_impossible(client, image):
    result = client.post("/battle", files={"file": image},
                         data={"target_kb": 0.1}).json()
    assert result["jpeg"]["target_reached"] is False


def test_rgb_out_of_range(client):
    answer = client.post("/color/rgb-to-yuv", json={"r": 256, "g": 0, "b": 0})
    assert answer.status_code == 422


def test_rgb_to_yuv(client):
    """Pure red: same BT.601 reference values as in the S1 tests."""
    answer = client.post("/color/rgb-to-yuv", json={"r": 255, "g": 0, "b": 0})
    assert answer.json() == {"y": 82, "u": 90, "v": 240}


def test_mini_jpeg_quality(client, image):
    low, high = [client.post("/jpeg/encode", files={"file": image},
                             data={"quality": q}).json() for q in (10, 90)]
    assert low["size_bytes"] < high["size_bytes"]
    assert 15 < low["psnr_db"] < high["psnr_db"]


def test_resize_too_small(client, image):
    answer = client.post("/image/resize", files={"file": image},
                         data={"factor": 64, "algorithm": "area"})
    assert answer.status_code == 200  # 320x240 -> 5x4
    tiny = client.post("/image/resize", files={"file": answer.content},
                       data={"factor": 64})
    assert tiny.status_code == 422
