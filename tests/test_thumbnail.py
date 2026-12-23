"""S2 ex 10: the same tests for the endpoint of both AIs."""
import pytest

from app import config, deps


def get(client, video_id, **params):
    """Ask for a thumbnail."""
    return client.get(f"/videos/{video_id}/thumbnail", params=params)


def test_is_a_jpeg_of_the_same_size(client, video_id):
    answer = get(client, video_id, t=1)
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "image/jpeg"
    path = config.TMP / "thumbnail_answer.jpg"
    path.write_bytes(answer.content)
    stream = deps.ffmpeg.probe(path, "-show_streams",
                               formats="jpeg_pipe,image2")["streams"][0]
    path.unlink()
    assert (stream["width"], stream["height"]) == (640, 480)


def test_t_changes_the_image(client, video_id):
    assert get(client, video_id, t=0).content != get(
        client, video_id, t=2).content


def test_t_is_optional(client, video_id):
    assert get(client, video_id).status_code == 200


def test_negative_t(client, video_id):
    assert get(client, video_id, t=-1).status_code == 422


def test_t_after_the_end(client, video_id):
    assert get(client, video_id, t=100).status_code == 422


def test_unknown_video(client):
    assert get(client, "a" * 32, t=0).status_code == 404


def test_no_files_left(client, video_id):
    def files():
        return {p for p in config.DATA_DIR.rglob("*") if p.is_file()}
    before = files()
    get(client, video_id, t=1)
    assert files() == before


@pytest.mark.parametrize("t", [2.97, 3.0, 0.00001])
def test_hard_moments(client, video_id, t):
    """Added after seeing both codes: Gemini's one fails in these."""
    assert get(client, video_id, t=t).status_code == 200
