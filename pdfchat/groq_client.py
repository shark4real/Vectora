"""
Groq API integration for chat responses and PDF summarization.
"""

import os
from groq import Groq
from django.conf import settings
from typing import List, Dict, Optional


class GroqClient:
    """Handle Groq API interactions"""
    
    def __init__(self):
        api_key = getattr(settings, 'GROQ_API_KEY', None)
        if not api_key:
            raise ValueError("Groq API key not found in settings")
        
        self.client = Groq(api_key=api_key)
        self.model = "llama-3.1-8b-instant"  # Fast and reliable instant model
    
    def generate_chat_response(self, user_question: str, context_chunks: List[Dict], 
                             conversation_history: List[Dict] = None) -> Dict:
        """
        Generate a chat response based on user question and PDF context
        """
        try:
            # Build context from relevant chunks
            context_text = self._build_context_from_chunks(context_chunks)
            
            # Build the prompt
            system_prompt = self._build_system_prompt()
            user_prompt = self._build_user_prompt(user_question, context_text)
            
            # Build messages for the conversation
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add conversation history if provided
            if conversation_history:
                for msg in conversation_history[-6:]:  # Keep last 6 messages for context
                    messages.append({
                        "role": msg["role"],
                        "content": msg["content"]
                    })
            
            messages.append({"role": "user", "content": user_prompt})
            
            # Make API call
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=1000,
                temperature=0.7,
                top_p=0.9
            )
            
            answer = response.choices[0].message.content
            
            # Extract source information from context chunks
            sources = self._extract_source_info(context_chunks)
            
            return {
                "success": True,
                "answer": answer,
                "sources": sources,
                "model": self.model,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }
            }
        
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to generate response: {str(e)}"
            }
    
    def summarize_document(self, full_text: str, filename: str) -> Dict:
        """
        Generate a comprehensive summary of the document
        """
        try:
            # Truncate text if too long (keep within token limits)
            max_chars = 12000  # Approximate token limit
            if len(full_text) > max_chars:
                full_text = full_text[:max_chars] + "..."
            
            system_prompt = """You are an expert document summarizer. Create a comprehensive, well-structured summary of the provided document. Include:

1. **Main Topic/Subject**: What the document is primarily about
2. **Key Points**: 5-7 most important points or findings
3. **Structure Overview**: How the document is organized
4. **Important Details**: Critical facts, figures, or conclusions
5. **Purpose/Context**: Why this document was created

Make the summary clear, concise, and useful for someone who hasn't read the full document."""

            user_prompt = f"""Please provide a comprehensive summary of this document titled "{filename}":

{full_text}

Format your response with clear sections and bullet points where appropriate."""

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=1500,
                temperature=0.5,
                top_p=0.9
            )
            
            summary = response.choices[0].message.content
            
            # Extract key points (simple extraction based on bullet points or numbered lists)
            key_points = self._extract_key_points(summary)
            
            return {
                "success": True,
                "summary": summary,
                "key_points": key_points,
                "model": self.model,
                "usage": {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }
            }
        
        except Exception as e:
            return {
                "success": False,
                "error": f"Failed to generate summary: {str(e)}"
            }
    
    def _build_system_prompt(self) -> str:
        """Build the system prompt for chat responses"""
        return """You are an intelligent document assistant that helps users understand and extract information from PDF documents. 

Your role:
- Answer questions based ONLY on the provided document context
- Be accurate and cite specific parts of the document when possible
- If the information isn't in the provided context, clearly state that
- Provide helpful, detailed responses while staying grounded in the source material
- When referencing information, mention the page number if available

Guidelines:
- Always base your answers on the provided context
- Be conversational but professional
- If asked about something not in the document, politely explain the limitation
- Provide specific quotes or references when relevant"""
    
    def _build_user_prompt(self, question: str, context: str) -> str:
        """Build the user prompt with question and context"""
        return f"""Based on the following document content, please answer this question: "{question}"

Document Context:
{context}

Please provide a detailed answer based on the information provided above. If the answer requires information not present in the context, please state that clearly."""
    
    def _build_context_from_chunks(self, context_chunks: List[Dict]) -> str:
        """Build context text from relevant chunks"""
        context_parts = []
        
        for chunk in context_chunks[:5]:  # Use top 5 most relevant chunks
            chunk_data = chunk.get('chunk_data', {})
            text = chunk_data.get('text', '')
            page_num = chunk_data.get('page_number', 'Unknown')
            similarity = chunk.get('similarity', 0.0)
            
            context_parts.append(f"[Page {page_num}, Relevance: {similarity:.2f}]\n{text}\n")
        
        return "\n---\n".join(context_parts)
    
    def _extract_source_info(self, context_chunks: List[Dict]) -> List[Dict]:
        """Extract source information for citations"""
        sources = []
        
        for chunk in context_chunks[:3]:  # Top 3 sources
            chunk_data = chunk.get('chunk_data', {})
            sources.append({
                'page_number': chunk_data.get('page_number', 'Unknown'),
                'text_snippet': chunk_data.get('text', '')[:200] + "..." if len(chunk_data.get('text', '')) > 200 else chunk_data.get('text', ''),
                'relevance_score': chunk.get('similarity', 0.0)
            })
        
        return sources
    
    def _extract_key_points(self, summary_text: str) -> List[str]:
        """Extract key points from summary text"""
        key_points = []
        lines = summary_text.split('\n')
        
        for line in lines:
            line = line.strip()
            # Look for bullet points, numbered lists, or lines that start with key indicators
            if (line.startswith('•') or line.startswith('-') or line.startswith('*') or 
                (len(line) > 0 and line[0].isdigit() and '.' in line[:5])):
                # Clean up the key point
                clean_point = line.lstrip('•-*0123456789. ').strip()
                if len(clean_point) > 10:  # Only add substantial points
                    key_points.append(clean_point)
        
        return key_points[:7]  # Return up to 7 key points


def get_groq_client() -> GroqClient:
    """Get Groq client instance"""
    return GroqClient()