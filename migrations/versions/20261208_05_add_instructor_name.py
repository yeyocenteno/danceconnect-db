"""add instructor name

Revision ID: 20261208_05
Revises: 20261207_04_integridad
Create Date: 2026-12-08 11:24:27.632843

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20261208_05'
down_revision = '20261207_04_integridad'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('clases', sa.Column('instructor_name', sa.String(120), nullable=True))


def downgrade():
    op.drop_column('clases', 'instructor_name')
