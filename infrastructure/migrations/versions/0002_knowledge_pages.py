from alembic import op

from karma.models import KnowledgePage

revision = '0002'
down_revision = '0001'


def upgrade():
    KnowledgePage.__table__.create(op.get_bind(), checkfirst=True)


def downgrade():
    KnowledgePage.__table__.drop(op.get_bind(), checkfirst=True)
