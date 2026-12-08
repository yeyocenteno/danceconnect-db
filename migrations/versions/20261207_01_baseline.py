"""Baseline of the MySQL 8.4 production schema captured on 2026-12-07."""

from alembic import op


revision = "20261207_01_baseline"
down_revision = None
branch_labels = None
depends_on = None


_CREATE_TABLES = (
    """CREATE TABLE `usuarios` (
  `id` varchar(100) NOT NULL,
  `email` varchar(120) NOT NULL,
  `name` varchar(100) DEFAULT NULL,
  `username` varchar(50) DEFAULT NULL,
  `picture` varchar(255) DEFAULT NULL,
  `role` varchar(20) DEFAULT NULL,
  `bio` text,
  `favorite_styles` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `email` (`email`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci""",
    """CREATE TABLE `clases` (
  `id` varchar(100) NOT NULL,
  `publisherId` varchar(100) NOT NULL,
  `name` varchar(100) DEFAULT NULL,
  `description` text,
  `style` varchar(50) DEFAULT NULL,
  `difficulty` varchar(50) DEFAULT NULL,
  `thumbnailUrl` varchar(255) DEFAULT NULL,
  `videoUrl` varchar(255) DEFAULT NULL,
  `duration` int DEFAULT NULL,
  `publishDate` datetime DEFAULT NULL,
  `discipline` varchar(50) DEFAULT NULL,
  `subdiscipline` varchar(80) DEFAULT NULL,
  `startTime` varchar(10) DEFAULT NULL,
  `endTime` varchar(10) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `publisherId` (`publisherId`),
  CONSTRAINT `clases_ibfk_1` FOREIGN KEY (`publisherId`) REFERENCES `usuarios` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci""",
    """CREATE TABLE `favoritos` (
  `usuario_id` varchar(100) DEFAULT NULL,
  `clase_id` varchar(100) DEFAULT NULL,
  KEY `usuario_id` (`usuario_id`),
  KEY `clase_id` (`clase_id`),
  CONSTRAINT `favoritos_ibfk_1` FOREIGN KEY (`usuario_id`) REFERENCES `usuarios` (`id`),
  CONSTRAINT `favoritos_ibfk_2` FOREIGN KEY (`clase_id`) REFERENCES `clases` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci""",
    """CREATE TABLE `seguidores` (
  `follower_id` varchar(100) DEFAULT NULL,
  `followed_id` varchar(100) DEFAULT NULL,
  KEY `follower_id` (`follower_id`),
  KEY `followed_id` (`followed_id`),
  CONSTRAINT `seguidores_ibfk_1` FOREIGN KEY (`follower_id`) REFERENCES `usuarios` (`id`),
  CONSTRAINT `seguidores_ibfk_2` FOREIGN KEY (`followed_id`) REFERENCES `usuarios` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci""",
    """CREATE TABLE `vista_clase_detalle` (
  `id` varchar(36) NOT NULL,
  `description` text,
  `videoUrl` varchar(255) DEFAULT NULL,
  `duration` int DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci""",
    """CREATE TABLE `vista_clase_feed` (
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci""",
)


def upgrade():
    for ddl in _CREATE_TABLES:
        op.execute(ddl)


def downgrade():
    op.drop_table("vista_clase_feed")
    op.drop_table("vista_clase_detalle")
    op.drop_table("seguidores")
    op.drop_table("favoritos")
    op.drop_table("clases")
    op.drop_table("usuarios")
