"""
PostgreSQL Vector Store Service using pgvector extension
"""
import logging
import uuid
from datetime import datetime
from typing import List, Dict, Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import text, Column, String, DateTime, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import sessionmaker

from app.domain.entities.database import engine, Base as DatabaseBase

logger = logging.getLogger(__name__)

# Use the shared database engine and base
Base = DatabaseBase


class Document(Base):
    """Document table for vector store"""
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    content = Column(Text, nullable=False)
    metadata_source = Column(String(255))
    metadata_file_type = Column(String(50))
    metadata_json = Column(Text)  # Additional metadata as JSON string
    embedding = Column(Vector(1536), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Document(id={self.id}, source={self.metadata_source})>"


class PostgresVectorStore:
    """PostgreSQL-based vector store using pgvector extension"""

    def __init__(self):
        """Initialize PostgreSQL vector store using shared database engine"""
        # Use the shared engine from database.py
        self.engine = engine
        self.SessionLocal = sessionmaker(bind=self.engine)

        # Initialize database
        self._initialize_database()

    def _initialize_database(self):
        """Initialize database with pgvector extension and create tables"""
        try:
            with self.engine.connect() as conn:
                # Enable pgvector extension
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
                conn.commit()

                logger.debug("pgvector extension enabled successfully")

            # Create tables
            Base.metadata.create_all(self.engine)
            logger.debug("Vector store tables created successfully")

            # Create HNSW index on embedding column for fast vector similarity search
            self._create_vector_index()

        except Exception as e:
            logger.error(f"Error initializing PostgreSQL vector store: {e}")
            raise

    def _create_vector_index(self):
        """Create HNSW index on embedding column for optimized vector similarity search"""
        try:
            with self.engine.connect() as conn:
                # Check if index already exists
                index_check = conn.execute(text(
                    "SELECT 1 FROM pg_indexes WHERE indexname = 'documents_embedding_hnsw_idx'"
                )).fetchone()

                if not index_check:
                    logger.info(
                        "Creating HNSW index on embedding column - this may take a few minutes for large datasets...")

                    # Create HNSW index optimized for cosine distance
                    # m=16, ef_construction=64 are good balanced values for most use cases
                    conn.execute(text(
                        "CREATE INDEX documents_embedding_hnsw_idx "
                        "ON documents USING hnsw (embedding vector_cosine_ops) "
                        "WITH (m = 16, ef_construction = 64);"
                    ))
                    conn.commit()

                    logger.info("HNSW index created successfully - vector searches should be much faster now!")
                else:
                    logger.debug("HNSW index already exists")

        except Exception as e:
            logger.warning(f"Could not create HNSW index (this is optional but improves performance): {e}")
            # Don't raise - the service can still work without the index, just slower

    def add_documents(self, documents: List[Dict[str, Any]], embeddings: List[List[float]]):
        """Add documents with embeddings to the vector store
        
        Args:
            documents: List of document dictionaries with content and metadata
            embeddings: List of embedding vectors
        """
        if len(documents) != len(embeddings):
            raise ValueError("Number of documents must match number of embeddings")

        try:
            with self.SessionLocal() as session:
                db_documents = []

                for doc_data, embedding in zip(documents, embeddings):
                    # Extract content and metadata
                    content = doc_data.get('page_content', '') or doc_data.get('content', '')
                    metadata = doc_data.get('metadata', {})

                    db_doc = Document(
                        content=content,
                        metadata_source=metadata.get('source', ''),
                        metadata_file_type=metadata.get('file_type', ''),
                        metadata_json=str(metadata) if metadata else '{}',
                        embedding=embedding
                    )
                    db_documents.append(db_doc)

                session.add_all(db_documents)
                session.commit()

                logger.info(f"Added {len(db_documents)} documents to PostgreSQL vector store")

        except Exception as e:
            logger.error(f"Error adding documents to vector store: {e}")
            raise

    def similarity_search_with_relevance_scores(self,
                                                query_embedding: List[float],
                                                k: int = 5,
                                                distance_threshold: float = 0.8) -> List[tuple]:
        """Search for similar documents using cosine similarity
        
        Args:
            query_embedding: Query vector embedding
            k: Number of results to return
            distance_threshold: Minimum similarity threshold
            
        Returns:
            List of tuples (document_dict, similarity_score)
        """
        try:
            with self.SessionLocal() as session:
                # Use cosine similarity for search with proper pgvector syntax
                # Convert embedding to proper format for pgvector
                embedding_str = str(query_embedding)

                # Simple query with direct string formatting for pgvector compatibility
                query_sql = f"""
                    SELECT id, content, metadata_source, metadata_file_type, metadata_json,
                           1 - (embedding <=> '{embedding_str}'::vector) as similarity_score
                    FROM documents 
                    ORDER BY embedding <=> '{embedding_str}'::vector
                    LIMIT {k}
                """

                result = session.execute(text(query_sql))

                documents = []
                for row in result:
                    # Parse extended metadata from JSON if available
                    extended_metadata = {}
                    if row.metadata_json:
                        try:
                            import ast
                            extended_metadata = ast.literal_eval(row.metadata_json)
                        except:
                            extended_metadata = {}

                    # Create document-like object with extended metadata
                    metadata = {
                        'source': row.metadata_source or 'Unknown',
                        'file_type': row.metadata_file_type or 'Unknown',
                        'document_id': str(row.id)
                    }
                    metadata.update(extended_metadata)

                    doc_dict = {
                        'page_content': row.content,
                        'metadata': metadata
                    }

                    documents.append((doc_dict, row.similarity_score))

                logger.debug(f"Found {len(documents)} similar documents in PostgreSQL vector store")
                return documents

        except Exception as e:
            logger.error(f"Error searching vector store: {e}")
            raise

    def get_all_documents(self) -> List[Dict[str, Any]]:
        """Get all documents from the vector store
        
        Returns:
            List of document dictionaries
        """
        try:
            with self.SessionLocal() as session:
                documents = session.query(Document).all()

                result = []
                for doc in documents:
                    # Parse extended metadata from JSON if available
                    extended_metadata = {}
                    if doc.metadata_json:
                        try:
                            import ast
                            extended_metadata = ast.literal_eval(doc.metadata_json)
                        except Exception as parse_error:
                            logger.debug(f"Failed to parse metadata JSON for doc {doc.id}: {parse_error}")
                            extended_metadata = {}

                    # Build base metadata
                    doc_dict = {
                        'id': str(doc.id),
                        'content': doc.content,
                        'source': doc.metadata_source,
                        'file_type': doc.metadata_file_type,
                        'created_at': doc.created_at
                    }

                    # Merge extended metadata into the result
                    doc_dict.update(extended_metadata)

                    result.append(doc_dict)

                logger.info(f"Retrieved {len(result)} chunks from PostgreSQL vector store")
                return result

        except Exception as e:
            logger.error(f"Error retrieving documents: {e}")
            raise

    def delete_documents_by_source(self, sources: List[str]) -> int:
        """Delete documents by source names
        
        Args:
            sources: List of source names to delete
            
        Returns:
            Number of deleted documents
        """
        try:
            with self.SessionLocal() as session:
                deleted_count = session.query(Document).filter(
                    Document.metadata_source.in_(sources)
                ).delete(synchronize_session=False)

                session.commit()

                logger.info(f"Deleted {deleted_count} documents from PostgreSQL vector store")
                return deleted_count

        except Exception as e:
            logger.error(f"Error deleting documents: {e}")
            raise

    def get_document_count(self) -> int:
        """Get total number of documents in the vector store
        
        Returns:
            Total document count
        """
        try:
            with self.SessionLocal() as session:
                count = session.query(Document).count()
                return count

        except Exception as e:
            logger.error(f"Error getting document count: {e}")
            raise

    def get_statistics_aggregated(self) -> Dict[str, Any]:
        """Get document statistics using SQL aggregations
        
        This method uses SQL aggregations instead of loading all documents
        into memory, making it much faster for large datasets.
        
        Returns:
            Dictionary with aggregated statistics
        """
        try:
            with self.SessionLocal() as session:
                # Get basic counts with SQL aggregation using regex for robust JSON matching
                basic_stats_query = text("""
                                         SELECT COUNT(DISTINCT metadata_source)                  as total_documents,
                                                COUNT(*)                                         as total_chunks,
                                                COUNT(DISTINCT CASE
                                                                   WHEN metadata_json ~ '"has_tables"\s*:\s*(true|True)'
                                                                       THEN metadata_source END) as documents_with_tables,
                                                COUNT(DISTINCT CASE
                                                                   WHEN metadata_json ~ '"has_formulas"\s*:\s*(true|True)'
                                                                       THEN metadata_source END) as documents_with_formulas
                                         FROM documents
                                         """)

                basic_result = session.execute(basic_stats_query).fetchone()

                # Get content type distribution
                content_type_query = text("""
                                          SELECT COALESCE(
                                                         CASE
                                                             WHEN metadata_json LIKE '%"content_type": "%'
                                                                 THEN SPLIT_PART(
                                                                     SPLIT_PART(metadata_json, '"content_type": "', 2),
                                                                     '"', 1)
                                                             ELSE 'text'
                                                             END, 'unknown'
                                                 )        as content_type,
                                                 COUNT(*) as count
                                          FROM documents
                                          GROUP BY content_type
                                          """)

                content_type_result = session.execute(content_type_query).fetchall()

                # Get file type distribution  
                file_type_query = text("""
                                       SELECT COALESCE(metadata_file_type, 'unknown') as file_type,
                                              COUNT(*)                                as count
                                       FROM documents
                                       GROUP BY metadata_file_type
                                       """)

                file_type_result = session.execute(file_type_query).fetchall()

                # Build response
                stats = {
                    "total_documents": basic_result.total_documents or 0,
                    "total_chunks": basic_result.total_chunks or 0,
                    "documents_with_tables": basic_result.documents_with_tables or 0,
                    "documents_with_formulas": basic_result.documents_with_formulas or 0,
                    "content_type_distribution": {row.content_type: row.count for row in content_type_result},
                    "file_type_distribution": {row.file_type: row.count for row in file_type_result},
                    "average_chunks_per_document": 0
                }

                # Calculate average
                if stats["total_documents"] > 0:
                    stats["average_chunks_per_document"] = int(round(
                        stats["total_chunks"] / stats["total_documents"]
                    ))

                logger.info(
                    f"Generated aggregated statistics: {stats['total_documents']} docs, {stats['total_chunks']} chunks")
                return stats

        except Exception as e:
            logger.error(f"Error getting aggregated statistics: {e}")
            # Fallback to old method if SQL aggregation fails
            logger.warning("Falling back to old statistics method")
            raise

    def get_documents_summary_aggregated(self) -> List[Dict[str, Any]]:
        """Get document list using SQL aggregations
        
        This method uses SQL aggregations to get document summaries without
        loading all chunks into memory, making it much faster for large datasets.
        
        Returns:
            List of document summaries with aggregated statistics
        """
        try:
            with self.SessionLocal() as session:
                # Get document summaries with aggregated chunk statistics
                documents_query = text("""
                                       SELECT metadata_source                                             as source,
                                              metadata_file_type                                          as file_type,
                                              COUNT(*)                                                    as chunk_count,
                                              MIN(created_at)                                             as created_at,
                                              -- Check if document is translated
                                              BOOL_OR(metadata_json ~ 'is_translated.*True') as is_translated,
                                              -- Aggregate content types
                                              STRING_AGG(DISTINCT
                                                         CASE
                                                             WHEN metadata_json ~ '"content_type"\s*:\s*"([^"]+)"'
                                                                 THEN SUBSTRING(metadata_json FROM '"content_type"\s*:\s*"([^"]+)"')
                                                             ELSE 'text'
                                                             END,
                                                         ',' ORDER BY
                                                             CASE
                                                                 WHEN metadata_json ~ '"content_type"\s*:\s*"([^"]+)"'
                                                                     THEN SUBSTRING(metadata_json FROM '"content_type"\s*:\s*"([^"]+)"')
                                                                 ELSE 'text'
                                                                 END
                                              )                                                           as content_types,
                                              -- Aggregate page numbers (simplified)
                                              MIN(
                                                      CASE
                                                          WHEN metadata_json ~ '"pages"\s*:\s*\[([0-9,\s]+)\]'
                                                              THEN CAST(SUBSTRING(metadata_json FROM '"pages"\s*:\s*\[([0-9]+)') AS INTEGER)
                                                          ELSE 1
                                                          END
                                              )                                                           as min_page,
                                              MAX(
                                                      CASE
                                                          WHEN metadata_json ~ '"pages"\s*:\s*\[([0-9,\s]+)\]'
                                                              THEN CAST(COALESCE(NULLIF(
                                                                                         SUBSTRING(metadata_json FROM '"pages"\s*:\s*\[[0-9,\s]*([0-9]+)\s*\]'),
                                                                                         ''), '1') AS INTEGER)
                                                          ELSE 1
                                                          END
                                              )                                                           as max_page,
                                              -- Check for special features
                                              BOOL_OR(metadata_json ~ '"has_tables"\s*:\s*(true|True)')   as has_tables,
                                              BOOL_OR(metadata_json ~ '"has_formulas"\s*:\s*(true|True)') as has_formulas
                                       FROM documents
                                       WHERE metadata_source IS NOT NULL
                                         AND metadata_source != ''
                                       GROUP BY metadata_source, metadata_file_type
                                       ORDER BY MIN(created_at) DESC
                                       """)

                results = session.execute(documents_query).fetchall()

                # Build document list
                documents = []
                for row in results:
                    # Parse content types
                    content_types = [ct.strip() for ct in (row.content_types or 'text').split(',') if ct.strip()]

                    # Build pages list
                    pages = []
                    if row.min_page and row.max_page:
                        if row.min_page == row.max_page:
                            pages = [row.min_page]
                        else:
                            pages = list(range(row.min_page, row.max_page + 1))

                    document = {
                        'source': row.source,
                        'file_type': row.file_type or 'unknown',
                        'chunk_count': row.chunk_count,
                        'content_types': content_types,
                        'pages': pages,
                        'total_pages': len(pages),
                        'has_tables': row.has_tables or False,
                        'has_formulas': row.has_formulas or False,
                        'is_translated': row.is_translated or False,
                        'created_at': row.created_at
                    }
                    documents.append(document)

                logger.info(f"Retrieved {len(documents)} document summaries using SQL aggregation")
                return documents

        except Exception as e:
            logger.error(f"Error getting document summaries: {e}")
            logger.warning("Falling back to old document listing method")
            raise
