"""wider second-pass retrieval and related documents

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-25 22:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('interactions', schema=None) as batch_op:
        batch_op.add_column(sa.Column('extra_retrievals', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('related_docs', sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('interactions', schema=None) as batch_op:
        batch_op.drop_column('related_docs')
        batch_op.drop_column('extra_retrievals')
