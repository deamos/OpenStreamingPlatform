"""Enable built-in WebRTC playback by default and drop external signalling columns

Revision ID: 20261127_builtin_webrtc
Revises: 20261003_add_clip_comments
Create Date: 2026-11-27 21:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20261127_builtin_webrtc'
down_revision = '20261003_add_clip_comments'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_cols = {col['name'] for col in inspector.get_columns('settings')}

    if 'webrtcSignalURL' in existing_cols:
        op.drop_column('settings', 'webrtcSignalURL')
    if 'webrtcSignalProtocol' in existing_cols:
        op.drop_column('settings', 'webrtcSignalProtocol')

    op.execute(sa.text("UPDATE settings SET webrtcPlaybackEnabled = 1"))


def downgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_cols = {col['name'] for col in inspector.get_columns('settings')}

    if 'webrtcSignalProtocol' not in existing_cols:
        op.add_column('settings', sa.Column('webrtcSignalProtocol', sa.String(length=128), nullable=True))
    if 'webrtcSignalURL' not in existing_cols:
        op.add_column('settings', sa.Column('webrtcSignalURL', sa.String(length=1024), nullable=True))
