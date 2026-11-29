"""Remove obsolete cross-session memory and editable prompt records."""
from alembic import op

revision="0036_remove_ai_preferences"
down_revision="0035_source_metadata"
branch_labels=None
depends_on=None

def upgrade():
    op.execute("DELETE FROM settings WHERE key LIKE 'ai.memory.%' OR key LIKE 'ai.prompt.%'")

def downgrade():
    # Removed user data cannot be reconstructed.
    pass
