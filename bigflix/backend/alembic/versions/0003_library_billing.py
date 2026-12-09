"""ratings, reactions, watchlist, subscriptions, payments"""
from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def _stamp():
    return sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False)


def upgrade():
    op.create_table('ratings',
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('movie_id', sa.Integer(), sa.ForeignKey('movies.id'), primary_key=True),
        sa.Column('stars', sa.Integer(), nullable=False), _stamp(),
        sa.CheckConstraint('stars BETWEEN 1 AND 5', name='valid_stars'))
    op.create_table('reactions',
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('movie_id', sa.Integer(), sa.ForeignKey('movies.id'), primary_key=True),
        sa.Column('kind', sa.String(10), nullable=False), _stamp(),
        sa.CheckConstraint("kind IN ('like', 'dislike')", name='valid_kind'))
    op.create_table('watchlist',
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('movie_id', sa.Integer(), sa.ForeignKey('movies.id'), primary_key=True),
        sa.Column('added_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.create_table('subscriptions',
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), primary_key=True),
        sa.Column('plan', sa.String(20), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('payments',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('plan', sa.String(20), nullable=False),
        sa.Column('amount_vnd', sa.Integer(), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('card_last4', sa.String(4), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.create_index('ix_payments_user_id', 'payments', ['user_id'])


def downgrade():
    op.drop_index('ix_payments_user_id', table_name='payments')
    for table in ('payments', 'subscriptions', 'watchlist', 'reactions', 'ratings'):
        op.drop_table(table)
