"""Initial 19-table Dumroo agent network schema.

This MVP bootstrap creates the schema from the frozen v0.1 model contract.
Subsequent changes MUST use explicit incremental Alembic revisions.
"""
from alembic import op
from agentnetwork.db import Base
from agentnetwork import models  # noqa: F401

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=False)


def downgrade():
    raise RuntimeError("Destructive downgrade intentionally disabled; restore a verified database backup")
