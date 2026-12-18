"""Initial MAITREYI core schema

Revision ID: 20261218_0001
Revises:
Create Date: 2026-12-18 11:15:00
"""
from typing import Sequence, Union

from alembic import op

from app.infrastructure.database.models import Base

revision: str = "20261218_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
