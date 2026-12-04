from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests


@pytest.fixture
def google_tokeninfo(monkeypatch):
    from routes import google_auth

    get = Mock(spec=requests.get)
    monkeypatch.setattr(google_auth, "GOOGLE_CLIENT_ID", "test-google-audience")
    # Replace this route's HTTP client without affecting Spotify's HTTP mocks.
    monkeypatch.setattr(google_auth, "requests", SimpleNamespace(get=get))
    return get
