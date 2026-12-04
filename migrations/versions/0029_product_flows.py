"""product_flows (spec 048, CR-022): who exports and imports each curated HS4 product; additive

Revision ID: 0029
Revises: 0028
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "product_flows",
        sa.Column("hs", sa.CHAR(4), primary_key=True),
        sa.Column("pos", sa.Integer(), nullable=False),  # curation order of GET /v1/products
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("category", sa.Text(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("total_usd", sa.Float(), nullable=False),
        sa.Column("exporters", JSONB(), nullable=False),
        sa.Column("importers", JSONB(), nullable=False),
        sa.Column("flows", JSONB(), nullable=False),
        sa.Column("source_ids", JSONB(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("product_flows")
