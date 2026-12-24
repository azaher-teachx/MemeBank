"""Add Comments table for nested Markdown comments

Revision ID: b7c8d9e0f1a2
Revises: a1b2c3d4e5f6
Create Date: 2026-12-24 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'b7c8d9e0f1a2'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'Comments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('meme_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('parent_id', sa.Integer(), nullable=True),
        sa.Column('body', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('edited_at', sa.DateTime(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ['meme_id'],
            ['Memes.id'],
            name='fk_Comments_meme_id_Memes',
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['parent_id'],
            ['Comments.id'],
            name='fk_Comments_parent_id_Comments',
            ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['user_id'],
            ['Users.id'],
            name='fk_Comments_user_id_Users',
        ),
        sa.PrimaryKeyConstraint('id', name='pk_Comments'),
    )
    with op.batch_alter_table('Comments', schema=None) as batch_op:
        batch_op.create_index('ix_Comments_meme_id', ['meme_id'], unique=False)
        batch_op.create_index('ix_Comments_parent_id', ['parent_id'], unique=False)


def downgrade():
    with op.batch_alter_table('Comments', schema=None) as batch_op:
        batch_op.drop_index('ix_Comments_parent_id')
        batch_op.drop_index('ix_Comments_meme_id')
    op.drop_table('Comments')
