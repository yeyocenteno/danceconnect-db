import re
from datetime import datetime, time, timezone
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from database import Clase, Usuario, db, favoritos


POST_TYPES = ("class", "event")
MEXICO_CITY = ZoneInfo("America/Mexico_City")
_REQUIRED_FIELDS = {
    "title": "name",
    "discipline": "discipline",
    "difficulty": "difficulty",
    "imageUrl": "thumbnailUrl",
}
_TEXT_FIELDS = {
    "title": ("name", 100),
    "instructorName": ("instructor_name", 120),
    "description": ("description", None),
    "style": ("style", 50),
    "discipline": ("discipline", 50),
    "subdiscipline": ("subdiscipline", 80),
    "difficulty": ("difficulty", 50),
    "imageUrl": ("thumbnailUrl", 255),
    "videoUrl": ("videoUrl", 255),
    "location": ("location", 150),
    "address": ("address", 255),
}
_CLOCK_TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?")
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T.+)?")
_CENT = Decimal("0.01")
_MAX_PRICE = Decimal("99999999.99")


def _text(value, field, limit):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{field} debe ser texto")
    value = value.strip()
    if limit is not None and len(value) > limit:
        raise ValueError(f"{field} admite hasta {limit} caracteres")
    return value or None


def _clock_time(value, field):
    value = _text(value, field, None)
    if value is not None and not _CLOCK_TIME.fullmatch(value):
        raise ValueError(f"{field} debe ser una hora HH:MM o HH:MM:SS")
    return value


def _event_date(value):
    if value is None:
        return None
    if not isinstance(value, str) or not _ISO_DATE.fullmatch(value):
        raise ValueError("eventDate debe ser una fecha ISO 8601 válida")
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=MEXICO_CITY)
        utc_date = parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError):
        raise ValueError("eventDate debe ser una fecha ISO 8601 válida") from None
    if utc_date.year < 1000:
        raise ValueError("eventDate está fuera del rango permitido")
    return utc_date.replace(tzinfo=None, microsecond=0)


def _price(value):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError("price debe ser un decimal no negativo o null")
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("price debe ser un decimal no negativo o null") from None
    if not amount.is_finite() or not 0 <= amount <= _MAX_PRICE:
        raise ValueError("price debe estar entre 0 y 99999999.99")
    if amount != amount.quantize(_CENT):
        raise ValueError("price admite hasta dos decimales")
    return amount


def _currency(value):
    code = _text(value, "currency", 3)
    if code is not None and not re.fullmatch(r"[A-Za-z]{3}", code):
        raise ValueError("currency debe ser un código de tres letras")
    return code.upper() if code else None


