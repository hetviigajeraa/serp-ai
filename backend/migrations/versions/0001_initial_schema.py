"""Initial SERP AI schema (baseline).

Creates every table defined in app/models/entities.py. Later schema changes should be
generated with:  alembic revision --autogenerate -m "describe change"

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-19
"""
from alembic import op

from app.database.session import Base
from app.models import entities  # noqa: F401

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
