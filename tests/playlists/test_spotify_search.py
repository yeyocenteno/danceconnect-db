from unittest.mock import ANY


def test_search_playlists_uses_mocked_spotify_token_and_search(client, spotify_http):
    spotify_http.post.return_value.status_code = 200
    spotify_http.post.return_value.json.return_value = {
        "access_token": "mock-spotify-token",
        "expires_in": 3600,
    }
    spotify_http.get.return_value.status_code = 200
    spotify_http.get.return_value.json.return_value = {
        "playlists": {
            "items": [
                {
                    "id": "playlist-1",
                    "name": "Salsa",
                    "images": [{"url": "https://images.example.invalid/salsa.png"}],
                    "tracks": {"total": 12},
                    "external_urls": {"spotify": "https://open.spotify.com/playlist/example"},
                }
            ]
        }
    }

    response = client.get("/playlists/search", query_string={"q": "salsa"})

    assert response.status_code == 200
    assert response.get_json() == {
        "playlists": [
            {
                "id": "playlist-1",
                "name": "Salsa",
                "image_url": "https://images.example.invalid/salsa.png",
                "tracks_count": 12,
                "external_url": "https://open.spotify.com/playlist/example",
            }
        ]
    }
    spotify_http.post.assert_called_once_with(
        "https://accounts.spotify.com/api/token",
        headers=ANY,
        data={"grant_type": "client_credentials"},
        timeout=10,
    )
    spotify_http.get.assert_called_once_with(
        "https://api.spotify.com/v1/search",
        headers={"Authorization": "Bearer mock-spotify-token"},
        params={"q": "salsa", "type": "playlist", "limit": 5},
        timeout=10,
    )


def test_buscar_playlists_sin_q_devuelve_400_sin_llamar_a_spotify(client, spotify_http):
    respuesta = client.get("/playlists/search")

    assert respuesta.status_code == 400
    assert respuesta.get_json() == {"error": "Parámetro 'q' requerido"}
    spotify_http.post.assert_not_called()
    spotify_http.get.assert_not_called()
