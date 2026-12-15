"""research feedback form (v2)

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-30 12:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('feedback', schema=None) as batch_op:
        batch_op.add_column(sa.Column('form_version', sa.String(length=8), nullable=True))
        batch_op.add_column(sa.Column('resolved', sa.String(length=8), nullable=True))
        batch_op.add_column(sa.Column('issues', sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column('alternative', sa.String(length=20), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('feedback', schema=None) as batch_op:
        batch_op.drop_column('alternative')
        batch_op.drop_column('issues')
        batch_op.drop_column('resolved')
        batch_op.drop_column('form_version')
