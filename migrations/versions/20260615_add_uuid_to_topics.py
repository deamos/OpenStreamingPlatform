"""Add uuid to topics

Revision ID: 20260615_add_uuid_to_topics
Revises: 20240704_add_canonical_url
Create Date: 2026-06-15 09:00:00.000000

"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '20260615_add_uuid_to_topics'
down_revision = '20240704_add_canonical_url'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('topics', sa.Column('uuid', sa.String(length=255), nullable=True))

def downgrade():
    op.drop_column('topics', 'uuid')
