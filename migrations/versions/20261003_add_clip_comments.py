"""Add clipID to videoComments

Revision ID: 20261003_add_clip_comments
Revises: 20260615_add_uuid_to_topics
Create Date: 2026-10-03 13:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20261003_add_clip_comments'
down_revision = '20260615_add_uuid_to_topics'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('videoComments', sa.Column('clipID', sa.Integer(), nullable=True))
    try:
        op.create_foreign_key(
            "videoComments_clipID_to_Clipsid",
            'videoComments',
            'Clips',
            ['clipID'],
            ['id'],
            ondelete="CASCADE",
        )
    except Exception:
        pass

def downgrade():
    try:
        op.drop_constraint("videoComments_clipID_to_Clipsid", 'videoComments', type_='foreignkey')
    except Exception:
        pass
    op.drop_column('videoComments', 'clipID')
