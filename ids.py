import uuid


def generar_uuid():
    """Genera un ID único global (UUID v4) para las nuevas clases."""
    return str(uuid.uuid4())
