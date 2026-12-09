"""free (openly licensed / public domain) movie streams"""
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('movies', sa.Column('stream_id', sa.String(), nullable=True))
    op.add_column('movies', sa.Column('stream_license', sa.String(), nullable=True))
    op.add_column('movies', sa.Column('stream_credit', sa.String(), nullable=True))


def downgrade():
    for column in ('stream_credit', 'stream_license', 'stream_id'):
        op.drop_column('movies', column)
