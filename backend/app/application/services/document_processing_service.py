"""
Document Processing Service - Clean implementation using Docling as primary engine.
Handles all document types with advanced layout analysis, intelligent chunking, and vector storage.
"""

import logging
import os
import tempfile
from pathlib import Path
from typing import List, Dict, Any, Optional

from docling.document_converter import DocumentConverter
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import PdfFormatOption
from docling.chunking import HybridChunker

from azure.storage.blob import BlobServiceClient
from langchain_core.embeddings import Embeddings
from openai import AzureOpenAI

from app.core.config import settings
from app.infrastructure.database.postgres_vector_service import PostgresVectorStore

logger = logging.getLogger(__name__)


class DocumentProcessingService:
    """
    Clean, unified document processing service powered by Docling.
    
    Handles all document types (PDF, DOCX, XLSX, PPTX, etc.) with:
    - Advanced layout understanding
    - Table structure preservation  
    - Mathematical formula detection
    - Intelligent chunking
    - Azure OpenAI embeddings integration
    """
    
    def __init__(self):
        """Initialize the service with Docling as the primary engine"""
        
        # Initialize Docling converter
        self._doc_converter = self._setup_docling_converter()
        
        # Initialize intelligent chunker
        self._chunker = self._setup_chunker()
        
        # Use existing Azure OpenAI embeddings
        self._embeddings = AzureOpenAIEmbeddingsCustom(
            deployment=settings.AZURE_OPENAI_EMBEDDINGS_DEPLOYMENT_NAME,
            endpoint=settings.AZURE_OPENAI_EMBEDDINGS_ENDPOINT,
            api_key=settings.AZURE_OPENAI_EMBEDDINGS_API_KEY,
            api_version=settings.AZURE_OPENAI_EMBEDDINGS_API_VERSION
        )
        
        # Lazy-loaded vector store
        self._vector_store = None
        
        logger.info("✅ DocumentProcessingService initialized with Docling engine")

    def _setup_docling_converter(self) -> DocumentConverter:
        """Setup Docling converter with optimal configuration"""
        
        # Configure pipeline for educational/professional documents
        pipeline_options = PdfPipelineOptions()
        pipeline_options.do_ocr = True  # Handle scanned documents
        pipeline_options.do_table_structure = True  # Preserve table structure
        pipeline_options.table_structure_options.do_cell_matching = True
        
        # Multi-language support (adjust as needed)
        try:
            pipeline_options.ocr_options.lang = ["en", "ro"]
        except AttributeError:
            logger.info("OCR language configuration not available, using defaults")
        
        # Performance optimization
        try:
            from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
            pipeline_options.accelerator_options = AcceleratorOptions(
                num_threads=2,
                device=AcceleratorDevice.AUTO
            )
        except ImportError:
            logger.info("Accelerator options not available")
        
        converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
            }
        )
        
        logger.info("✅ Docling converter configured for educational content")
        return converter

    def _setup_chunker(self) -> HybridChunker:
        """Setup intelligent chunker optimized for text-embedding-3-small"""
        
        try:
            # Optimized for Azure text-embedding-3-small (8191 token context)
            chunker = HybridChunker(
                max_tokens=400,  # Conservative for better coherence
                merge_text_over_n_tokens=50,  # Merge small fragments
                overlap_tokens=50,  # Context continuity
                similarity_threshold=0.6  # Quality over quantity
            )
            logger.info("✅ HybridChunker optimized for Azure embeddings")
        except Exception as e:
            logger.warning(f"Advanced chunker failed: {e}, using defaults")
            chunker = HybridChunker()
        
        return chunker

    def set_vector_store(self, vector_store: PostgresVectorStore):
        """Set the vector store instance (for dependency injection)"""
        self._vector_store = vector_store
        logger.info("✅ Vector store injected into DocumentProcessingService")
    
    @property
    def vector_store(self) -> PostgresVectorStore:
        """Get vector store connection (lazy-loaded if not injected)"""
        if self._vector_store is None:
            self._vector_store = PostgresVectorStore()
            logger.info("✅ Lazy-loaded PostgreSQL vector store")
        return self._vector_store

    # ==================== CORE PROCESSING METHODS ====================

    def process_document(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Process any supported document type using Docling.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            List of intelligent chunks with enhanced metadata
        """
        file_path = Path(file_path)
        
        logger.info(f"📄 Processing document: {file_path.name}")
        
        try:
            # Convert document with Docling
            conv_result = self._doc_converter.convert(str(file_path))
            
            # Handle conversion status
            if conv_result.status.name not in ["SUCCESS", "PARTIAL_SUCCESS"]:
                raise ValueError(f"Document conversion failed: {conv_result.status}")
            
            if conv_result.status.name == "PARTIAL_SUCCESS":
                logger.warning(f"⚠️ Partial conversion for {file_path.name}")
            
            # Apply intelligent chunking
            docling_document = conv_result.document
            chunk_iter = self._chunker.chunk(dl_doc=docling_document)
            
            # Convert to standardized format
            chunks = []
            for i, chunk in enumerate(chunk_iter):
                # Get context-enriched text
                enriched_text = self._chunker.contextualize(chunk=chunk)
                
                # Build comprehensive metadata
                metadata = self._build_chunk_metadata(chunk, file_path, i)
                
                chunks.append({
                    "page_content": enriched_text,
                    "metadata": metadata
                })
            
            logger.info(f"📄 Generated {len(chunks)} intelligent chunks from {file_path.name}")
            return chunks
            
        except Exception as e:
            logger.error(f"❌ Failed to process {file_path.name}: {e}")
            raise

    def _build_chunk_metadata(self, chunk, file_path: Path, chunk_index: int) -> Dict[str, Any]:
        """Build comprehensive metadata for a chunk"""
        
        base_metadata = {
            "source": file_path.name,
            "file_type": file_path.suffix.lower(),
            "chunk_index": chunk_index,
            "processing_engine": "docling"
        }
        
        # Extract Docling-specific metadata
        try:
            if hasattr(chunk, 'meta') and chunk.meta:
                # Page information
                pages = set()
                headings = []
                
                if chunk.meta.doc_items:
                    for item in chunk.meta.doc_items:
                        if hasattr(item, 'prov') and item.prov:
                            for prov in item.prov:
                                if hasattr(prov, 'page_no'):
                                    pages.add(prov.page_no)
                
                if hasattr(chunk.meta, 'headings') and chunk.meta.headings:
                    headings = chunk.meta.headings
                
                # Content analysis
                content_type = self._analyze_content_type(chunk)
                structure_info = self._analyze_structure(chunk)
                
                base_metadata.update({
                    "pages": sorted(list(pages)),
                    "headings": headings,
                    "content_type": content_type,
                    "has_tables": structure_info.get("has_table", False),
                    "has_formulas": structure_info.get("has_formula", False),
                    "has_images": structure_info.get("has_image", False)
                })
        
        except Exception as e:
            logger.debug(f"Could not extract advanced metadata: {e}")
        
        return base_metadata

    def _analyze_content_type(self, chunk) -> str:
        """Analyze and classify chunk content type"""
        try:
            if hasattr(chunk, 'meta') and chunk.meta and chunk.meta.doc_items:
                element_types = []
                for item in chunk.meta.doc_items:
                    if hasattr(item, 'label'):
                        element_types.append(item.label.lower())
                
                # Priority classification
                if any('table' in t for t in element_types):
                    return "table"
                elif any('formula' in t or 'equation' in t for t in element_types):
                    return "formula"
                elif any('code' in t for t in element_types):
                    return "code"
                elif any('figure' in t or 'picture' in t for t in element_types):
                    return "figure"
            
            # Fallback to text analysis
            if hasattr(chunk, 'text'):
                if len(chunk.text.strip()) < 100:
                    return "header"
                else:
                    return "text"
        except Exception:
            pass
        
        return "text"

    def _analyze_structure(self, chunk) -> Dict[str, bool]:
        """Analyze structural elements in chunk"""
        structure = {"has_table": False, "has_formula": False, "has_image": False}
        
        try:
            if hasattr(chunk, 'meta') and chunk.meta and chunk.meta.doc_items:
                for item in chunk.meta.doc_items:
                    if hasattr(item, 'label'):
                        label = item.label.lower()
                        if 'table' in label:
                            structure["has_table"] = True
                        elif 'formula' in label or 'equation' in label:
                            structure["has_formula"] = True
                        elif 'picture' in label or 'figure' in label:
                            structure["has_image"] = True
        except Exception:
            pass
        
        return structure

    # ==================== VECTOR STORE INTEGRATION ====================

    def add_document_to_vector_store(self, file_path: str) -> Dict[str, Any]:
        """
        Process document and add to vector store in one operation.
        
        Args:
            file_path: Path to the document
            
        Returns:
            Processing statistics
        """
        start_time = __import__('time').time()
        file_name = Path(file_path).name
        
        logger.info(f"📄 Adding document to vector store: {file_name}")
        
        try:
            # Process document
            chunks = self.process_document(file_path)
            
            if not chunks:
                raise ValueError("No chunks generated from document")
            
            # Generate embeddings
            texts = [chunk['page_content'] for chunk in chunks]
            logger.info(f"🔄 Generating embeddings for {len(texts)} chunks")
            embeddings = self._embeddings.embed_documents(texts)
            
            # Add to vector store
            self.vector_store.add_documents(chunks, embeddings)
            
            # Calculate statistics
            processing_time = __import__('time').time() - start_time
            
            stats = {
                "file_name": file_name,
                "chunks_created": len(chunks),
                "processing_time_seconds": round(processing_time, 2),
                "average_chunk_length": round(sum(len(c["page_content"]) for c in chunks) / len(chunks)),
                "content_types": list(set(c["metadata"]["content_type"] for c in chunks)),
                "total_pages": len(set(page for c in chunks for page in c["metadata"].get("pages", []))),
                "has_tables": any(c["metadata"]["has_tables"] for c in chunks),
                "has_formulas": any(c["metadata"]["has_formulas"] for c in chunks)
            }
            
            logger.info(f"✅ Successfully added {file_name}: {stats['chunks_created']} chunks in {stats['processing_time_seconds']}s")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Failed to add document {file_name}: {e}")
            raise

    def search_documents(self, query: str, k: int = 5, filter_content_type: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Enhanced semantic search with filtering capabilities.
        
        Args:
            query: Search query
            k: Number of results
            filter_content_type: Filter by content type (text, table, formula, etc.)
            
        Returns:
            Enhanced search results
        """
        logger.debug(f"🔍 Searching: '{query[:50]}...' (k={k}, filter={filter_content_type})")
        
        try:
            # Generate query embedding
            query_embedding = self._embeddings.embed_query(query)
            
            # Search vector store (get extra results for filtering)
            search_k = k * 2 if filter_content_type else k
            results = self.vector_store.similarity_search_with_relevance_scores(query_embedding, k=search_k)
            
            # Filter and format results
            filtered_results = []
            for doc_dict, score in results:
                metadata = doc_dict.get('metadata', {})
                
                # Apply content type filter
                if filter_content_type and metadata.get('content_type') != filter_content_type:
                    continue
                
                # Build enhanced result
                result = {
                    "content": doc_dict['page_content'],
                    "score": score,
                    "source": metadata.get('source', 'unknown'),
                    "content_type": metadata.get('content_type', 'text'),
                    "pages": metadata.get('pages', []),
                    "headings": metadata.get('headings', []),
                    "has_tables": metadata.get('has_tables', False),
                    "has_formulas": metadata.get('has_formulas', False),
                    "context": self._build_context_string(metadata)
                }
                
                filtered_results.append(result)
                
                if len(filtered_results) >= k:
                    break
            
            logger.debug(f"🔍 Returning {len(filtered_results)} search results")
            return filtered_results
            
        except Exception as e:
            logger.error(f"❌ Search failed: {e}")
            raise

    def _build_context_string(self, metadata: Dict) -> str:
        """Build a human-readable context string"""
        parts = []
        
        if metadata.get('pages'):
            pages = metadata['pages']
            # Ensure pages is a list before processing
            if isinstance(pages, list) and pages:
                if len(pages) == 1:
                    parts.append(f"Page {pages[0]}")
                else:
                    parts.append(f"Pages {min(pages)}-{max(pages)}")
            elif isinstance(pages, str) and pages:
                # Try to parse string representation
                try:
                    import ast
                    parsed_pages = ast.literal_eval(pages)
                    if isinstance(parsed_pages, list) and parsed_pages:
                        if len(parsed_pages) == 1:
                            parts.append(f"Page {parsed_pages[0]}")
                        else:
                            parts.append(f"Pages {min(parsed_pages)}-{max(parsed_pages)}")
                except:
                    # If parsing fails, skip pages info
                    pass
        
        if metadata.get('headings'):
            headings = metadata['headings']
            # Ensure headings is a list
            if isinstance(headings, list) and headings:
                # Show last 2 heading levels
                last_headings = headings[-2:]
                parts.append(" > ".join(last_headings))
        
        if metadata.get('content_type') != 'text':
            parts.append(f"[{metadata['content_type'].title()}]")
        
        return " | ".join(parts) if parts else ""

    # ==================== UTILITY METHODS ====================

    def get_supported_formats(self) -> List[str]:
        """Get list of supported document formats"""
        return ['.pdf', '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt', '.html', '.md']

    def list_documents(self) -> List[Dict[str, Any]]:
        """List all processed documents with statistics"""
        try:
            all_docs = self.vector_store.get_all_documents()
            
            # Group by source file
            doc_stats = {}
            for doc in all_docs:
                source = doc.get('source', 'unknown')
                if source not in doc_stats:
                    doc_stats[source] = {
                        'source': source,
                        'file_type': doc.get('file_type', 'unknown'),
                        'chunk_count': 0,
                        'content_types': set(),
                        'pages': set(),
                        'has_tables': False,
                        'has_formulas': False
                    }
                
                stats = doc_stats[source]
                stats['chunk_count'] += 1
                stats['content_types'].add(doc.get('content_type', 'text'))
                
                # Handle pages - it might be a string representation of a list or already a list
                pages = doc.get('pages', [])
                if isinstance(pages, str):
                    try:
                        import ast
                        pages = ast.literal_eval(pages) if pages and pages != '[]' else []
                    except (ValueError, SyntaxError):
                        # If parsing fails, try to handle as a simple list representation
                        if pages.startswith('[') and pages.endswith(']'):
                            try:
                                # Remove brackets and split by comma, then convert to int
                                page_str = pages[1:-1]  # Remove brackets
                                if page_str.strip():  # Only if there's content
                                    pages = [int(x.strip()) for x in page_str.split(',') if x.strip().isdigit()]
                                else:
                                    pages = []
                            except:
                                pages = []
                        else:
                            pages = []
                elif isinstance(pages, list):
                    # Pages is already a list, use it as is
                    pass
                else:
                    # If it's neither string nor list, convert to empty list
                    pages = []
                
                if isinstance(pages, list):
                    stats['pages'].update(pages)
                
                stats['has_tables'] = stats['has_tables'] or doc.get('has_tables', False)
                stats['has_formulas'] = stats['has_formulas'] or doc.get('has_formulas', False)
            
            # Convert sets to lists and add summary stats
            result = []
            for stats in doc_stats.values():
                stats['content_types'] = list(stats['content_types'])
                stats['pages'] = sorted(list(stats['pages']))
                stats['total_pages'] = len(stats['pages'])
                result.append(stats)
            
            logger.info(f"📁 Listed {len(result)} processed documents")
            return result
            
        except Exception as e:
            logger.error(f"❌ Failed to list documents: {e}")
            raise

    def delete_document(self, source_name: str) -> int:
        """Delete all chunks from a specific document"""
        try:
            deleted_count = self.vector_store.delete_documents_by_source([source_name])
            logger.info(f"🗑️ Deleted {deleted_count} chunks from {source_name}")
            return deleted_count
        except Exception as e:
            logger.error(f"❌ Failed to delete document {source_name}: {e}")
            raise

    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive processing statistics"""
        try:
            all_docs = self.vector_store.get_all_documents()
            
            stats = {
                "total_documents": len(set(d.get('source', 'unknown') for d in all_docs)),
                "total_chunks": len(all_docs),
                "content_type_distribution": {},
                "file_type_distribution": {},
                "documents_with_tables": 0,
                "documents_with_formulas": 0,
                "average_chunks_per_document": 0
            }
            
            # Analyze content and file types
            sources_with_tables = set()
            sources_with_formulas = set()
            
            for doc in all_docs:
                # Content types
                content_type = doc.get('content_type', 'unknown')
                stats['content_type_distribution'][content_type] = \
                    stats['content_type_distribution'].get(content_type, 0) + 1
                
                # File types
                file_type = doc.get('file_type', 'unknown')
                stats['file_type_distribution'][file_type] = \
                    stats['file_type_distribution'].get(file_type, 0) + 1
                
                # Special content tracking
                source = doc.get('source', 'unknown')
                if doc.get('has_tables'):
                    sources_with_tables.add(source)
                if doc.get('has_formulas'):
                    sources_with_formulas.add(source)
            
            stats['documents_with_tables'] = len(sources_with_tables)
            stats['documents_with_formulas'] = len(sources_with_formulas)
            
            if stats['total_documents'] > 0:
                stats['average_chunks_per_document'] = round(
                    stats['total_chunks'] / stats['total_documents'], 1
                )
            
            logger.info(f"📊 Generated statistics for {stats['total_documents']} documents")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Failed to generate statistics: {e}")
            raise

    # ==================== BLOB STORAGE INTEGRATION ====================

    def list_blobs(self, prefix: str = None) -> List[Dict[str, Any]]:
        """List blobs from Azure Storage (compatibility method)"""
        try:
            blob_manager = BlobStorageManager(
                settings.AZURE_STORAGE_CONNECTION_STRING,
                settings.AZURE_STORAGE_CONTAINER_NAME
            )
            
            if not blob_manager.is_available():
                logger.warning("Azure Blob Storage not available")
                return []
            
            return blob_manager.list_blobs(prefix)
            
        except Exception as e:
            logger.error(f"❌ Failed to list blobs: {e}")
            return []

    def upload_blob(self, file_path: str, blob_name: str = None) -> bool:
        """Upload a file to blob storage (compatibility method)
        
        Args:
            file_path: Path to the file to upload
            blob_name: Name for the blob (defaults to filename)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            blob_manager = BlobStorageManager(
                settings.AZURE_STORAGE_CONNECTION_STRING,
                settings.AZURE_STORAGE_CONTAINER_NAME
            )
            
            if not blob_manager.is_available():
                logger.warning("Azure Blob Storage not available")
                return False
            
            return blob_manager.upload_blob(file_path, blob_name)
            
        except Exception as e:
            logger.error(f"❌ Failed to upload {file_path}: {e}")
            return False

    def download_blob_to_temp(self, blob_name: str) -> str:
        """Download a blob to a temporary file (compatibility method)"""
        try:
            blob_manager = BlobStorageManager(
                settings.AZURE_STORAGE_CONNECTION_STRING,
                settings.AZURE_STORAGE_CONTAINER_NAME
            )
            
            if not blob_manager.is_available():
                raise ValueError("Azure Blob Storage not available")
            
            return blob_manager.download_to_temp(blob_name)
            
        except Exception as e:
            logger.error(f"❌ Failed to download blob {blob_name}: {e}")
            raise

    def process_blob(self, blob_name: str) -> Dict[str, Any]:
        """Process a blob from Azure Storage (keeping compatibility)"""
        # This method maintains compatibility with existing blob processing
        try:
            blob_manager = BlobStorageManager(
                settings.AZURE_STORAGE_CONNECTION_STRING,
                settings.AZURE_STORAGE_CONTAINER_NAME
            )
            
            if not blob_manager.is_available():
                raise ValueError("Azure Blob Storage not available")
            
            # Download blob to temporary file
            temp_path = blob_manager.download_to_temp(blob_name)
            
            try:
                # Process with Docling
                stats = self.add_document_to_vector_store(temp_path)
                stats['blob_name'] = blob_name
                return stats
            finally:
                # Cleanup
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                    
        except Exception as e:
            logger.error(f"❌ Failed to process blob {blob_name}: {e}")
            raise


# ==================== HELPER CLASSES ====================

class AzureOpenAIEmbeddingsCustom(Embeddings):
    """Custom Azure OpenAI Embeddings class that uses the new Azure OpenAI client"""

    def __init__(self,
                 deployment: str,
                 endpoint: str,
                 api_key: str,
                 api_version: str,
                 dimensions: int = 1536):
        """Initialize the Azure OpenAI Embeddings

        Args:
            deployment: The deployment name for the embeddings model
            endpoint: The Azure OpenAI endpoint
            api_key: The Azure OpenAI API key
            api_version: The Azure OpenAI API version
            dimensions: The dimensions of the embeddings
        """
        self.deployment = deployment
        self.dimensions = dimensions
        self.client = AzureOpenAI(
            api_version=api_version,
            azure_endpoint=endpoint,
            api_key=api_key
        )

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed documents using the Azure OpenAI API with intelligent batching

        Args:
            texts: List of texts to embed

        Returns:
            List of embeddings
        """
        import time
        
        try:
            # Debug: log what we're trying to embed
            logger.info(f"Attempting to embed {len(texts)} texts with intelligent batching")
            
            # Filter out empty texts
            valid_texts = [text.strip() for text in texts if text.strip()]
            if not valid_texts:
                logger.warning("No valid texts to embed")
                return []
            
            logger.info(f"Filtered to {len(valid_texts)} valid texts")
            
            # Intelligent batching based on rate limits
            # 120 requests per 10 seconds = 12 RPS
            # To be safe, use batches of 50 with 5-second delays
            batch_size = 50
            delay_between_batches = 5.0  # seconds
            
            all_embeddings = []
            total_batches = (len(valid_texts) + batch_size - 1) // batch_size
            
            logger.info(f"Processing {len(valid_texts)} texts in {total_batches} batches of {batch_size}")
            
            for i in range(0, len(valid_texts), batch_size):
                batch_num = (i // batch_size) + 1
                batch_texts = valid_texts[i:i + batch_size]
                
                logger.info(f"Processing batch {batch_num}/{total_batches} ({len(batch_texts)} texts)")
                
                # Add delay between batches (except first batch)
                if i > 0:
                    logger.info(f"Waiting {delay_between_batches}s between batches to respect rate limits...")
                    time.sleep(delay_between_batches)
                
                try:
                    response = self.client.embeddings.create(
                        input=batch_texts,
                        model=self.deployment
                    )
                    batch_embeddings = [item.embedding for item in response.data]
                    all_embeddings.extend(batch_embeddings)
                    
                    logger.info(f"✅ Batch {batch_num}/{total_batches} completed ({len(batch_embeddings)} embeddings)")
                    
                except Exception as batch_error:
                    logger.error(f"❌ Batch {batch_num} failed: {batch_error}")
                    # If rate limited, wait longer and retry once
                    if "429" in str(batch_error) or "rate" in str(batch_error).lower():
                        logger.warning(f"Rate limited on batch {batch_num}, waiting 30s and retrying...")
                        time.sleep(30)
                        try:
                            response = self.client.embeddings.create(
                                input=batch_texts,
                                model=self.deployment
                            )
                            batch_embeddings = [item.embedding for item in response.data]
                            all_embeddings.extend(batch_embeddings)
                            logger.info(f"✅ Batch {batch_num} retry succeeded")
                        except Exception as retry_error:
                            logger.error(f"❌ Batch {batch_num} retry failed: {retry_error}")
                            raise retry_error
                    else:
                        raise batch_error
            
            logger.info(f"✅ Successfully generated {len(all_embeddings)} embeddings across {total_batches} batches")
            return all_embeddings
            
        except Exception as e:
            logger.error(f"Error in batch embedding processing: {e}")
            raise

    def embed_query(self, text: str) -> List[float]:
        """Embed a query using the Azure OpenAI API

        Args:
            text: Text to embed

        Returns:
            Embedding
        """
        try:
            response = self.client.embeddings.create(
                input=[text],
                model=self.deployment
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Error embedding query: {e}")
            raise


class BlobStorageManager:
    """Manager for Azure Blob Storage operations"""
    
    def __init__(self, connection_string: str, container_name: str):
        self.container_name = container_name
        self.blob_service_client = None
        
        if connection_string:
            try:
                self.blob_service_client = BlobServiceClient.from_connection_string(connection_string)
                logger.info("Successfully connected to Azure Blob Storage")
            except Exception as e:
                logger.error(f"Failed to connect to Azure Blob Storage: {e}")
    
    def is_available(self) -> bool:
        """Check if blob storage is available"""
        return self.blob_service_client is not None
    
    def list_blobs(self, prefix: str = None) -> List[Dict[str, Any]]:
        """List all blobs in the container"""
        if not self.is_available():
            logger.error("Azure Blob Storage client not initialized")
            return []
        
        try:
            container_client = self.blob_service_client.get_container_client(self.container_name)
            
            blob_list = []
            for blob in container_client.list_blobs(name_starts_with=prefix):
                blob_list.append({
                    "name": blob.name,
                    "size": blob.size,
                    "last_modified": blob.last_modified,
                    "content_type": blob.content_settings.content_type
                })
            
            return blob_list
        
        except Exception as e:
            logger.error(f"Error listing blobs: {e}")
            return []
    
    def upload_blob(self, file_path: str, blob_name: str = None) -> bool:
        """Upload a file to blob storage
        
        Args:
            file_path: Path to the file to upload
            blob_name: Name for the blob (defaults to filename)
            
        Returns:
            True if successful, False otherwise
        """
        if not self.is_available():
            logger.error("Azure Blob Storage client not initialized")
            return False
        
        file_path = Path(file_path)
        if not file_path.exists():
            logger.error(f"File does not exist: {file_path}")
            return False
            
        # Use filename as blob name if not provided
        if blob_name is None:
            blob_name = file_path.name
        
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            with open(file_path, "rb") as data:
                blob_client.upload_blob(data, overwrite=True)
            
            logger.info(f"✅ Successfully uploaded {file_path.name} to blob storage as '{blob_name}'")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to upload {file_path.name} to blob storage: {e}")
            return False
    
    def download_to_temp(self, blob_name: str) -> str:
        """Download a blob to a temporary file"""
        if not self.is_available():
            raise ValueError("Azure Blob Storage client not initialized")
        
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )
            
            tmp_dir = tempfile.gettempdir()
            tmp_path = os.path.join(tmp_dir, blob_name)
            
            with open(tmp_path, "wb") as file:
                download_stream = blob_client.download_blob()
                file.write(download_stream.readall())
            
            logger.info(f"Downloaded blob {blob_name} to {tmp_path}")
            return tmp_path
        
        except Exception as e:
            logger.error(f"Error downloading blob {blob_name}: {e}")
            raise


# Factory function for easy instantiation
def create_document_service() -> DocumentProcessingService:
    """Create and return a new DocumentProcessingService instance"""
    return DocumentProcessingService()
