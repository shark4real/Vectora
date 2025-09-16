"""
PDF generation utilities for chat export functionality.
"""

from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT, TA_CENTER
from io import BytesIO
from datetime import datetime
import re


class ChatPDFGenerator:
    """Generate PDF from chat conversation"""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self.setup_custom_styles()
    
    def setup_custom_styles(self):
        """Setup custom paragraph styles"""
        # User message style (right-aligned, blue)
        self.styles.add(ParagraphStyle(
            name='UserMessage',
            parent=self.styles['Normal'],
            alignment=TA_RIGHT,
            fontSize=11,
            textColor=colors.HexColor('#0066cc'),
            spaceBefore=12,
            spaceAfter=6,
            leftIndent=inch,
            rightIndent=0.2*inch
        ))
        
        # Assistant message style (left-aligned, black)
        self.styles.add(ParagraphStyle(
            name='AssistantMessage',
            parent=self.styles['Normal'],
            alignment=TA_LEFT,
            fontSize=11,
            textColor=colors.black,
            spaceBefore=12,
            spaceAfter=6,
            leftIndent=0.2*inch,
            rightIndent=inch
        ))
        
        # Source reference style
        self.styles.add(ParagraphStyle(
            name='SourceReference',
            parent=self.styles['Normal'],
            alignment=TA_LEFT,
            fontSize=9,
            textColor=colors.HexColor('#666666'),
            spaceBefore=6,
            spaceAfter=6,
            leftIndent=0.4*inch,
            rightIndent=inch,
            borderColor=colors.HexColor('#28a745'),
            borderWidth=1,
            borderPadding=6,
            backColor=colors.HexColor('#f8f9fa')
        ))
        
        # Document info style
        self.styles.add(ParagraphStyle(
            name='DocumentInfo',
            parent=self.styles['Normal'],
            alignment=TA_CENTER,
            fontSize=10,
            textColor=colors.HexColor('#666666'),
            spaceBefore=6,
            spaceAfter=12
        ))
        
        # Timestamp style
        self.styles.add(ParagraphStyle(
            name='Timestamp',
            parent=self.styles['Normal'],
            alignment=TA_CENTER,
            fontSize=8,
            textColor=colors.HexColor('#999999'),
            spaceBefore=3,
            spaceAfter=3
        ))
    
    def clean_markdown_for_pdf(self, text):
        """Convert simple Markdown to HTML for PDF rendering"""
        # Convert bold **text** to <b>text</b>
        text = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', text)
        
        # Convert italic *text* to <i>text</i>
        text = re.sub(r'\*(.*?)\*', r'<i>\1</i>', text)  
        
        # Convert numbered lists
        text = re.sub(r'^(\d+\.\s)', r'<br/>\1', text, flags=re.MULTILINE)
        
        # Convert bullet points
        text = re.sub(r'^[\-\*]\s', r'<br/>• ', text, flags=re.MULTILINE)
        
        # Convert line breaks
        text = text.replace('\n', '<br/>')
        
        return text
    
    def generate_chat_pdf(self, conversation_data):
        """
        Generate PDF from conversation data
        Returns: BytesIO buffer containing PDF
        """
        try:
            buffer = BytesIO()
            doc = SimpleDocTemplate(
                buffer, 
                pagesize=A4,
                rightMargin=0.75*inch,
                leftMargin=0.75*inch,
                topMargin=1*inch,
                bottomMargin=1*inch
            )
            
            # Story elements to add to PDF
            story = []
            
            # Title
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=self.styles['Title'],
                fontSize=18,
                spaceAfter=30,
                alignment=TA_CENTER,
                textColor=colors.HexColor('#0066cc')
            )
            story.append(Paragraph("Smart Document Q&A Chat Export", title_style))
            
            # Document info
            doc_name = conversation_data.get('document', 'Unknown Document')
            session_id = conversation_data.get('session_id', 'Unknown Session')
            export_date = datetime.now().strftime("%B %d, %Y at %I:%M %p")
            
            story.append(Paragraph(f"<b>Document:</b> {doc_name}", self.styles['DocumentInfo']))
            story.append(Paragraph(f"<b>Session ID:</b> {session_id}", self.styles['DocumentInfo']))
            story.append(Paragraph(f"<b>Exported:</b> {export_date}", self.styles['DocumentInfo']))
            story.append(Spacer(1, 20))
            
            # Add separator line
            line_style = ParagraphStyle(
                'LineStyle',
                alignment=TA_CENTER,
                fontSize=12,
                textColor=colors.HexColor('#cccccc')
            )
            story.append(Paragraph("─" * 50, line_style))
            story.append(Spacer(1, 20))
            
            # Add conversation
            conversation = conversation_data.get('conversation', [])
            
            if not conversation:
                story.append(Paragraph("No conversation found.", self.styles['Normal']))
            else:
                for i, message in enumerate(conversation):
                    msg_type = message.get('type', 'unknown')
                    content = message.get('content', '')
                    timestamp = message.get('timestamp', '')
                    source_page = message.get('source_page')
                    
                    # Clean content for PDF
                    clean_content = self.clean_markdown_for_pdf(content)
                    
                    if msg_type == 'user':
                        # User message (right-aligned, blue background)
                        story.append(Paragraph(f"<b>You:</b><br/>{clean_content}", self.styles['UserMessage']))
                        
                    elif msg_type == 'assistant':
                        # Assistant message (left-aligned)
                        story.append(Paragraph(f"<b>Assistant:</b><br/>{clean_content}", self.styles['AssistantMessage']))
                        
                        # Add source reference if available
                        if source_page:
                            source_text = f"<i>Source: Page {source_page}</i>"
                            story.append(Paragraph(source_text, self.styles['SourceReference']))
                    
                    # Add timestamp
                    if timestamp:
                        try:
                            # Parse and format timestamp
                            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                            formatted_time = dt.strftime("%I:%M %p")
                            story.append(Paragraph(formatted_time, self.styles['Timestamp']))
                        except:
                            story.append(Paragraph(timestamp, self.styles['Timestamp']))
                    
                    # Add space between messages
                    story.append(Spacer(1, 10))
            
            # Add footer
            story.append(Spacer(1, 30))
            footer_style = ParagraphStyle(
                'Footer',
                parent=self.styles['Normal'],
                alignment=TA_CENTER,
                fontSize=8,
                textColor=colors.HexColor('#999999')
            )
            story.append(Paragraph("Generated by Smart Document Q&A Chatbot", footer_style))
            
            # Build PDF
            doc.build(story)
            
            # Get PDF data
            pdf_data = buffer.getvalue()
            buffer.close()
            
            return {
                'success': True,
                'pdf_data': pdf_data,
                'filename': f"chat-{doc_name.replace(' ', '_')}-{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f"PDF generation failed: {str(e)}"
            }
    
    def generate_summary_pdf(self, summary_data, document_name):
        """Generate PDF for document summary"""
        try:
            buffer = BytesIO()
            doc = SimpleDocTemplate(
                buffer, 
                pagesize=A4,
                rightMargin=0.75*inch,
                leftMargin=0.75*inch,
                topMargin=1*inch,
                bottomMargin=1*inch
            )
            
            story = []
            
            # Title
            title_style = ParagraphStyle(
                'SummaryTitle',
                parent=self.styles['Title'],
                fontSize=18,
                spaceAfter=30,
                alignment=TA_CENTER,
                textColor=colors.HexColor('#28a745')
            )
            story.append(Paragraph(f"Document Summary: {document_name}", title_style))
            
            # Date
            export_date = datetime.now().strftime("%B %d, %Y")
            story.append(Paragraph(f"Generated on: {export_date}", self.styles['DocumentInfo']))
            story.append(Spacer(1, 20))
            
            # Summary content
            summary_text = summary_data.get('summary', 'No summary available.')
            clean_summary = self.clean_markdown_for_pdf(summary_text)
            
            summary_style = ParagraphStyle(
                'SummaryContent',
                parent=self.styles['Normal'],
                fontSize=11,
                alignment=TA_LEFT,
                spaceAfter=20,
                leading=16
            )
            story.append(Paragraph(clean_summary, summary_style))
            
            # Key points
            key_points = summary_data.get('key_points', [])
            if key_points:
                story.append(Spacer(1, 20))
                
                key_points_title = ParagraphStyle(
                    'KeyPointsTitle',
                    parent=self.styles['Heading2'],
                    fontSize=14,
                    textColor=colors.HexColor('#0066cc'),
                    spaceAfter=12
                )
                story.append(Paragraph("Key Points:", key_points_title))
                
                for i, point in enumerate(key_points, 1):
                    clean_point = self.clean_markdown_for_pdf(point)
                    story.append(Paragraph(f"{i}. {clean_point}", self.styles['Normal']))
                    story.append(Spacer(1, 8))
            
            # Build PDF
            doc.build(story)
            
            pdf_data = buffer.getvalue()
            buffer.close()
            
            return {
                'success': True,
                'pdf_data': pdf_data,
                'filename': f"summary-{document_name.replace(' ', '_')}-{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f"Summary PDF generation failed: {str(e)}"
            }