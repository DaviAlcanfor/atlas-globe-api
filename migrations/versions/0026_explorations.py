"""explorations (spec 045, contract v1.17): guided explorations from content/explorations.yaml; additive

Revision ID: 0026
Revises: 0025
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "explorations",
        sa.Column("id", sa.Text(), primary_key=True),
        sa.Column("ord", sa.Integer(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("steps", JSONB(), nullable=False),
        sa.Column("sources", JSONB(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("explorations")
