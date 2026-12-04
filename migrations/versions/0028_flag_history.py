"""flag_history (spec 047, contract v1.19): the flags a country has had, with period; additive

Revision ID: 0028
Revises: 0027
"""
import sqlalchemy as sa
from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "flag_history",
        sa.Column("iso2", sa.CHAR(2), sa.ForeignKey("polities.iso2"), primary_key=True),
        sa.Column("pos", sa.Integer(), primary_key=True),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("image", sa.Text(), nullable=False),  # Commons file name, without "File:"
        sa.Column("start_year", sa.Integer(), nullable=True),
        sa.Column("start_precision", sa.Text(), nullable=True),
        sa.Column("end_year", sa.Integer(), nullable=True),
        sa.Column("end_precision", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("flag_history")
