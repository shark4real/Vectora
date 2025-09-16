from django.shortcuts import render
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
from django.views import View
import json
import uuid
from datetime import datetime
import os

from .models import Document, ChatSession, Message, DocumentEmbedding, DocumentSummary
from .pdf_processor import DocumentProcessor
from .groq_client import get_groq_client
from .supabase_client import SupabaseStorage, SupabaseDB
from .pdf_generator import ChatPDFGenerator


class HomeView(View):
    """Main page view"""
    
    def get(self, request):
        return render(request, 'pdfchat/index.html')


@method_decorator(csrf_exempt, name='dispatch')
class PDFUploadView(View):
    """Handle PDF file uploads and processing"""
    
    def post(self, request):
        try:
            # Check if file was uploaded
            if 'pdf_file' not in request.FILES:
                return JsonResponse({
                    'success': False,
                    'error': 'No PDF file uploaded'
                }, status=400)
            
            pdf_file = request.FILES['pdf_file']
            
            # Validate file type
            if not pdf_file.name.lower().endswith('.pdf'):
                return JsonResponse({
                    'success': False,
                    'error': 'Please upload a PDF file'
                }, status=400)
            
            # Validate file size (100MB limit)
            if pdf_file.size > 100 * 1024 * 1024:
                return JsonResponse({
                    'success': False,
                    'error': 'File size too large. Maximum 100MB allowed.'
                }, status=400)
            
            # Generate unique document ID
            document_id = str(uuid.uuid4())
            file_path = f"documents/{document_id}/{pdf_file.name}"
            
            # Read file content
            pdf_bytes = pdf_file.read()
            
            # Upload to Supabase Storage
            storage = SupabaseStorage()
            upload_result = storage.upload_file(file_path, pdf_bytes)
            
            if not upload_result['success']:
                return JsonResponse({
                    'success': False,
                    'error': f'Failed to upload file: {upload_result["error"]}'
                }, status=500)
            
            # Process PDF
            processor = DocumentProcessor()
            processing_result = processor.process_uploaded_pdf(pdf_bytes, pdf_file.name)
            
            if not processing_result['success']:
                # Cleanup uploaded file
                storage.delete_file(file_path)
                return JsonResponse({
                    'success': False,
                    'error': processing_result['error']
                }, status=500)
            
            # Save document to database (local Django models for session management)
            document = Document.objects.create(
                document_id=document_id,
                filename=pdf_file.name,
                file_path=file_path,
                file_size=pdf_file.size,
                total_pages=processing_result['total_pages'],
                is_processed=True
            )
            
            # Save to Supabase database as well
            supabase_db = SupabaseDB()
            supabase_db.insert_document({
                'document_id': document_id,
                'filename': pdf_file.name,
                'file_path': file_path,
                'file_size': pdf_file.size,
                'total_pages': processing_result['total_pages'],
                'is_processed': True
            })
            
            # Save embeddings to both local and Supabase
            chunks_data = processing_result['chunks_data']
            embeddings = processing_result['embeddings']
            
            for i, (chunk_data, embedding) in enumerate(zip(chunks_data, embeddings)):
                # Local storage
                DocumentEmbedding.objects.create(
                    document=document,
                    chunk_index=chunk_data['chunk_index'],
                    page_number=chunk_data['page_number'],
                    text_content=chunk_data['text'],
                    embedding_vector=embedding
                )
                
                # Supabase storage
                supabase_db.insert_embedding({
                    'document_id': document_id,
                    'chunk_index': chunk_data['chunk_index'],
                    'page_number': chunk_data['page_number'],
                    'text_content': chunk_data['text'],
                    'embedding_vector': embedding
                })
            
            # Store document ID in session
            request.session['document_id'] = document_id
            
            return JsonResponse({
                'success': True,
                'document_id': document_id,
                'filename': pdf_file.name,
                'total_pages': processing_result['total_pages'],
                'chunk_count': processing_result['chunk_count'],
                'message': 'PDF uploaded and processed successfully!'
            })
        
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'Unexpected error: {str(e)}'
            }, status=500)


