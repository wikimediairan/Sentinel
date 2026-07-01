"""widen user locale column for translatewiki codes

Revision ID: 005
Revises: 004
Create Date: 2026-07-01

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "users",
        "locale",
        existing_type=sa.String(8),
        type_=sa.String(16),
        existing_nullable=False,
        existing_server_default="en",
    )


def downgrade() -> None:
    op.alter_column(
        "users",
        "locale",
        existing_type=sa.String(16),
        type_=sa.String(8),
        existing_nullable=False,
        existing_server_default="en",
    )