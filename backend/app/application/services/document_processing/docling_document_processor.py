"""
Docling Document Processor - Single responsibility for document conversion and chunking
"""

import logging
from pathlib import Path
from typing import List, Dict, Any

from docling.document_converter import DocumentConverter
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import PdfFormatOption
from docling.chunking import HybridChunker

from app.application.interfaces.document_processing import IDocumentProcessor

logger = logging.getLogger(__name__)


class DoclingDocumentProcessor(IDocumentProcessor):
    """
    Clean document processor using Docling engine.
    
    Single Responsibility: Document conversion and intelligent chunking only.
    No dependencies on embeddings, vector storage, or blob operations.
    """
    
    def __init__(self):
        """Initialize Docling processor with optimal configuration"""
        self._doc_converter = self._setup_docling_converter()
        self._chunker = self._setup_chunker()
        logger.info("✅ DoclingDocumentProcessor initialized")
    
    def _setup_docling_converter(self) -> DocumentConverter:
        """Setup Docling converter with optimal configuration for educational content"""
        
        # Configure pipeline for educational/professional documents
        pipeline_options = PdfPipelineOptions()
        pipeline_options.do_ocr = True  # Handle scanned documents
        pipeline_options.do_table_structure = True  # Preserve table structure
        pipeline_options.table_structure_options.do_cell_matching = True
        
        # Multi-language support (Romanian + English)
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
        """Setup intelligent chunker optimized for Azure embeddings"""
        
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
    
    def process_document(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Process document into intelligent chunks with metadata.
        
        Args:
            file_path: Path to the document file
            
        Returns:
            List of chunks with page_content and comprehensive metadata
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
    
    def get_supported_formats(self) -> List[str]:
        """Get list of supported document formats"""
        return ['.pdf', '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt', '.html', '.md']
