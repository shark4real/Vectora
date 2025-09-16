"""
Supabase client configuration for PDF chat application.
Handles database operations and file storage.
"""

import os
from supabase import create_client, Client
from django.conf import settings


class SupabaseClient:
    _instance = None
    _client = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SupabaseClient, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._client is None:
            url = getattr(settings, 'SUPABASE_URL', None)
            key = getattr(settings, 'SUPABASE_KEY', None)
            
            if not url or not key:
                raise ValueError("Supabase URL and Key must be provided in settings")
            
            self._client = create_client(url, key)
    
    @property
    def client(self) -> Client:
        return self._client


def get_supabase_client() -> Client:
    """Get Supabase client instance"""
    return SupabaseClient().client


class SupabaseStorage:
    """Handle file operations with Supabase Storage"""
    
    def __init__(self, bucket_name: str = "pdfs"):
        self.client = get_supabase_client()
        self.bucket_name = bucket_name
    
    def upload_file(self, file_path: str, file_data: bytes) -> dict:
        """Upload file to Supabase storage"""
        try:
            result = self.client.storage.from_(self.bucket_name).upload(
                file_path, file_data
            )
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def download_file(self, file_path: str) -> dict:
        """Download file from Supabase storage"""
        try:
            result = self.client.storage.from_(self.bucket_name).download(file_path)
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def delete_file(self, file_path: str) -> dict:
        """Delete file from Supabase storage"""
        try:
            result = self.client.storage.from_(self.bucket_name).remove([file_path])
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_public_url(self, file_path: str) -> str:
        """Get public URL for file"""
        try:
            result = self.client.storage.from_(self.bucket_name).get_public_url(file_path)
            return result
        except Exception as e:
            return None


class SupabaseDB:
    """Handle database operations with Supabase"""
    
    def __init__(self):
        self.client = get_supabase_client()
    
    def insert_document(self, data: dict) -> dict:
        """Insert document record"""
        try:
            result = self.client.table("documents").insert(data).execute()
            return {"success": True, "data": result.data}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def insert_chat_session(self, data: dict) -> dict:
        """Insert chat session record"""
        try:
            result = self.client.table("chat_sessions").insert(data).execute()
            return {"success": True, "data": result.data}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def insert_message(self, data: dict) -> dict:
        """Insert chat message record"""
        try:
            result = self.client.table("messages").insert(data).execute()
            return {"success": True, "data": result.data}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def insert_embedding(self, data: dict) -> dict:
        """Insert document embedding record"""
        try:
            result = self.client.table("embeddings").insert(data).execute()
            return {"success": True, "data": result.data}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_chat_session(self, session_id: str) -> dict:
        """Get chat session by ID"""
        try:
            result = self.client.table("chat_sessions").select("*").eq("session_id", session_id).execute()
            return {"success": True, "data": result.data}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_messages(self, session_id: str) -> dict:
        """Get messages for a chat session"""
        try:
            result = self.client.table("messages").select("*").eq("session_id", session_id).order("created_at").execute()
            return {"success": True, "data": result.data}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_embeddings(self, document_id: str) -> dict:
        """Get embeddings for a document"""
        try:
            result = self.client.table("embeddings").select("*").eq("document_id", document_id).execute()
            return {"success": True, "data": result.data}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def delete_session_data(self, session_id: str) -> dict:
        """Delete all data for a session (cleanup on exit)"""
        try:
            # Delete messages first (foreign key constraint)
            self.client.table("messages").delete().eq("session_id", session_id).execute()
            
            # Delete chat session
            result = self.client.table("chat_sessions").delete().eq("session_id", session_id).execute()
            
            return {"success": True, "data": result.data}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def delete_document_data(self, document_id: str) -> dict:
        """Delete document and its embeddings"""
        try:
            # Delete embeddings first
            self.client.table("embeddings").delete().eq("document_id", document_id).execute()
            
            # Delete document
            result = self.client.table("documents").delete().eq("document_id", document_id).execute()
            
            return {"success": True, "data": result.data}
        except Exception as e:
            return {"success": False, "error": str(e)}