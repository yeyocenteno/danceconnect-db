"""Opt-in cleanup of the empty legacy class tables.

Keep outside versions/ until the production cleanup has been approved.
"""

import sqlalchemy as sa
from alembic import context, op


revision = "20261207_03_opcional"
down_revision = "20261207_04_integridad"
branch_labels = None
depends_on = None


def upgrade():
    if context.is_offline_mode():
        raise RuntimeError("La limpieza opcional requiere verificar las tablas en línea.")

    connection = op.get_bind()
    for table in ("vista_clase_feed", "vista_clase_detalle"):
        if connection.execute(sa.text(f"SELECT 1 FROM `{table}` LIMIT 1")).first():
            raise RuntimeError(f"{table} contiene datos; se canceló el borrado.")

    op.execute("DROP TABLE `vista_clase_feed`, `vista_clase_detalle`")


def downgrade():
    op.execute(
        """
        CREATE TABLE `vista_clase_detalle` (
            `id` varchar(36) NOT NULL,
            `description` text,
            `videoUrl` varchar(255) DEFAULT NULL,
            `duration` int DEFAULT NULL,
            PRIMARY KEY (`id`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
        """
    )
    op.execute(
        """
        CREATE TABLE `vista_clase_feed` (
            `id` varchar(36) NOT NULL,
            `publisherId` varchar(36) DEFAULT NULL,
            `name` varchar(255) DEFAULT NULL,
            `style` varchar(50) DEFAULT NULL,
            `difficulty` varchar(50) DEFAULT NULL,
            `thumbnailUrl` varchar(255) DEFAULT NULL,
            `publishDate` datetime DEFAULT NULL,
            PRIMARY KEY (`id`),
            KEY `publisherId` (`publisherId`),
            CONSTRAINT `vista_clase_feed_ibfk_1` FOREIGN KEY (`publisherId`) REFERENCES `usuarios` (`id`)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
        """
    )
