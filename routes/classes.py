from datetime import datetime, timezone

from flask import Blueprint, abort, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from database import Clase, Usuario, db, favoritos
from ids import generar_uuid
from routes.class_payload import MEXICO_CITY, POST_TYPES, class_changes


classes_bp = Blueprint("classes", __name__, url_prefix="/classes")
_MAX_PAGE_SIZE = 50
_UNPAGINATED_LIMIT = 500
_MAX_OFFSET = 2**63 - 1


def _utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _query_integer(value, name, default, minimum, maximum):
    if value is None:
        return default
    error = f"{name} debe ser un entero entre {minimum} y {maximum}"
    if not value.isascii() or not value.isdecimal() or len(value) > 19:
        raise ValueError(error)
    number = int(value)
    if not minimum <= number <= maximum:
        raise ValueError(error)
    return number


def _feed_select(args):
    for name in ("type", "free", "limit", "offset"):
        if len(args.getlist(name)) > 1:
            raise ValueError(f"{name} solo puede enviarse una vez")

    post_type = args.get("type")
    if post_type is not None and post_type not in POST_TYPES:
        raise ValueError("type debe ser class o event")

    free = args.get("free")
    if free is not None and free != "true":
        raise ValueError("free debe ser true")

    limit = _query_integer(args.get("limit"), "limit", _UNPAGINATED_LIMIT, 1, _MAX_PAGE_SIZE)
    offset = _query_integer(args.get("offset"), "offset", 0, 0, _MAX_OFFSET)

    statement = _class_select()
    if post_type is not None:
        statement = statement.where(Clase.postType == post_type)
    if free == "true":
        statement = statement.where(db.or_(Clase.isFree.is_(True), Clase.price == 0))

    if post_type == "event":
        now = _utc_now()
        upcoming = Clase.eventDate >= now
        statement = statement.order_by(
            db.case((upcoming, 0), (Clase.eventDate.is_not(None), 1), else_=2),
            db.case((upcoming, Clase.eventDate)).asc(),
            db.case((Clase.eventDate < now, Clase.eventDate)).desc(),
            Clase.id.asc(),
        )
    else:
        statement = statement.order_by(Clase.publishDate.desc(), Clase.id.asc())
    return statement.limit(limit).offset(offset)


def _class_select():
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


def _serialize_class(clase, instructor, favorite_count):
    published_at = clase.publishDate.replace(tzinfo=timezone.utc) if clase.publishDate else None
    event_date = clase.eventDate.replace(tzinfo=timezone.utc) if clase.eventDate else None
    date_source = event_date or published_at
    local_date = date_source.astimezone(MEXICO_CITY).date().isoformat() if date_source else ""
    instructor_name = instructor.name if instructor else None
    publisher_username = instructor.username if instructor else None

    return {
        "id": str(clase.id),
        "publisherId": str(clase.publisherId or ""),
        "publisherUsername": publisher_username or instructor_name or "Usuario Desconocido",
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
        "instructorName": instructor_name or "Instructor Desconocido",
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


@classes_bp.route("/", methods=["GET"], strict_slashes=False)
def get_all_classes():
    try:
        statement = _feed_select(request.args)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400
    rows = db.session.execute(statement)
    return jsonify([_serialize_class(*row) for row in rows]), 200


@classes_bp.route("/<string:class_id>", methods=["GET"])
def get_class_by_id(class_id):
    row = db.session.execute(_class_select().where(Clase.id == class_id)).one_or_none()
    if row is None:
        return abort(404, description="Clase no encontrada")
    return jsonify(_serialize_class(*row)), 200


@classes_bp.route("/me", methods=["GET"])
@jwt_required()
def get_my_classes():
    rows = db.session.execute(_class_select().where(Clase.publisherId == get_jwt_identity()))
    return jsonify([_serialize_class(*row) for row in rows]), 200


@classes_bp.route("/", methods=["POST"], strict_slashes=False)
@jwt_required()
def create_class():
    current_user_id = get_jwt_identity()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not payload:
        return jsonify({"error": "JSON inválido"}), 400

    try:
        changes = class_changes(payload)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    instructor = db.session.get(Usuario, current_user_id)
    if instructor is None:
        return jsonify({"error": "El usuario autenticado no existe en la base de datos"}), 404

    clase = Clase(
        id=generar_uuid(),
        publisherId=current_user_id,
        publishDate=_utc_now(),
        **changes,
    )
    db.session.add(clase)
    db.session.commit()
    return jsonify(_serialize_class(clase, instructor, 0)), 201


@classes_bp.route("/<string:class_id>", methods=["PUT"])
@jwt_required()
def update_class(class_id):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not payload:
        return jsonify({"error": "JSON inválido"}), 400

    clase = db.session.get(Clase, class_id)
    if clase is None:
        return abort(404, description=f"Clase con ID {class_id} no encontrada para actualizar")
    if clase.publisherId != get_jwt_identity():
        return abort(403, description="No tienes permiso para editar esta clase.")

    try:
        changes = class_changes(payload, clase)
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    for column, value in changes.items():
        setattr(clase, column, value)
    db.session.commit()
    return jsonify({"mensaje": "Clase actualizada exitosamente en MySQL"}), 200


@classes_bp.route("/<string:class_id>", methods=["DELETE"])
@jwt_required()
def delete_class(class_id):
    current_user_id = get_jwt_identity()

    clase = Clase.query.get(class_id)
    if not clase:
        return abort(404, description=f"Clase con ID {class_id} no encontrada para eliminar")

    if clase.publisherId != current_user_id:
        return abort(403, description="No tienes permiso para eliminar esta clase.")

    db.session.delete(clase)
    db.session.commit()

    return jsonify({"mensaje": f"Clase {class_id} eliminada de forma permanente"}), 200
