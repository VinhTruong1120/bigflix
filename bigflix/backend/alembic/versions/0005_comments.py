"""movie comments"""
from alembic import op
import sqlalchemy as sa

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('comments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('movie_id', sa.Integer(), sa.ForeignKey('movies.id'), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.create_index('ix_comments_movie_created', 'comments', ['movie_id', 'created_at'])
    op.create_index('ix_comments_user_id', 'comments', ['user_id'])


def downgrade():
    op.drop_index('ix_comments_user_id', table_name='comments')
    op.drop_index('ix_comments_movie_created', table_name='comments')
    op.drop_table('comments')
