from django.db import models
import uuid
from django.utils import timezone


class Document(models.Model):
    """Model for uploaded PDF documents"""
    document_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    filename = models.CharField(max_length=255)
    file_path = models.CharField(max_length=500)  # Path in Supabase storage
    file_size = models.BigIntegerField()  # Size in bytes
    upload_time = models.DateTimeField(default=timezone.now)
    is_processed = models.BooleanField(default=False)  # Whether embeddings are created
    total_pages = models.IntegerField(null=True, blank=True)
    
    class Meta:
        db_table = 'documents'
    
    def __str__(self):
        return f"{self.filename} ({self.document_id})"


class ChatSession(models.Model):
    """Model for chat sessions"""
    session_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE)
    created_at = models.DateTimeField(default=timezone.now)
    last_activity = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'chat_sessions'
    
    def __str__(self):
        return f"Chat Session {self.session_id} for {self.document.filename}"


class Message(models.Model):
    """Model for chat messages"""
    MESSAGE_TYPES = [
        ('user', 'User'),
        ('assistant', 'Assistant'),
        ('system', 'System'),
    ]
    
    message_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='messages')
    message_type = models.CharField(max_length=10, choices=MESSAGE_TYPES)
    content = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    
    # For assistant messages, store the source reference
    source_page = models.IntegerField(null=True, blank=True)
    source_text = models.TextField(null=True, blank=True)  # The actual text chunk used
    confidence_score = models.FloatField(null=True, blank=True)
    
    class Meta:
        db_table = 'messages'
        ordering = ['created_at']
    
    def __str__(self):
        return f"{self.message_type}: {self.content[:50]}..."


class DocumentEmbedding(models.Model):
    """Model for document text chunks and their embeddings"""
    embedding_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='embeddings')
    chunk_index = models.IntegerField()  # Order of chunk in document
    page_number = models.IntegerField()
    text_content = models.TextField()  # The actual text chunk
    embedding_vector = models.JSONField()  # Store as JSON array
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'embeddings'
        unique_together = ['document', 'chunk_index']
        indexes = [
            models.Index(fields=['document', 'page_number']),
            models.Index(fields=['document', 'chunk_index']),
        ]
    
    def __str__(self):
        return f"Embedding {self.chunk_index} for {self.document.filename}"


class DocumentSummary(models.Model):
    """Model for document summaries"""
    summary_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.OneToOneField(Document, on_delete=models.CASCADE, related_name='summary')
    summary_text = models.TextField()
    key_points = models.JSONField(default=list)  # List of key points
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'summaries'
    
    def __str__(self):
        return f"Summary for {self.document.filename}"