@method_decorator(csrf_exempt, name='dispatch')
class ChatView(View):
    """Handle chat interactions with the PDF"""
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            user_question = data.get('question', '').strip()
            document_id = data.get('document_id') or request.session.get('document_id')
            
            if not user_question:
                return JsonResponse({
                    'success': False,
                    'error': 'Please provide a question'
                }, status=400)
            
            if not document_id:
                return JsonResponse({
                    'success': False,
                    'error': 'No document found. Please upload a PDF first.'
                }, status=400)
            
            # Get or create chat session
            session_id = self._get_or_create_session(request, document_id)
            
            # Get document and its embeddings
            try:
                document = Document.objects.get(document_id=document_id)
                embeddings = DocumentEmbedding.objects.filter(document=document)
                
                if not embeddings.exists():
                    return JsonResponse({
                        'success': False,
                        'error': 'Document embeddings not found'
                    }, status=404)
                
            except Document.DoesNotExist:
                return JsonResponse({
                    'success': False,
                    'error': 'Document not found'
                }, status=404)
            
            # Find relevant chunks using similarity search
            processor = DocumentProcessor()
            
            # Prepare data for similarity search
            chunk_embeddings = [emb.embedding_vector for emb in embeddings]
            chunks_data = [{
                'chunk_index': emb.chunk_index,
                'page_number': emb.page_number,
                'text': emb.text_content
            } for emb in embeddings]
            
            # Find similar chunks
            similar_chunks = processor.pdf_processor.find_similar_chunks(
                user_question, chunk_embeddings, chunks_data, top_k=5
            )
            
            # Get conversation history
            chat_session = ChatSession.objects.get(session_id=session_id)
            conversation_history = []
            recent_messages = Message.objects.filter(session=chat_session).order_by('-created_at')[:10]
            
            for msg in reversed(recent_messages):
                conversation_history.append({
                    'role': 'user' if msg.message_type == 'user' else 'assistant',
                    'content': msg.content
                })
            
            # Generate response using Groq
            groq_client = get_groq_client()
            response_result = groq_client.generate_chat_response(
                user_question, similar_chunks, conversation_history
            )
            
            if not response_result['success']:
                return JsonResponse({
                    'success': False,
                    'error': response_result['error']
                }, status=500)
            
            # Save user message
            user_message = Message.objects.create(
                session=chat_session,
                message_type='user',
                content=user_question
            )
            
            # Save assistant response
            assistant_message = Message.objects.create(
                session=chat_session,
                message_type='assistant',
                content=response_result['answer'],
                source_page=similar_chunks[0]['chunk_data']['page_number'] if similar_chunks else None,
                source_text=similar_chunks[0]['chunk_data']['text'][:500] if similar_chunks else None,
                confidence_score=similar_chunks[0]['similarity'] if similar_chunks else None
            )
            
            # Save to Supabase as well
            supabase_db = SupabaseDB()
            supabase_db.insert_message({
                'session_id': session_id,
                'message_type': 'user',
                'content': user_question
            })
            supabase_db.insert_message({
                'session_id': session_id,
                'message_type': 'assistant',
                'content': response_result['answer'],
                'source_page': similar_chunks[0]['chunk_data']['page_number'] if similar_chunks else None,
                'source_text': similar_chunks[0]['chunk_data']['text'][:500] if similar_chunks else None,
                'confidence_score': similar_chunks[0]['similarity'] if similar_chunks else None
            })
            
            return JsonResponse({
                'success': True,
                'answer': response_result['answer'],
                'sources': response_result['sources'],
                'session_id': session_id,
                'message_id': str(assistant_message.message_id)
            })
        
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'Chat error: {str(e)}'
            }, status=500)
    
    def _get_or_create_session(self, request, document_id):
        """Get existing session or create new one"""
        session_id = request.session.get('chat_session_id')
        
        if session_id:
            try:
                chat_session = ChatSession.objects.get(session_id=session_id)
                if str(chat_session.document.document_id) == document_id:
                    return session_id
            except ChatSession.DoesNotExist:
                pass
        
        # Create new session
        document = Document.objects.get(document_id=document_id)
        session_id = str(uuid.uuid4())
        
        ChatSession.objects.create(
            session_id=session_id,
            document=document
        )
        
        # Save to Supabase
        supabase_db = SupabaseDB()
        supabase_db.insert_chat_session({
            'session_id': session_id,
            'document_id': document_id
        })
        
        request.session['chat_session_id'] = session_id
        return session_id


