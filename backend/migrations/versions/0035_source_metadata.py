"""Typed source metadata shared by all resource selectors."""
from alembic import op
import sqlalchemy as sa

revision="0035_source_metadata"
down_revision="0034_work_facets"
branch_labels=None
depends_on=None

def upgrade():
    op.add_column("source_catalog_details",sa.Column("volume",sa.String(60),nullable=False,server_default=""))
    op.add_column("source_catalog_details",sa.Column("source_url",sa.String(1000),nullable=False,server_default=""))

def downgrade():
    op.drop_column("source_catalog_details","source_url")
    op.drop_column("source_catalog_details","volume")