def _spotify_url(value):
    url = _text(value, "spotifyPlaylistUrl", 255)
    if url is None:
        return None
    error = "spotifyPlaylistUrl debe ser una URL HTTPS de open.spotify.com"
    if "\\" in url or any(char.isspace() for char in url):
        raise ValueError(error)
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError(error) from None
    if (
        parsed.scheme != "https"
        or host != "open.spotify.com"
        or port not in (None, 443)
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError(error)
    return url


def class_changes(payload, existing=None):
    """Validate a new class or a partial update before changing the ORM object."""
    changes = {
        column: _text(payload[field], field, limit)
        for field, (column, limit) in _TEXT_FIELDS.items()
        if field in payload
    }

    def effective(column):
        return changes.get(column, getattr(existing, column, None))

    if existing is None or "discipline" in changes:
        changes["discipline"] = effective("discipline") or effective("style")
    missing = [
        field for field, column in _REQUIRED_FIELDS.items()
        if (existing is None or column in changes) and not effective(column)
    ]
    if missing:
        raise ValueError(f"Faltan campos requeridos: {', '.join(missing)}")

    if existing is None:
        changes["style"] = effective("style") or effective("subdiscipline") or effective("discipline")
        changes.setdefault("description", "Aprende los mejores pasos en esta clase...")
        changes.setdefault("videoUrl", "")
        changes.update(duration=60, postType="class", isFree=False)

    if "startTime" in payload or "time" in payload:
        changes["startTime"] = _clock_time(payload.get("startTime"), "startTime")
        if changes["startTime"] is None and "time" in payload:
            changes["startTime"] = _clock_time(payload["time"], "startTime")
    if "endTime" in payload:
        changes["endTime"] = _clock_time(payload["endTime"], "endTime")
    if "startTime" in changes or "endTime" in changes:
        start = _clock_time(effective("startTime"), "startTime")
        end = _clock_time(effective("endTime"), "endTime")
        if start and end and time.fromisoformat(end) < time.fromisoformat(start):
            raise ValueError("endTime no puede ser anterior a startTime")

    if "duration" in payload:
        changes["duration"] = payload["duration"]
    if "postType" in payload:
        if payload["postType"] not in POST_TYPES:
            raise ValueError("postType debe ser class o event")
        changes["postType"] = payload["postType"]
    if "isFree" in payload:
        if not isinstance(payload["isFree"], bool):
            raise ValueError("isFree debe ser booleano")
        changes["isFree"] = payload["isFree"]

    for field, validate in (
        ("eventDate", _event_date),
        ("price", _price),
        ("currency", _currency),
        ("spotifyPlaylistUrl", _spotify_url),
    ):
        if field in payload:
            changes[field] = validate(payload[field])

    if effective("postType") == "event" and effective("eventDate") is None:
        raise ValueError("eventDate es obligatoria para eventos")
    if effective("isFree"):
        changes["price"] = None
    if effective("price") is not None and not effective("currency"):
        changes["currency"] = "MXN"
    return changes


def class_payload_query():
    favorite_count = (
        db.select(db.func.count())
        .select_from(favoritos)
        .where(favoritos.c.clase_id == Clase.id)
        .correlate(Clase)
        .scalar_subquery()
    )
    return (
        db.select(Clase, Usuario, favorite_count)
        .select_from(Clase)
        .outerjoin(Usuario, Usuario.id == Clase.publisherId)
    )


def serialize_class(clase, instructor, favorite_count):
    published_at = clase.publishDate.replace(tzinfo=timezone.utc) if clase.publishDate else None
    event_date = clase.eventDate.replace(tzinfo=timezone.utc) if clase.eventDate else None
    date_source = event_date or published_at
    local_date = date_source.astimezone(MEXICO_CITY).date().isoformat() if date_source else ""
    instructor_name = (clase.instructor_name or "").strip()
    publisher_name = instructor.name if instructor else None
    publisher_username = instructor.username if instructor else None

    return {
        "id": str(clase.id),
        "publisherId": str(clase.publisherId or ""),
        "publisherUsername": publisher_username or publisher_name or "Usuario Desconocido",
        "publisherImageUrl": (instructor.picture if instructor else None) or "",
        "publishDate": published_at.date().isoformat() if published_at else "",
        "title": clase.name or "Sin título",
        "description": clase.description or "",
        "style": clase.style or "",
        "discipline": clase.discipline or "",
        "subdiscipline": clase.subdiscipline,
        "startTime": clase.startTime,
        "endTime": clase.endTime,
        "time": clase.startTime or "",
        "difficulty": clase.difficulty or "",
        "date": local_date,
        "imageUrl": clase.thumbnailUrl or "https://via.placeholder.com/300",
        "videoUrl": clase.videoUrl or "",
        "duration": clase.duration if clase.duration is not None else 0,
        "instructorName": instructor_name or publisher_name or "Instructor Desconocido",
        "isAvailable": True,
        "totalFavorites": favorite_count,
        "postType": clase.postType,
        "isFree": clase.isFree,
        "price": float(clase.price) if clase.price is not None else None,
        "currency": clase.currency,
        "eventDate": event_date.isoformat() if event_date else None,
        "location": clase.location,
        "address": clase.address,
        "spotifyPlaylistUrl": clase.spotifyPlaylistUrl,
        "free": clase.isFree or clase.price == 0,
    }
