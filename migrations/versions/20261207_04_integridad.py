"""Deduplicate relationships and enforce composite primary keys."""

import sqlalchemy as sa
from alembic import context, op


revision = "20261207_04_integridad"
down_revision = "20261207_02_eventos"
branch_labels = None
depends_on = None

_RELACIONES = (
    ("favoritos", "usuario_id", "clase_id"),
    ("seguidores", "follower_id", "followed_id"),
)


def upgrade():
    if context.is_offline_mode():
        raise RuntimeError("La deduplicación requiere una conexión a MySQL.")

    connection = op.get_bind()
    # Check both tables before modifying either one.
    for table, left, right in _RELACIONES:
        null_row = connection.execute(
            sa.text(f"SELECT 1 FROM `{table}` WHERE `{left}` IS NULL OR `{right}` IS NULL LIMIT 1")
        ).first()
        if null_row:
            raise RuntimeError(f"{table} contiene vínculos con NULL; deben resolverse antes de migrar.")

    for table, left, right in _RELACIONES:
        columns = f"`{left}`, `{right}`"
        duplicates = connection.execute(
            sa.text(f"SELECT {columns}, COUNT(*) FROM `{table}` GROUP BY {columns} HAVING COUNT(*) > 1")
        ).all()
        delete_copies = sa.text(
            f"DELETE FROM `{table}` WHERE `{left}` = :left_id AND `{right}` = :right_id LIMIT :copies"
        )
        for left_id, right_id, count in duplicates:
            connection.execute(
                delete_copies, {"left_id": left_id, "right_id": right_id, "copies": count - 1}
            )

        op.execute(
            f"ALTER TABLE `{table}` "
            f"MODIFY COLUMN `{left}` VARCHAR(100) NOT NULL, "
            f"MODIFY COLUMN `{right}` VARCHAR(100) NOT NULL, "
            f"ADD PRIMARY KEY ({columns})"
        )


def downgrade():
    for table, left, right in reversed(_RELACIONES):
        op.execute(
            f"ALTER TABLE `{table}` DROP PRIMARY KEY, "
            f"MODIFY COLUMN `{left}` VARCHAR(100) NULL, "
            f"MODIFY COLUMN `{right}` VARCHAR(100) NULL"
        )
