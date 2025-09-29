"""
Document Processing Service - Clean implementation using Docling as primary engine.
Handles all document types with advanced layout analysis, intelligent chunking, and vector storage.
"""

import logging
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

from azure.storage.blob import BlobServiceClient, generate_blob_sas, BlobSasPermissions
from docling.chunking import HybridChunker
from docling.datamodel.accelerator_options import AcceleratorOptions, AcceleratorDevice
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter
from docling.document_converter import PdfFormatOption
from langchain_core.embeddings import Embeddings
from openai import AzureOpenAI

from app.core.config import settings
from app.infrastructure.database.postgres_vector_service import PostgresVectorStore

logger = logging.getLogger(__name__)

# Constants for repeated string literals
AZURE_BLOB_NOT_AVAILABLE = "Azure Blob Storage not available"
AZURE_BLOB_CLIENT_NOT_INITIALIZED = "Azure Blob Storage client not initialized"


# Custom exceptions
class DocumentProcessingError(Exception):
    """Base exception for document processing errors"""
    pass


class BlobStorageError(DocumentProcessingError):
    """Exception for blob storage related errors"""
    pass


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
            endpoint=settings.AZURE_OPENAI_ENDPOINT,
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION
        )

        # Lazy-loaded vector store
        self._vector_store = None

        logger.debug("DocumentProcessingService initialized with Docling engine")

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
            pipeline_options.accelerator_options = AcceleratorOptions(
                # num_threads=2,

                device=AcceleratorDevice.MPS
            )
        except ImportError as e:
            logger.info(f"Accelerator options not available: {e}")

        converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
            }
        )

        logger.debug("Docling converter configured for educational content")
        return converter

    def _setup_chunker(self) -> HybridChunker:
        try:
            # Use default HybridChunker configuration
            # The chunker will use its built-in optimized settings
            chunker = HybridChunker()
            logger.debug("HybridChunker initialized with default settings")
        except Exception as e:
            logger.warning(f"HybridChunker initialization failed: {e}, falling back to basic chunker")
            chunker = HybridChunker()

        return chunker

    def set_vector_store(self, vector_store: PostgresVectorStore):
        """Set the vector store instance (for dependency injection)"""
        self._vector_store = vector_store
        logger.debug("Vector store injected into DocumentProcessingService")

    @property
    def vector_store(self) -> PostgresVectorStore:
        """Get vector store connection (lazy-loaded if not injected)"""
        if self._vector_store is None:
            self._vector_store = PostgresVectorStore()
            logger.info("Lazy-loaded PostgreSQL vector store")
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

        logger.info(f"Processing document: {file_path.name}")

        try:
            # Convert document with Docling
            conv_result = self._doc_converter.convert(str(file_path))

            # Handle conversion status
            if conv_result.status.name not in ["SUCCESS", "PARTIAL_SUCCESS"]:
                raise ValueError(f"Document conversion failed: {conv_result.status}")

            if conv_result.status.name == "PARTIAL_SUCCESS":
                logger.warning(f"Partial conversion for {file_path.name}")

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

            logger.info(f"Generated {len(chunks)} intelligent chunks from {file_path.name}")
            return chunks

        except Exception as e:
            logger.error(f"Failed to process {file_path.name}: {e}")
            raise

    def _build_chunk_metadata(self, chunk, file_path: Path, chunk_index: int) -> Dict[str, Any]:
        """Build comprehensive metadata for a chunk"""
        base_metadata = {
            "source": file_path.name,
            "file_type": file_path.suffix.lower(),
            "chunk_index": chunk_index,
            "processing_engine": "docling"
        }

        # Add Docling-specific metadata if available
        docling_metadata = self._extract_docling_metadata(chunk)
        base_metadata.update(docling_metadata)

        return base_metadata

    def _extract_docling_metadata(self, chunk) -> Dict[str, Any]:
        """Extract metadata from Docling chunk"""
        try:
            if not (hasattr(chunk, 'meta') and chunk.meta):
                return {}

            pages = self._extract_page_numbers(chunk.meta)
            headings = self._extract_headings(chunk.meta)
            content_type = self._analyze_content_type(chunk)
            structure_info = self._analyze_structure(chunk)

            return {
                "pages": sorted(pages),
                "headings": headings,
                "content_type": content_type,
                "has_tables": structure_info.get("has_table", False),
                "has_formulas": structure_info.get("has_formula", False),
                "has_images": structure_info.get("has_image", False)
            }

        except Exception as e:
            logger.debug(f"Could not extract advanced metadata: {e}")
            return {}

    def _extract_page_numbers(self, chunk_meta) -> set:
        """Extract page numbers from chunk metadata"""
        pages = set()
        if not chunk_meta.doc_items:
            return pages

        for item in chunk_meta.doc_items:
            if hasattr(item, 'prov') and item.prov:
                for prov in item.prov:
                    if hasattr(prov, 'page_no'):
                        pages.add(prov.page_no)
        return pages

    def _extract_headings(self, chunk_meta) -> List[str]:
        """Extract headings from chunk metadata"""
        if hasattr(chunk_meta, 'headings') and chunk_meta.headings:
            return chunk_meta.headings
        return []

    def _analyze_content_type(self, chunk) -> str:
        """Analyze and classify chunk content type"""
        try:
            # Extract element types from metadata
            element_types = self._extract_element_types(chunk)
            if element_types:
                content_type = self._classify_by_element_types(element_types)
                if content_type:
                    return content_type

            # Fallback to text analysis
            return self._classify_by_text_analysis(chunk)

        except Exception:
            return "text"

    def _extract_element_types(self, chunk) -> List[str]:
        """Extract element types from chunk metadata"""
        if not (hasattr(chunk, 'meta') and chunk.meta and chunk.meta.doc_items):
            return []

        element_types = []
        for item in chunk.meta.doc_items:
            if hasattr(item, 'label'):
                element_types.append(item.label.lower())
        return element_types

    def _classify_by_element_types(self, element_types: List[str]) -> Optional[str]:
        """Classify content based on element types with priority"""
        # Priority classification
        if any('table' in t for t in element_types):
            return "table"
        elif any('formula' in t or 'equation' in t for t in element_types):
            return "formula"
        elif any('code' in t for t in element_types):
            return "code"
        elif any('figure' in t or 'picture' in t for t in element_types):
            return "figure"
        return None

    def _classify_by_text_analysis(self, chunk) -> str:
        """Classify content based on text analysis"""
        if hasattr(chunk, 'text') and chunk.text:
            if len(chunk.text.strip()) < 100:
                return "header"
            return "text"
        return "text"

    def _analyze_structure(self, chunk) -> Dict[str, bool]:
        """Analyze structural elements in chunk"""
        structure = {"has_table": False, "has_formula": False, "has_image": False}

        try:
            doc_items = self._get_doc_items(chunk)
            if doc_items:
                self._update_structure_flags(structure, doc_items)
        except Exception:
            pass

        return structure

    def _get_doc_items(self, chunk):
        """Extract document items from chunk metadata"""
        if hasattr(chunk, 'meta') and chunk.meta and chunk.meta.doc_items:
            return chunk.meta.doc_items
        return None

    def _update_structure_flags(self, structure: Dict[str, bool], doc_items) -> None:
        """Update structure flags based on document items"""
        for item in doc_items:
            if hasattr(item, 'label'):
                label = item.label.lower()
                self._classify_structure_element(structure, label)

    def _classify_structure_element(self, structure: Dict[str, bool], label: str) -> None:
        """Classify a single structure element by its label"""
        if 'table' in label:
            structure["has_table"] = True
        elif 'formula' in label or 'equation' in label:
            structure["has_formula"] = True
        elif 'picture' in label or 'figure' in label:
            structure["has_image"] = True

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

        logger.info(f"Adding document to vector store: {file_name}")

        try:
            # Process document
            chunks = self.process_document(file_path)

            if not chunks:
                raise ValueError("No chunks generated from document")

            # Generate embeddings
            texts = [chunk['page_content'] for chunk in chunks]
            logger.info(f"Generating embeddings for {len(texts)} chunks")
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
                "content_types": list({c["metadata"]["content_type"] for c in chunks}),
                "total_pages": len({page for c in chunks for page in c["metadata"].get("pages", []) if page}),
                "has_tables": any(c["metadata"]["has_tables"] for c in chunks),
                "has_formulas": any(c["metadata"]["has_formulas"] for c in chunks)
            }

            logger.info(
                f"Successfully added {file_name}: {stats['chunks_created']} chunks in {stats['processing_time_seconds']}s")
            return stats

        except Exception as e:
            logger.error(f"Failed to add document {file_name}: {e}")
            raise

    def search_documents(self, query: str, k: int = 5, filter_content_type: Optional[str] = None) -> List[
        Dict[str, Any]]:
        """
        Enhanced semantic search with filtering capabilities.
        
        Args:
            query: Search query
            k: Number of results
            filter_content_type: Filter by content type (text, table, formula, etc.)
            
        Returns:
            Enhanced search results
        """
        logger.debug(f"Searching: '{query[:50]}...' (k={k}, filter={filter_content_type})")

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

            logger.debug(f"Returning {len(filtered_results)} search results")
            return filtered_results

        except Exception as e:
            logger.error(f"Search failed: {e}")
            raise

    def _build_context_string(self, metadata: Dict) -> str:
        """Build a human-readable context string"""
        parts = []

        # Add page information
        page_part = self._format_page_info(metadata.get('pages'))
        if page_part:
            parts.append(page_part)

        # Add heading information
        heading_part = self._format_heading_info(metadata.get('headings'))
        if heading_part:
            parts.append(heading_part)

        # Add content type if not text
        content_type = metadata.get('content_type')
        if content_type and content_type != 'text':
            parts.append(f"[{content_type.title()}]")

        return " | ".join(parts) if parts else ""

    def _format_page_info(self, pages) -> str:
        """Format page information for context string"""
        if not pages:
            return ""

        if isinstance(pages, list) and pages:
            return self._format_page_list(pages)

        if isinstance(pages, str) and pages:
            return self._format_page_string(pages)

        return ""

    def _format_page_list(self, pages: list) -> str:
        """Format a list of pages"""
        if len(pages) == 1:
            return f"Page {pages[0]}"
        return f"Pages {min(pages)}-{max(pages)}"

    def _format_page_string(self, pages_str: str) -> str:
        """Format pages from string representation"""
        try:
            import ast
            parsed_pages = ast.literal_eval(pages_str)
            if isinstance(parsed_pages, list) and parsed_pages:
                return self._format_page_list(parsed_pages)
        except (ValueError, SyntaxError):
            pass  # If parsing fails, skip pages info
        return ""

    def _format_heading_info(self, headings) -> str:
        """Format heading information for context string"""
        if not headings or not isinstance(headings, list):
            return ""

        # Show last 2 heading levels
        last_headings = headings[-2:]
        return " > ".join(last_headings)

    # ==================== UTILITY METHODS ====================

    def get_supported_formats(self) -> List[str]:
        """Get list of supported document formats"""
        return ['.pdf', '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt', '.html', '.md']

    def list_documents(self) -> List[Dict[str, Any]]:
        """List all processed documents with statistics"""
        try:
            # Try optimized aggregated approach first
            if hasattr(self.vector_store, 'get_documents_summary_aggregated'):
                try:
                    result = self.vector_store.get_documents_summary_aggregated()
                    logger.info(f"Listed {len(result)} processed documents")
                    return result
                except Exception as e:
                    logger.warning(f"Optimized document listing failed, falling back to old method: {e}")

            # Fallback to old method if optimized fails
            all_docs = self.vector_store.get_all_documents()
            doc_stats = self._build_document_stats(all_docs)
            result = self._finalize_document_stats(doc_stats)

            logger.info(f"Listed {len(result)} processed documents (fallback method)")
            return result

        except Exception as e:
            logger.error(f"Failed to list documents: {e}")
            raise

    def _build_document_stats(self, all_docs: List[Dict]) -> Dict[str, Dict]:
        """Build statistics for each document"""
        doc_stats = {}
        for doc in all_docs:
            source = doc.get('source', 'unknown')
            if source not in doc_stats:
                doc_stats[source] = self._create_initial_stats(source, doc)

            self._update_document_stats(doc_stats[source], doc)

        return doc_stats

    def _create_initial_stats(self, source: str, doc: Dict) -> Dict:
        """Create initial statistics structure for a document"""
        return {
            'source': source,
            'file_type': doc.get('file_type', 'unknown'),
            'chunk_count': 0,
            'content_types': set(),
            'pages': set(),
            'has_tables': False,
            'has_formulas': False
        }

    def _update_document_stats(self, stats: Dict, doc: Dict) -> None:
        """Update document statistics with information from a chunk"""
        stats['chunk_count'] += 1
        stats['content_types'].add(doc.get('content_type', 'text'))

        # Handle pages parsing
        pages = self._parse_pages_field(doc.get('pages', []))
        if pages:
            stats['pages'].update(pages)

        stats['has_tables'] = stats['has_tables'] or doc.get('has_tables', False)
        stats['has_formulas'] = stats['has_formulas'] or doc.get('has_formulas', False)

    def _parse_pages_field(self, pages) -> List[int]:
        """Parse pages field from various formats to list of integers"""
        if isinstance(pages, list):
            return pages

        if isinstance(pages, str) and pages:
            return self._parse_string_pages(pages)

        return []

    def _parse_string_pages(self, pages_str: str) -> List[int]:
        """Parse string representation of pages to list of integers"""
        if not pages_str or pages_str == '[]':
            return []

        # Try ast.literal_eval first
        try:
            import ast
            parsed = ast.literal_eval(pages_str)
            return parsed if isinstance(parsed, list) else []
        except (ValueError, SyntaxError):
            pass

        # Fallback to manual parsing
        return self._manual_parse_pages(pages_str)

    def _manual_parse_pages(self, pages_str: str) -> List[int]:
        """Manually parse bracket-enclosed page numbers"""
        if not (pages_str.startswith('[') and pages_str.endswith(']')):
            return []

        try:
            page_content = pages_str[1:-1].strip()
            if not page_content:
                return []

            return [int(x.strip()) for x in page_content.split(',') if x.strip().isdigit()]
        except (ValueError, IndexError):
            return []

    def _finalize_document_stats(self, doc_stats: Dict[str, Dict]) -> List[Dict[str, Any]]:
        """Convert sets to lists and add summary statistics"""
        result = []
        for stats in doc_stats.values():
            stats['content_types'] = list(stats['content_types'])
            stats['pages'] = sorted(stats['pages'])
            stats['total_pages'] = len(stats['pages'])
            result.append(stats)
        return result

    def delete_document(self, source_name: str) -> int:
        """Delete all chunks from a specific document and corresponding blobs from storage"""
        try:
            # Delete from vector store
            deleted_count = self.vector_store.delete_documents_by_source([source_name])
            logger.info(f"Deleted {deleted_count} chunks from vector store for {source_name}")

            # Try to delete corresponding blobs from both originals/ and translated/ folders
            blob_deleted = self._delete_blob_if_exists(source_name)
            if blob_deleted:
                logger.info(f"Also deleted blob(s) for '{source_name}' from Azure Storage")
            else:
                logger.debug(f"No blobs found in either originals/ or translated/ folders for '{source_name}'")

            return deleted_count
        except Exception as e:
            logger.error(f"Failed to delete document {source_name}: {e}")
            raise

    def _delete_blob_if_exists(self, blob_name: str) -> bool:
        """Try to delete a blob from both originals/ and translated/ folders in Azure Storage"""
        try:
            blob_manager = BlobStorageManager(
                settings.AZURE_STORAGE_CONNECTION_STRING,
                settings.AZURE_STORAGE_CONTAINER_NAME
            )

            if not blob_manager.is_available():
                logger.debug("Azure Blob Storage not available, skipping blob deletion")
                return False

            deleted_any = False

            # Try to delete from originals/ folder
            original_blob_path = f"originals/{blob_name}"
            original_deleted = blob_manager.delete_blob(original_blob_path)
            if original_deleted:
                logger.info(f"Deleted blob from originals folder: '{original_blob_path}'")
                deleted_any = True
            else:
                logger.debug(f"Blob not found in originals folder: '{original_blob_path}'")

            # Try to delete from translated/ folder
            translated_blob_path = f"translated/{blob_name}"
            translated_deleted = blob_manager.delete_blob(translated_blob_path)
            if translated_deleted:
                logger.info(f"Deleted blob from translated folder: '{translated_blob_path}'")
                deleted_any = True
            else:
                logger.debug(f"Blob not found in translated folder: '{translated_blob_path}'")

            return deleted_any

        except Exception as e:
            logger.debug(f"Could not delete blobs for '{blob_name}': {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive processing statistics (optimized with SQL aggregations)"""
        try:
            # Try optimized aggregated approach first
            if hasattr(self.vector_store, 'get_statistics_aggregated'):
                try:
                    stats = self.vector_store.get_statistics_aggregated()
                    logger.info(f"Generated optimized statistics for {stats['total_documents']} documents")
                    return stats
                except Exception as e:
                    logger.warning(f"Optimized statistics failed, falling back to old method: {e}")

            # Fallback to old method if optimized fails
            all_docs = self.vector_store.get_all_documents()

            stats = {
                "total_documents": len({d.get('source', 'unknown') for d in all_docs}),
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
                stats['average_chunks_per_document'] = int(round(
                    stats['total_chunks'] / stats['total_documents']
                ))

            logger.info(f"Generated statistics for {stats['total_documents']} documents (fallback method)")
            return stats

        except Exception as e:
            logger.error(f"Failed to generate statistics: {e}")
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
                logger.warning(AZURE_BLOB_NOT_AVAILABLE)
                return []

            return blob_manager.list_blobs(prefix)

        except Exception as e:
            logger.error(f"Failed to list blobs: {e}")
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
                logger.warning(AZURE_BLOB_NOT_AVAILABLE)
                return False

            return blob_manager.upload_blob(file_path, blob_name)

        except Exception as e:
            logger.error(f"Failed to upload {file_path}: {e}")
            return False

    def download_blob_to_temp(self, blob_name: str) -> str:
        """Download a blob to a temporary file (compatibility method)"""
        try:
            blob_manager = BlobStorageManager(
                settings.AZURE_STORAGE_CONNECTION_STRING,
                settings.AZURE_STORAGE_CONTAINER_NAME
            )

            if not blob_manager.is_available():
                raise BlobStorageError(AZURE_BLOB_NOT_AVAILABLE)

            return blob_manager.download_to_temp(blob_name)

        except Exception as e:
            logger.error(f"Failed to download blob {blob_name}: {e}")
            raise

    def delete_blob(self, blob_name: str) -> bool:
        """Delete a blob from storage (compatibility method)
        
        Args:
            blob_name: Name of the blob to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            blob_manager = BlobStorageManager(
                settings.AZURE_STORAGE_CONNECTION_STRING,
                settings.AZURE_STORAGE_CONTAINER_NAME
            )

            if not blob_manager.is_available():
                logger.warning(AZURE_BLOB_NOT_AVAILABLE)
                return False

            return blob_manager.delete_blob(blob_name)

        except Exception as e:
            logger.error(f"Failed to delete blob {blob_name}: {e}")
            return False

    def process_blob(self, blob_name: str) -> Dict[str, Any]:
        """Process a blob from Azure Storage (keeping compatibility)"""
        # This method maintains compatibility with existing blob processing
        try:
            blob_manager = BlobStorageManager(
                settings.AZURE_STORAGE_CONNECTION_STRING,
                settings.AZURE_STORAGE_CONTAINER_NAME
            )

            if not blob_manager.is_available():
                raise BlobStorageError(AZURE_BLOB_NOT_AVAILABLE)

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
            logger.error(f"Failed to process blob {blob_name}: {e}")
            raise

    def get_blob_storage_manager(self) -> "BlobStorageManager":
        """Get a BlobStorageManager instance compatible with translation service"""
        return BlobStorageManager(
            settings.AZURE_STORAGE_CONNECTION_STRING,
            settings.AZURE_STORAGE_CONTAINER_NAME
        )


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

        try:
            logger.info(f"Attempting to embed {len(texts)} texts with intelligent batching")

            # Filter and validate texts
            valid_texts = [text.strip() for text in texts if text.strip()]
            if not valid_texts:
                logger.warning("No valid texts to embed")
                return []

            logger.info(f"Filtered to {len(valid_texts)} valid texts")

            # Process texts in batches
            return self._process_embedding_batches(valid_texts)

        except Exception as e:
            logger.error(f"Error in batch embedding processing: {e}")
            raise

    def _process_embedding_batches(self, valid_texts: List[str]) -> List[List[float]]:
        """Process texts in batches to respect rate limits"""
        import time

        batch_size = 100
        delay_between_batches = 5.0
        all_embeddings = []
        total_batches = (len(valid_texts) + batch_size - 1) // batch_size

        logger.info(f"Processing {len(valid_texts)} texts in {total_batches} batches of {batch_size}")

        for i in range(0, len(valid_texts), batch_size):
            batch_num = (i // batch_size) + 1
            batch_texts = valid_texts[i:i + batch_size]

            # Add delay between batches
            if i > 0:
                logger.info(f"Waiting {delay_between_batches}s between batches to respect rate limits...")
                time.sleep(delay_between_batches)

            batch_embeddings = self._process_single_batch(batch_texts, batch_num, total_batches)
            all_embeddings.extend(batch_embeddings)

        logger.info(f"Successfully generated {len(all_embeddings)} embeddings across {total_batches} batches")
        return all_embeddings

    def _process_single_batch(self, batch_texts: List[str], batch_num: int, total_batches: int) -> List[List[float]]:
        """Process a single batch of texts with retry logic"""

        logger.info(f"Processing batch {batch_num}/{total_batches} ({len(batch_texts)} texts)")

        try:
            response = self.client.embeddings.create(
                input=batch_texts,
                model=self.deployment
            )
            batch_embeddings = [item.embedding for item in response.data]
            logger.info(f"Batch {batch_num}/{total_batches} completed ({len(batch_embeddings)} embeddings)")
            return batch_embeddings

        except Exception as batch_error:
            logger.error(f"Batch {batch_num} failed: {batch_error}")
            return self._retry_batch_on_rate_limit(batch_texts, batch_num, batch_error)

    def _retry_batch_on_rate_limit(self, batch_texts: List[str], batch_num: int, batch_error: Exception) -> List[
        List[float]]:
        """Retry a batch if it failed due to rate limiting"""
        import time

        if "429" in str(batch_error) or "rate" in str(batch_error).lower():
            logger.warning(f"Rate limited on batch {batch_num}, waiting 30s and retrying...")
            time.sleep(30)
            try:
                response = self.client.embeddings.create(
                    input=batch_texts,
                    model=self.deployment
                )
                batch_embeddings = [item.embedding for item in response.data]
                logger.info(f"Batch {batch_num} retry succeeded")
                return batch_embeddings
            except Exception as retry_error:
                logger.error(f"Batch {batch_num} retry failed: {retry_error}")
                raise retry_error
        else:
            raise batch_error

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
            logger.error(AZURE_BLOB_CLIENT_NOT_INITIALIZED)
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
            logger.error(AZURE_BLOB_CLIENT_NOT_INITIALIZED)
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

            logger.info(f"Successfully uploaded {file_path.name} to blob storage as '{blob_name}'")
            return True

        except Exception as e:
            logger.error(f"Failed to upload {file_path.name} to blob storage: {e}")
            return False

    def download_to_temp(self, blob_name: str) -> str:
        """Download a blob to a temporary file"""
        if not self.is_available():
            raise BlobStorageError(AZURE_BLOB_CLIENT_NOT_INITIALIZED)

        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )

            tmp_dir = tempfile.gettempdir()
            tmp_path = os.path.join(tmp_dir, blob_name)

            # Create intermediate directories if needed
            os.makedirs(os.path.dirname(tmp_path), exist_ok=True)

            with open(tmp_path, "wb") as file:
                download_stream = blob_client.download_blob()
                file.write(download_stream.readall())

            logger.info(f"Downloaded blob {blob_name} to {tmp_path}")
            return tmp_path

        except Exception as e:
            logger.error(f"Error downloading blob {blob_name}: {e}")
            raise

    def download_blob_to_file(self, blob_name: str, file_path: str) -> bool:
        """Download a blob to a specific file path
        
        Args:
            blob_name: Name of the blob to download
            file_path: Local file path where to save the blob
            
        Returns:
            True if successful, False otherwise
        """
        if not self.is_available():
            logger.error(AZURE_BLOB_CLIENT_NOT_INITIALIZED)
            return False

        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )

            # Create intermediate directories if needed
            os.makedirs(os.path.dirname(file_path), exist_ok=True)

            with open(file_path, "wb") as file:
                download_stream = blob_client.download_blob()
                file.write(download_stream.readall())

            logger.info(f"Downloaded blob {blob_name} to {file_path}")
            return True

        except Exception as e:
            logger.error(f"Error downloading blob {blob_name} to {file_path}: {e}")
            return False

    def delete_blob(self, blob_name: str) -> bool:
        """Delete a blob from storage
        
        Args:
            blob_name: Name of the blob to delete
            
        Returns:
            True if successful, False otherwise
        """
        if not self.is_available():
            logger.error(AZURE_BLOB_CLIENT_NOT_INITIALIZED)
            return False

        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name,
                blob=blob_name
            )

            blob_client.delete_blob()
            logger.info(f"Successfully deleted blob '{blob_name}'")
            return True

        except Exception as e:
            # Check if it's a "blob not found" error and log as debug instead of error
            error_str = str(e).lower()
            if "blobnotfound" in error_str or "does not exist" in error_str:
                logger.debug(f"Blob '{blob_name}' not found for deletion (already deleted or never existed)")
            else:
                logger.error(f"Failed to delete blob '{blob_name}': {e}")
            return False

    def generate_sas_url(self, blob_name: str, permissions: str = "r", expiry_hours: int = 24) -> str:
        """Generate SAS URL for blob access
        
        Args:
            blob_name: Name of the blob
            permissions: Permissions string (r=read, w=write, l=list)
            expiry_hours: Hours until the SAS token expires
            
        Returns:
            SAS URL for the blob
        """
        if not self.is_available():
            raise BlobStorageError(AZURE_BLOB_CLIENT_NOT_INITIALIZED)

        try:
            # Parse permissions string to BlobSasPermissions using from_string method
            # This is more reliable than manual assignment
            sas_permissions = BlobSasPermissions.from_string(permissions)

            # Generate SAS token
            expiry = datetime.utcnow() + timedelta(hours=expiry_hours)

            # Extract account key from connection string
            account_key = self._extract_account_key()
            if not account_key:
                raise ValueError("Could not extract account key from connection string")

            sas_token = generate_blob_sas(
                account_name=self.blob_service_client.account_name,
                container_name=self.container_name,
                blob_name=blob_name,
                account_key=account_key,
                permission=sas_permissions,
                expiry=expiry,
                start=datetime.utcnow() - timedelta(minutes=5),  # Start 5 minutes ago to account for clock skew
                version="2019-12-12",  # Use same version as Microsoft docs example
                protocol="https"  # Ensure HTTPS only
            )

            # Construct full URL (ensure no double slashes)
            base_url = self.blob_service_client.url.rstrip('/')
            blob_url = f"{base_url}/{self.container_name}/{blob_name}?{sas_token}"

            logger.debug(f"Generated SAS URL for blob {blob_name} with permissions '{permissions}'")
            return blob_url

        except Exception as e:
            logger.error(f"Failed to generate SAS URL for blob {blob_name}: {e}")
            raise

    def _extract_account_key(self) -> str:
        """Extract account key from connection string"""
        try:
            # Access the credential from the blob service client
            credential = self.blob_service_client.credential
            if hasattr(credential, 'account_key'):
                return credential.account_key
            else:
                # Try to extract from connection string in settings
                conn_str = settings.AZURE_STORAGE_CONNECTION_STRING
                if "AccountKey=" in conn_str:
                    key_start = conn_str.find("AccountKey=") + len("AccountKey=")
                    key_end = conn_str.find(";", key_start)
                    if key_end == -1:
                        key_end = len(conn_str)
                    return conn_str[key_start:key_end]

            raise ValueError("Account key not found in credential or connection string")

        except Exception as e:
            logger.error(f"Failed to extract account key: {e}")
            raise


# Factory function for easy instantiation
def create_document_service() -> DocumentProcessingService:
    """Create and return a new DocumentProcessingService instance"""
    return DocumentProcessingService()
