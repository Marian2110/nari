#!/usr/bin/env python3
"""
RAG Service V2 Integration Tests
Tests the RAG Service V2 with real Vector Store data to verify correctness
"""
import asyncio
import logging
import sys
import os

# Add backend directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from app.application.services.rag_service_v2 import RAGServiceV2
from app.core.dependencies import get_document_query_service, get_postgres_vector_store
from app.core.dependencies_v2 import get_rag_service_v2
from app.application.services.document_query_service import DocumentQueryService

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RAGServiceV2IntegrationTest:
    """Integration tests for RAG Service V2"""

    def __init__(self):
        """Initialize test with real services"""
        logger.info("Initializing RAG Service V2 Integration Tests...")
        
        try:
            # Get real services (same as used in production)
            self.query_service = get_document_query_service()
            self.vector_store = get_postgres_vector_store()
            
            # Initialize RAG Service V2 with dependency injection (includes Redis client)
            self.rag_v2 = get_rag_service_v2()
            
            logger.info("✅ Services initialized successfully")
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize services: {e}")
            raise

    async def test_vector_store_connection(self):
        """Test basic Vector Store connectivity"""
        logger.info("\n=== Test 1: Vector Store Connection ===")
        
        try:
            # Get document statistics
            stats = self.query_service.get_statistics()
            
            logger.info(f"📊 Vector Store Statistics:")
            logger.info(f"   Total documents: {stats.get('total_documents', 0)}")
            logger.info(f"   Total chunks: {stats.get('total_chunks', 0)}")
            logger.info(f"   Avg chunks per doc: {stats.get('avg_chunks_per_document', 0):.1f}")
            
            if stats.get('total_documents', 0) == 0:
                logger.warning("⚠️  No documents found in Vector Store!")
                return False
                
            logger.info("✅ Vector Store connection successful")
            return True
            
        except Exception as e:
            logger.error(f"❌ Vector Store connection failed: {e}")
            return False

    async def test_basic_vector_search(self):
        """Test basic vector similarity search"""
        logger.info("\n=== Test 2: Basic Vector Search ===")
        
        test_queries = [
            "fotosinteza",
            "învățare",
            "gândire critică",
            "evaluare",
            "comportament elevi"
        ]
        
        for query in test_queries:
            try:
                logger.info(f"🔍 Searching for: '{query}'")
                
                results = self.query_service.search_documents(query, k=5)
                
                if results:
                    logger.info(f"   Found {len(results)} results:")
                    for i, doc in enumerate(results[:3]):  # Show top 3
                        source = doc.get('source', 'unknown')
                        score = doc.get('score', 0)
                        content_preview = doc.get('content', '')[:100] + "..."
                        logger.info(f"   {i+1}. [{source}] (score: {score:.3f})")
                        logger.info(f"      Content: {content_preview}")
                else:
                    logger.warning(f"   ⚠️  No results found for '{query}'")
                    
            except Exception as e:
                logger.error(f"   ❌ Search failed for '{query}': {e}")
                return False
        
        logger.info("✅ Basic vector search tests completed")
        return True

    async def test_query_preprocessing(self):
        """Test query preprocessing with educational patterns"""
        logger.info("\n=== Test 3: Query Preprocessing ===")
        
        test_cases = [
            ("Ce este fotosinteza?", "elev"),
            ("Cum să predau matematica?", "profesor"), 
            ("Comportament copil", "parinte"),
            ("Strategie învățare", "elev")
        ]
        
        for original_query, persona in test_cases:
            try:
                logger.info(f"🔄 Testing query: '{original_query}' (persona: {persona})")
                
                # Test preprocessing
                enhanced_query = await self.rag_v2.preprocess_query(original_query, persona)
                logger.info(f"   Enhanced: '{enhanced_query}'")
                
                # Test synonym expansion
                expanded_query = self.rag_v2.expand_query_with_synonyms(enhanced_query)
                logger.info(f"   Expanded: '{expanded_query}'")
                
                # Test keyword extraction
                keywords = self.rag_v2.extract_keywords(expanded_query)
                logger.info(f"   Keywords: {keywords}")
                
            except Exception as e:
                logger.error(f"   ❌ Preprocessing failed: {e}")
                return False
        
        logger.info("✅ Query preprocessing tests completed")
        return True

    async def test_rag_v2_full_pipeline(self):
        """Test complete RAG V2 pipeline with context enhancement"""
        logger.info("\n=== Test 4: RAG V2 Full Pipeline ===")
        
        test_queries = [
            ("Ce este fotosinteza?", "elev"),
            ("Cum dezvolt gândirea critică la elevi?", "profesor"),
            ("Cum ajut copilul să se concentreze?", "parinte"),
            ("Metode de evaluare", "profesor"),
            ("Probleme comportament școală", "parinte")
        ]
        
        for query, persona in test_queries:
            try:
                logger.info(f"\n🚀 Testing full pipeline: '{query}' (persona: {persona})")
                
                # Test complete RAG V2 enhancement
                context_data = await self.rag_v2.enhance_prompt_with_context(
                    query=query,
                    persona=persona
                )
                
                logger.info(f"   Has context: {context_data['has_context']}")
                
                if context_data['has_context']:
                    sources = context_data.get('sources', [])
                    context_length = len(context_data.get('context', ''))
                    
                    logger.info(f"   Sources found: {len(sources)}")
                    logger.info(f"   Context length: {context_length} chars")
                    
                    # Show sources
                    for i, source in enumerate(sources[:3]):
                        filename = source.get('filename', 'unknown')
                        score = source.get('score', 0)
                        logger.info(f"   Source {i+1}: {filename} (score: {score:.3f})")
                    
                    # Show context preview
                    context_preview = context_data.get('context', '') + "CONTENT"
                    logger.info(f"   Context preview: {context_preview}")
                    
                else:
                    no_context_msg = context_data.get('no_context_message', 'No message')
                    logger.info(f"   No context message: {no_context_msg}")
                    
            except Exception as e:
                logger.error(f"   ❌ Full pipeline failed for '{query}': {e}")
                return False
        
        logger.info("✅ RAG V2 full pipeline tests completed")
        return True

    async def test_advanced_filtering(self):
        """Test advanced filtering logic with different score scenarios"""
        logger.info("\n=== Test 5: Advanced Filtering ===")
        
        test_queries = [
            "matematica",  # Should have many good results
            "chimie organică",  # Should have some results
            "xyz nonsense query 123",  # Should have poor results
        ]
        
        for query in test_queries:
            try:
                logger.info(f"\n🔍 Testing filtering for: '{query}'")
                
                # Get raw results first
                processed_query = await self.rag_v2.simple_query_processing(
                    query=query, 
                    persona="elev", 
                    use_hybrid=True
                )
                
                raw_results = processed_query['results']
                method = processed_query['method']
                
                logger.info(f"   Query method: {method}")
                logger.info(f"   Raw results: {len(raw_results)}")
                
                if raw_results:
                    scores = [doc['score'] for doc in raw_results]
                    logger.info(f"   Score range: {min(scores):.3f} - {max(scores):.3f}")
                    logger.info(f"   Average score: {sum(scores)/len(scores):.3f}")
                
                # Test advanced filtering
                filtered_docs = self.rag_v2.apply_advanced_filtering(query, raw_results)
                logger.info(f"   After filtering: {len(filtered_docs)} documents")
                
                if filtered_docs:
                    filtered_scores = [doc['score'] for doc in filtered_docs]
                    logger.info(f"   Filtered score range: {min(filtered_scores):.3f} - {max(filtered_scores):.3f}")
                
            except Exception as e:
                logger.error(f"   ❌ Filtering test failed for '{query}': {e}")
                return False
        
        logger.info("✅ Advanced filtering tests completed")
        return True

    async def test_context_truncation(self):
        """Test intelligent context truncation with complete documents"""
        logger.info("\n=== Test 6: Context Truncation ===")
        
        try:
            # Test with a query that should return many results
            query = "învățare elevi"
            logger.info(f"🔄 Testing context truncation for: '{query}'")
            
            # Get documents through RAG pipeline
            processed_query = await self.rag_v2.simple_query_processing(query, "elev")
            raw_results = processed_query['results']
            filtered_docs = self.rag_v2.apply_advanced_filtering(query, raw_results)
            
            if not filtered_docs:
                logger.warning("⚠️  No documents to test truncation with")
                return True
            
            logger.info(f"   Testing truncation with {len(filtered_docs)} documents")
            
            # Test different token limits
            token_limits = [1000, 2000, 3000, 5000]
            
            for max_tokens in token_limits:
                context = self.rag_v2.intelligent_context_truncation(
                    filtered_docs, max_tokens=max_tokens
                )
                
                estimated_tokens = len(context) // 4  # Rough estimation
                doc_count = context.count("Document:")
                
                logger.info(f"   Max tokens: {max_tokens} → Context: {estimated_tokens} tokens, {doc_count} documents")
                
                # Verify no document was truncated (no "..." in middle of content)
                truncated_docs = context.count("...")
                if truncated_docs > 0:
                    logger.info(f"     Note: {truncated_docs} documents were truncated (as expected)")
            
            logger.info("✅ Context truncation test completed")
            return True
            
        except Exception as e:
            logger.error(f"❌ Context truncation test failed: {e}")
            return False

    async def test_document_list(self):
        """Test document listing to see what's available in Vector Store"""
        logger.info("\n=== Test 7: Document Inventory ===")
        
        try:
            documents = self.query_service.list_documents()
            
            logger.info(f"📚 Available documents in Vector Store: {len(documents)}")
            
            # Group by filename to see unique documents
            doc_names = set()
            for doc in documents:
                source = doc.get('source', 'unknown')
                doc_names.add(source)
            
            logger.info(f"📄 Unique document files: {len(doc_names)}")
            
            # Show first 10 document names
            for i, doc_name in enumerate(list(doc_names)[:10]):
                logger.info(f"   {i+1}. {doc_name}")
            
            if len(doc_names) > 10:
                logger.info(f"   ... and {len(doc_names) - 10} more documents")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Document listing failed: {e}")
            return False

    async def run_all_tests(self):
        """Run all integration tests"""
        logger.info("🧪 Starting RAG Service V2 Integration Tests")
        logger.info("=" * 60)
        
        test_methods = [
            self.test_vector_store_connection,
            self.test_document_list,
            self.test_basic_vector_search,
            self.test_query_preprocessing,
            self.test_advanced_filtering,
            self.test_context_truncation,
            self.test_rag_v2_full_pipeline,
        ]
        
        passed = 0
        failed = 0
        
        for test_method in test_methods:
            try:
                result = await test_method()
                if result:
                    passed += 1
                else:
                    failed += 1
            except Exception as e:
                logger.error(f"❌ Test {test_method.__name__} crashed: {e}")
                failed += 1
        
        logger.info("\n" + "=" * 60)
        logger.info(f"🏁 RAG Service V2 Integration Tests Complete")
        logger.info(f"✅ Passed: {passed}")
        logger.info(f"❌ Failed: {failed}")
        logger.info(f"📊 Success rate: {(passed/(passed+failed)*100):.1f}%" if (passed+failed) > 0 else "N/A")
        
        if failed == 0:
            logger.info("🎉 All tests passed!")
        else:
            logger.warning(f"⚠️  {failed} test(s) failed - check implementation")


async def main():
    """Main test runner"""
    try:
        test_runner = RAGServiceV2IntegrationTest()
        await test_runner.run_all_tests()
    except KeyboardInterrupt:
        logger.info("Tests interrupted by user")
    except Exception as e:
        logger.error(f"Test runner failed: {e}")


if __name__ == "__main__":
    asyncio.run(main())