"""allow rate/like/dislike events in watch_events"""
import sqlalchemy as sa
from alembic import op

revision = '0006'
down_revision = '0005'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint('valid_action', 'watch_events', type_='check')
    op.create_check_constraint('valid_action', 'watch_events',
                               "action IN ('view', 'detail', 'rate', 'like', 'dislike')")
    op.add_column('watch_events', sa.Column('value', sa.Float(), nullable=True))


def downgrade():
    op.drop_column('watch_events', 'value')
    op.execute("DELETE FROM watch_events WHERE action NOT IN ('view', 'detail')")
    op.drop_constraint('valid_action', 'watch_events', type_='check')
    op.create_check_constraint('valid_action', 'watch_events', "action IN ('view', 'detail')")
