from alembic import op
from karma.models import Base
revision='0001'
down_revision=None

def upgrade():
    bind=op.get_bind()
    if bind.dialect.name=='postgresql':op.execute('CREATE EXTENSION IF NOT EXISTS vector')
    Base.metadata.create_all(bind)
    if bind.dialect.name=='postgresql':
        op.execute("ALTER TABLE knowledge_chunks ADD COLUMN search_vector tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED")
        op.execute('CREATE INDEX knowledge_search_idx ON knowledge_chunks USING GIN(search_vector)')
        op.execute('ALTER TABLE knowledge_chunks ADD COLUMN embedding vector')
        op.execute('ALTER TABLE knowledge_chunks ADD COLUMN embedding_model text')

def downgrade():Base.metadata.drop_all(op.get_bind())
