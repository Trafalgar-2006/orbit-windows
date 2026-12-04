"""The wheel pauses what's playing and plays it again; it never starts what the user paused."""
import asyncio
import sys
import types

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows media sessions")


class Player:
    def __init__(self, aumid, status):
        self.source_app_user_model_id = aumid
        self.status = status
        self.calls = []

    def get_playback_info(self):
        return types.SimpleNamespace(playback_status=self.status)

    async def try_pause_async(self):
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionPlaybackStatus as S
        self.calls.append("pause")
        self.status = S.PAUSED
        return True

    async def try_play_async(self):
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionPlaybackStatus as S
        self.calls.append("play")
        self.status = S.PLAYING
        return True


@pytest.fixture
def media():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionPlaybackStatus as S
    from orbit.platform.windows import output
    players = {"chrome": Player("Chrome", S.PLAYING), "spotify": Player("Spotify.exe", S.PAUSED),
               "orbit": Player("Orbit.exe", S.PLAYING)}
    out = output.WindowsOutput.__new__(output.WindowsOutput)
    out._mgr = types.SimpleNamespace(get_sessions=lambda: list(players.values()))
    out.media_source = types.SimpleNamespace(own_aumid="Orbit.exe", ensure_focus=lambda: None)
    out._held, out._media_lock = [], None
    run = lambda coro: asyncio.run(coro)                    # noqa: E731
    return out, players, run, S


def test_pauses_only_what_plays_and_plays_only_that_again(media):
    out, p, run, S = media
    run(out._pause_playing())
    assert p["chrome"].calls == ["pause"] and p["spotify"].calls == [] and p["orbit"].calls == []
    run(out._resume_paused())
    assert p["chrome"].calls == ["pause", "play"] and p["spotify"].calls == []   # Spotify was paused by you


def test_never_starts_what_the_user_changed_meanwhile(media):
    out, p, run, S = media
    run(out._pause_playing())
    p["chrome"].status = S.STOPPED                          # closed the video while the wheel was open
    run(out._resume_paused())
    assert p["chrome"].calls == ["pause"]
    run(out._resume_paused())                               # a second close does nothing
    assert p["chrome"].calls == ["pause"]


def test_nothing_playing_means_nothing_to_do(media):
    out, p, run, S = media
    p["chrome"].status = S.PAUSED
    run(out._pause_playing())
    run(out._resume_paused())
    assert all(pl.calls == [] for pl in p.values())
