"""Persist upload hash and version lineage for document lifecycle."""
from alembic import op
import sqlalchemy as sa

revision = "0002_document_lifecycle"
down_revision = "0001_initial_persistence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("file_sha256", sa.String(length=64), nullable=True))
    op.add_column("documents", sa.Column("version_number", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("documents", sa.Column("replaces_document_id", sa.String(length=36), nullable=True))
    op.create_foreign_key("fk_documents_replaces_document", "documents", "documents",
        ["replaces_document_id"], ["document_id"], ondelete="SET NULL")
    op.create_unique_constraint("uq_document_owner_file_hash", "documents", ["owner_id", "file_sha256"])
    op.create_index("ix_documents_owner_filename_version", "documents", ["owner_id", "original_filename", "version_number"])
    op.alter_column("documents", "version_number", server_default=None)


def downgrade() -> None:
    op.drop_index("ix_documents_owner_filename_version", table_name="documents")
    op.drop_constraint("uq_document_owner_file_hash", "documents", type_="unique")
    op.drop_constraint("fk_documents_replaces_document", "documents", type_="foreignkey")
    op.drop_column("documents", "replaces_document_id")
    op.drop_column("documents", "version_number")
    op.drop_column("documents", "file_sha256")
