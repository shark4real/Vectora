"""
PDF processing utilities for the Smart Document Q&A Chatbot.
Handles PDF parsing, text extraction, and chunking.
"""

import pdfplumber
import re
from typing import List, Dict, Tuple
from io import BytesIO
import numpy as np
from sentence_transformers import SentenceTransformer


class PDFProcessor:
    """Handle PDF text extraction and processing"""
    
    def __init__(self):
        # Initialize the sentence transformer model for embeddings
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
    
    def extract_text_from_pdf(self, pdf_bytes: bytes) -> Dict:
        """
        Extract text from PDF bytes
        Returns: {
            'text': full_text,
            'pages': [list of page texts],
            'total_pages': int
        }
        """
        try:
            pages_text = []
            full_text = ""
            
            with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
                total_pages = len(pdf.pages)
                
                for page_num, page in enumerate(pdf.pages, 1):
                    page_text = page.extract_text()
                    if page_text:
                        pages_text.append({
                            'page_number': page_num,
                            'text': page_text.strip()
                        })
                        full_text += f"\n--- Page {page_num} ---\n{page_text}\n"
                
                return {
                    'success': True,
                    'text': full_text.strip(),
                    'pages': pages_text,
                    'total_pages': total_pages
                }
        
        except Exception as e:
            return {
                'success': False,
                'error': f"Failed to extract text from PDF: {str(e)}"
            }
    
    def clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove special characters but keep punctuation
        text = re.sub(r'[^\w\s.,!?;:()\-"]', '', text)
        return text.strip()
    
    def chunk_text(self, text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        """
        Split text into overlapping chunks for better context preservation
        """
        words = text.split()
        chunks = []
        
        for i in range(0, len(words), chunk_size - overlap):
            chunk = ' '.join(words[i:i + chunk_size])
            if chunk.strip():
                chunks.append(chunk.strip())
            
            # Break if we've reached the end
            if i + chunk_size >= len(words):
                break
        
        return chunks
    
    def process_pdf_pages(self, pages_data: List[Dict], chunk_size: int = 500) -> List[Dict]:
        """
        Process PDF pages into chunks with metadata
        Returns list of chunks with page numbers and positions
        """
        all_chunks = []
        chunk_index = 0
        
        for page_data in pages_data:
            page_num = page_data['page_number']
            page_text = self.clean_text(page_data['text'])
            
            if not page_text:
                continue
            
            # Create chunks for this page
            page_chunks = self.chunk_text(page_text, chunk_size)
            
            for chunk in page_chunks:
                all_chunks.append({
                    'chunk_index': chunk_index,
                    'page_number': page_num,
                    'text': chunk,
                    'word_count': len(chunk.split())
                })
                chunk_index += 1
        
        return all_chunks
    
    def create_embeddings(self, text_chunks: List[str]) -> np.ndarray:
        """
        Create embeddings for text chunks using sentence transformers
        """
        try:
            embeddings = self.embedding_model.encode(text_chunks)
            return embeddings
        except Exception as e:
            print(f"Error creating embeddings: {e}")
            return np.array([])
    
    def find_similar_chunks(self, query: str, chunk_embeddings: List[np.ndarray], 
                          chunks_data: List[Dict], top_k: int = 3) -> List[Dict]:
        """
        Find most similar chunks to a query using cosine similarity
        """
        try:
            # Create embedding for the query
            query_embedding = self.embedding_model.encode([query])
            
            # Calculate similarities
            similarities = []
            for i, chunk_embedding in enumerate(chunk_embeddings):
                # Cosine similarity
                similarity = np.dot(query_embedding[0], chunk_embedding) / (
                    np.linalg.norm(query_embedding[0]) * np.linalg.norm(chunk_embedding)
                )
                similarities.append({
                    'chunk_index': i,
                    'similarity': similarity,
                    'chunk_data': chunks_data[i]
                })
            
            # Sort by similarity and return top k
            similarities.sort(key=lambda x: x['similarity'], reverse=True)
            return similarities[:top_k]
        
        except Exception as e:
            print(f"Error finding similar chunks: {e}")
            return []
    
    def extract_metadata(self, pdf_bytes: bytes) -> Dict:
        """
        Extract metadata from PDF
        """
        try:
            with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
                metadata = pdf.metadata or {}
                
                return {
                    'title': metadata.get('Title', ''),
                    'author': metadata.get('Author', ''),
                    'subject': metadata.get('Subject', ''),
                    'creator': metadata.get('Creator', ''),
                    'producer': metadata.get('Producer', ''),
                    'creation_date': metadata.get('CreationDate', ''),
                    'modification_date': metadata.get('ModDate', ''),
                    'total_pages': len(pdf.pages)
                }
        
        except Exception as e:
            return {'error': f"Failed to extract metadata: {str(e)}"}


class DocumentProcessor:
    """High-level document processing orchestrator"""
    
    def __init__(self):
        self.pdf_processor = PDFProcessor()
    
    def process_uploaded_pdf(self, pdf_bytes: bytes, filename: str) -> Dict:
        """
        Complete processing pipeline for uploaded PDF
        """
        try:
            # Extract text from PDF
            extraction_result = self.pdf_processor.extract_text_from_pdf(pdf_bytes)
            if not extraction_result['success']:
                return extraction_result
            
            # Process pages into chunks
            chunks_data = self.pdf_processor.process_pdf_pages(extraction_result['pages'])
            
            if not chunks_data:
                return {
                    'success': False,
                    'error': 'No text content found in PDF'
                }
            
            # Create embeddings for all chunks
            chunk_texts = [chunk['text'] for chunk in chunks_data]
            embeddings = self.pdf_processor.create_embeddings(chunk_texts)
            
            if embeddings.size == 0:
                return {
                    'success': False,
                    'error': 'Failed to create embeddings'
                }
            
            # Extract metadata
            metadata = self.pdf_processor.extract_metadata(pdf_bytes)
            
            return {
                'success': True,
                'filename': filename,
                'total_pages': extraction_result['total_pages'],
                'full_text': extraction_result['text'],
                'chunks_data': chunks_data,
                'embeddings': embeddings.tolist(),  # Convert to list for JSON storage
                'metadata': metadata,
                'chunk_count': len(chunks_data)
            }
        
        except Exception as e:
            return {
                'success': False,
                'error': f"Processing failed: {str(e)}"
            }