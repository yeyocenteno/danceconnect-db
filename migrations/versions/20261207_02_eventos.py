"""Add event fields to clases without rewriting application data."""

from alembic import op


revision = "20261207_02_eventos"
down_revision = "20261207_01_baseline"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        ALTER TABLE `clases`
            ADD COLUMN `postType` VARCHAR(20) NOT NULL DEFAULT 'class',
            ADD COLUMN `isFree` BOOLEAN NOT NULL DEFAULT FALSE,
            ADD COLUMN `price` DECIMAL(10,2) NULL,
            ADD COLUMN `currency` VARCHAR(3) NULL,
            ADD COLUMN `eventDate` DATETIME NULL,
            ADD COLUMN `location` VARCHAR(150) NULL,
            ADD COLUMN `address` VARCHAR(255) NULL,
            ADD COLUMN `spotifyPlaylistUrl` VARCHAR(255) NULL,
            ADD INDEX `ix_clases_post_type_event_date` (`postType`, `eventDate`)
        """
    )


def downgrade():
    op.execute(
        """
        ALTER TABLE `clases`
            DROP INDEX `ix_clases_post_type_event_date`,
            DROP COLUMN `postType`,
            DROP COLUMN `isFree`,
            DROP COLUMN `price`,
            DROP COLUMN `currency`,
            DROP COLUMN `eventDate`,
            DROP COLUMN `location`,
            DROP COLUMN `address`,
            DROP COLUMN `spotifyPlaylistUrl`
        """
    )
