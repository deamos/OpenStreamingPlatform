"""Add WebRTC client STUN and TURN server settings

Revision ID: 20261128_webrtc_stun_turn
Revises: 20261127_builtin_webrtc
Create Date: 2026-11-28 11:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '20261128_webrtc_stun_turn'
down_revision = '20261127_builtin_webrtc'
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_cols = {col['name'] for col in inspector.get_columns('settings')}

    if 'webrtcStunServer' not in existing_cols:
        op.add_column('settings', sa.Column('webrtcStunServer', sa.String(length=512), nullable=True))
    if 'webrtcTurnServer' not in existing_cols:
        op.add_column('settings', sa.Column('webrtcTurnServer', sa.String(length=512), nullable=True))
    if 'webrtcTurnUsername' not in existing_cols:
        op.add_column('settings', sa.Column('webrtcTurnUsername', sa.String(length=256), nullable=True))
    if 'webrtcTurnCredential' not in existing_cols:
        op.add_column('settings', sa.Column('webrtcTurnCredential', sa.String(length=512), nullable=True))

    op.execute(sa.text(
        "UPDATE settings SET webrtcStunServer = 'stun:stun.l.google.com:19302' "
        "WHERE webrtcStunServer IS NULL"
    ))


def downgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    existing_cols = {col['name'] for col in inspector.get_columns('settings')}

    if 'webrtcTurnCredential' in existing_cols:
        op.drop_column('settings', 'webrtcTurnCredential')
    if 'webrtcTurnUsername' in existing_cols:
        op.drop_column('settings', 'webrtcTurnUsername')
    if 'webrtcTurnServer' in existing_cols:
        op.drop_column('settings', 'webrtcTurnServer')
    if 'webrtcStunServer' in existing_cols:
        op.drop_column('settings', 'webrtcStunServer')
