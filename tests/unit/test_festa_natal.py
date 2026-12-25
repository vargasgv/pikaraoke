"""Guards for the party branch: guest input, host-only controls, waiting for the TV."""

from unittest.mock import MagicMock, patch

import pytest
from flask import Flask

from pikaraoke.karaoke import Karaoke
from pikaraoke.lib.youtube_dl import build_ytdl_download_command, canonical_youtube_url
from pikaraoke.routes.controller import controller_bp
from pikaraoke.routes.search import search_bp


@pytest.mark.parametrize("url", ["--exec=id", "https://evil.example/x", ""])
def test_guest_text_that_is_not_youtube_is_refused(url):
    app = Flask(__name__)
    app.register_blueprint(search_bp)
    k = MagicMock()
    body = {"song_url": url, "song_added_by": "Ana", "song_title": "x", "queue": True}
    with patch("pikaraoke.routes.search.get_karaoke_instance", return_value=k):
        assert app.test_client().post("/download", json=body).status_code == 400
    k.download_manager.queue_download.assert_not_called()


def test_url_is_rebuilt_and_kept_after_the_option_terminator():
    url = canonical_youtube_url("https://youtu.be/dQw4w9WgXcQ?si=abc")
    assert url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert build_ytdl_download_command(url, "/tmp")[-2:] == ["--", url]


@pytest.mark.parametrize(
    "path", ["/skip", "/pause", "/restart", "/transpose/1", "/volume/0.5", "/vol_up", "/vol_down"]
)
def test_guest_cannot_control_playback(path):
    app = Flask(__name__)
    app.register_blueprint(controller_bp)
    with patch("pikaraoke.routes.controller.is_admin", return_value=False):
        assert app.test_client().post(path).status_code == 403


@pytest.mark.parametrize("tv_open", [False, True])
def test_queue_waits_for_a_tv(tv_open):
    k = Karaoke.__new__(Karaoke)
    k.url = ""
    k.splash_connected = tv_open
    k.loop_interval = 1
    k.preferences = MagicMock(get_or_default=MagicMock(return_value=0))
    k.playback_controller = MagicMock(is_playing=False, now_playing=None)
    k.queue_manager = MagicMock(queue=[{}])
    k.queue_manager.pop_next.return_value = None
    k._playback_lock = MagicMock()
    k.reset_now_playing = MagicMock(side_effect=lambda: setattr(k, "running", False))
    k.handle_run_loop = lambda: setattr(k, "running", False)
    k.run()
    assert k.queue_manager.pop_next.called is tv_open
