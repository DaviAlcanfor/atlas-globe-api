"""country_partner_trade (spec 046, contract v1.18): products each way between a country and each top partner; additive

Revision ID: 0027
Revises: 0026
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "country_partner_trade",
        sa.Column("iso2", sa.CHAR(2), sa.ForeignKey("polities.iso2"), primary_key=True),
        sa.Column("partner", sa.CHAR(2), primary_key=True),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("exports_usd", sa.Float(), nullable=True),
        sa.Column("imports_usd", sa.Float(), nullable=True),
        sa.Column("top_exports", JSONB(), nullable=False),
        sa.Column("top_imports", JSONB(), nullable=False),
        sa.Column("source_ids", JSONB(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("country_partner_trade")
