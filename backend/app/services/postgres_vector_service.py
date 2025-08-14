"""
PostgreSQL Vector Store Service using pgvector extension
"""
import logging
import uuid
from typing import List, Dict, Any, Optional
import numpy as np
from sqlalchemy import create_engine, text, Column, String, Integer, Float, DateTime, Text, bindparam
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from datetime import datetime
from pgvector.sqlalchemy import Vector

from app.core.config import settings
from app.models.database import engine, Base as DatabaseBase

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
                
                logger.info("✅ pgvector extension enabled successfully")
            
            # Create tables
            Base.metadata.create_all(self.engine)
            logger.info("✅ Vector store tables created successfully")
            
        except Exception as e:
            logger.error(f"❌ Error initializing PostgreSQL vector store: {e}")
            raise
    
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
                
                logger.info(f"✅ Added {len(db_documents)} documents to PostgreSQL vector store")
                
        except Exception as e:
            logger.error(f"❌ Error adding documents to vector store: {e}")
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
                
                logger.info(f"🔍 Found {len(documents)} similar documents in PostgreSQL vector store")
                return documents
                
        except Exception as e:
            logger.error(f"❌ Error searching vector store: {e}")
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
                
                logger.info(f"📁 Retrieved {len(result)} documents from PostgreSQL vector store")
                return result
                
        except Exception as e:
            logger.error(f"❌ Error retrieving documents: {e}")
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
                
                logger.info(f"🗑️ Deleted {deleted_count} documents from PostgreSQL vector store")
                return deleted_count
                
        except Exception as e:
            logger.error(f"❌ Error deleting documents: {e}")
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
            logger.error(f"❌ Error getting document count: {e}")
            raise
