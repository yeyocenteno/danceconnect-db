import base64
import os
import time

import requests

import config  # Carga las variables de .env antes de leer las credenciales.

SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")


_spotify_token_cache = {
    "access_token": None,
    "expires_at": 0
}

def _spotify_get_token():
    """Obtiene y almacena en caché el token de Spotify."""
    global _spotify_token_cache

    if (_spotify_token_cache["access_token"] and time.time() < _spotify_token_cache["expires_at"]):
        return _spotify_token_cache["access_token"]

    # 1. URL OFICIAL
    url = "https://accounts.spotify.com/api/token"

    # DEBUG: Verifica si tienes las credenciales cargadas
    if not SPOTIFY_CLIENT_ID or not SPOTIFY_CLIENT_SECRET:
        print(f"ERROR CRÍTICO: SPOTIFY_CLIENT_ID o SECRET están vacíos. Revisa tu .env")
        return None

    # 2. Autenticación
    auth_string = f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_CLIENT_SECRET}"
    b64_auth = base64.b64encode(auth_string.encode()).decode()

    headers = {
        "Authorization": f"Basic {b64_auth}",
        "Content-Type": "application/x-www-form-urlencoded"
    }

    payload = {"grant_type": "client_credentials"}

    try:
        resp = requests.post(url, data=payload, headers=headers, timeout=10)

        if resp.status_code != 200:
            print(f"DEBUG: Respuesta error Spotify: {resp.text}")
            return None

        data = resp.json()
        _spotify_token_cache["access_token"] = data["access_token"]
        _spotify_token_cache["expires_at"] = time.time() + data["expires_in"]

        return _spotify_token_cache["access_token"]

    except Exception as e:
        print(f"Error crítico en _spotify_get_token: {e}")
        return None
