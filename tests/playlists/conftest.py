import secrets
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests


@pytest.fixture
def spotify_http(monkeypatch):
    import shared
    from routes import playlists

    post = Mock(spec=requests.post)
    get = Mock(spec=requests.get)
    monkeypatch.setattr(shared, "SPOTIFY_CLIENT_ID", "test-spotify-client")
    monkeypatch.setattr(shared, "SPOTIFY_CLIENT_SECRET", secrets.token_urlsafe(16))
    monkeypatch.setattr(shared, "_spotify_token_cache", {"access_token": None, "expires_at": 0})
    monkeypatch.setattr(shared, "requests", SimpleNamespace(post=post))
    monkeypatch.setattr(playlists, "requests", SimpleNamespace(get=get))
    return SimpleNamespace(post=post, get=get)