@method_decorator(csrf_exempt, name='dispatch')
class SummarizeView(View):
    """Handle PDF summarization"""
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            document_id = data.get('document_id') or request.session.get('document_id')
            
            if not document_id:
                return JsonResponse({
                    'success': False,
                    'error': 'No document found. Please upload a PDF first.'
                }, status=400)
            
            try:
                document = Document.objects.get(document_id=document_id)
                
                # Check if summary already exists
                try:
                    existing_summary = DocumentSummary.objects.get(document=document)
                    return JsonResponse({
                        'success': True,
                        'summary': existing_summary.summary_text,
                        'key_points': existing_summary.key_points,
                        'cached': True
                    })
                except DocumentSummary.DoesNotExist:
                    pass
                
                # Get document text from embeddings (reconstruct)
                embeddings = DocumentEmbedding.objects.filter(document=document).order_by('chunk_index')
                full_text = ' '.join([emb.text_content for emb in embeddings])
                
                if not full_text.strip():
                    return JsonResponse({
                        'success': False,
                        'error': 'No text content found for document'
                    }, status=404)
                
                # Generate summary using Groq
                groq_client = get_groq_client()
                summary_result = groq_client.summarize_document(full_text, document.filename)
                
                if not summary_result['success']:
                    return JsonResponse({
                        'success': False,
                        'error': summary_result['error']
                    }, status=500)
                
                # Save summary
                summary = DocumentSummary.objects.create(
                    document=document,
                    summary_text=summary_result['summary'],
                    key_points=summary_result['key_points']
                )
                
                return JsonResponse({
                    'success': True,
                    'summary': summary_result['summary'],
                    'key_points': summary_result['key_points'],
                    'cached': False
                })
                
            except Document.DoesNotExist:
                return JsonResponse({
                    'success': False,
                    'error': 'Document not found'
                }, status=404)
        
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'Summarization error: {str(e)}'
            }, status=500)


class ExportChatView(View):
    """Export chat conversation as PDF"""
    
    def get(self, request):
        session_id = request.session.get('chat_session_id')
        
        if not session_id:
            return JsonResponse({
                'success': False,
                'error': 'No active chat session found'
            }, status=400)
        
        try:
            chat_session = ChatSession.objects.get(session_id=session_id)
            messages = Message.objects.filter(session=chat_session).order_by('created_at')
            
            # Prepare conversation data for PDF
            conversation = []
            for msg in messages:
                conversation.append({
                    'type': msg.message_type,
                    'content': msg.content,
                    'timestamp': msg.created_at.isoformat(),
                    'source_page': msg.source_page
                })
            
            conversation_data = {
                'document': chat_session.document.filename,
                'conversation': conversation,
                'session_id': session_id
            }
            
            # Generate PDF
            pdf_generator = ChatPDFGenerator()
            pdf_result = pdf_generator.generate_chat_pdf(conversation_data)
            
            if not pdf_result['success']:
                return JsonResponse({
                    'success': False,
                    'error': pdf_result['error']
                }, status=500)
            
            # Return PDF as download
            response = HttpResponse(pdf_result['pdf_data'], content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="{pdf_result["filename"]}"'
            return response
        
        except ChatSession.DoesNotExist:
            return JsonResponse({
                'success': False,
                'error': 'Chat session not found'
            }, status=404)
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'Export failed: {str(e)}'
            }, status=500)


class CleanupView(View):
    """Cleanup session data when user exits"""
    
    def post(self, request):
        try:
            document_id = request.session.get('document_id')
            session_id = request.session.get('chat_session_id')
            
            if document_id:
                # Delete from Supabase storage
                try:
                    document = Document.objects.get(document_id=document_id)
                    storage = SupabaseStorage()
                    storage.delete_file(document.file_path)
                    
                    # Delete from Supabase database
                    supabase_db = SupabaseDB()
                    if session_id:
                        supabase_db.delete_session_data(session_id)
                    supabase_db.delete_document_data(document_id)
                    
                    # Delete from local database
                    document.delete()  # This will cascade delete related objects
                    
                except Document.DoesNotExist:
                    pass
            
            # Clear session
            request.session.flush()
            
            return JsonResponse({
                'success': True,
                'message': 'Session cleaned up successfully'
            })
        
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': f'Cleanup error: {str(e)}'
            }, status=500)
