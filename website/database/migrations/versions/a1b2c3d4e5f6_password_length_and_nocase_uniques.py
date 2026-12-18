"""Widen password hashes and make email/username case-insensitive unique

Revision ID: a1b2c3d4e5f6
Revises: de408b9a95c7
Create Date: 2026-04-18 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'a1b2c3d4e5f6'
down_revision = 'de408b9a95c7'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('Users', schema=None) as batch_op:
        batch_op.alter_column(
            'password',
            existing_type=sa.VARCHAR(length=150),
            type_=sa.String(length=255),
            existing_nullable=False,
        )
        batch_op.alter_column(
            'email',
            existing_type=sa.VARCHAR(length=150),
            type_=sa.String(length=150, collation='NOCASE'),
            existing_nullable=False,
        )
        batch_op.alter_column(
            'username',
            existing_type=sa.VARCHAR(length=150),
            type_=sa.String(length=150, collation='NOCASE'),
            existing_nullable=False,
        )


def downgrade():
    with op.batch_alter_table('Users', schema=None) as batch_op:
        batch_op.alter_column(
            'username',
            existing_type=sa.String(length=150, collation='NOCASE'),
            type_=sa.VARCHAR(length=150),
            existing_nullable=False,
        )
        batch_op.alter_column(
            'email',
            existing_type=sa.String(length=150, collation='NOCASE'),
            type_=sa.VARCHAR(length=150),
            existing_nullable=False,
        )
        batch_op.alter_column(
            'password',
            existing_type=sa.String(length=255),
            type_=sa.VARCHAR(length=150),
            existing_nullable=False,
        )
