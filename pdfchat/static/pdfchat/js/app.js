// Smart Document Q&A Chatbot JavaScript

class PDFChatApp {
    constructor() {
        this.currentDocumentId = null;
        this.isUploading = false;
        this.isChatting = false;
        
        this.initializeElements();
        this.bindEvents();
        this.loadingModal = new bootstrap.Modal(document.getElementById('loadingModal'));
    }
    
    initializeElements() {
        // Upload elements
        this.pdfFileInput = document.getElementById('pdf-file');
        this.uploadBtn = document.getElementById('upload-btn');
        this.uploadSection = document.getElementById('upload-section');
        this.uploadProgress = document.getElementById('upload-progress');
        this.docInfo = document.getElementById('doc-info');
        this.uploadNewBtn = document.getElementById('upload-new-btn');
        
        // Document info elements
        this.docFilename = document.getElementById('doc-filename');
        this.docPages = document.getElementById('doc-pages');
        this.docChunks = document.getElementById('doc-chunks');
        
        // Chat elements
        this.chatMessages = document.getElementById('chat-messages');
        this.chatPlaceholder = document.getElementById('chat-placeholder');
        this.chatInputSection = document.getElementById('chat-input-section');
        this.chatInput = document.getElementById('chat-input');
        this.sendBtn = document.getElementById('send-btn');
        this.exportSection = document.getElementById('export-section');
        
        // Summary elements
        this.summarizeBtn = document.getElementById('summarize-btn');
        this.summarySection = document.getElementById('summary-section');
        this.summaryContent = document.getElementById('summary-content');
        
        // Other elements
        this.exportBtn = document.getElementById('export-btn');
        this.cleanupBtn = document.getElementById('cleanup-btn');
        this.loadingText = document.getElementById('loading-text');
    }
    
    bindEvents() {
        // File upload events
        this.pdfFileInput.addEventListener('change', () => this.handleFileSelect());
        this.uploadBtn.addEventListener('click', () => this.uploadPDF());
        this.uploadNewBtn.addEventListener('click', () => this.resetUpload());
        
        // Chat events
        this.sendBtn.addEventListener('click', () => this.sendMessage());
        this.chatInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });
        
        // Other events
        this.summarizeBtn.addEventListener('click', () => this.summarizeDocument());
        this.exportBtn.addEventListener('click', () => this.exportConversation());
        this.cleanupBtn.addEventListener('click', () => this.cleanup());
        
        // Drag and drop (optional enhancement)
        this.setupDragAndDrop();
        
        // Page unload cleanup
        window.addEventListener('beforeunload', () => this.cleanup());
    }
    
    setupDragAndDrop() {
        const uploadSection = this.uploadSection;
        
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
            uploadSection.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
            });
        });
        
        ['dragenter', 'dragover'].forEach(eventName => {
            uploadSection.addEventListener(eventName, () => {
                uploadSection.classList.add('dragover');
            });
        });
        
        ['dragleave', 'drop'].forEach(eventName => {
            uploadSection.addEventListener(eventName, () => {
                uploadSection.classList.remove('dragover');
            });
        });
        
        uploadSection.addEventListener('drop', (e) => {
            const files = e.dataTransfer.files;
            if (files.length > 0 && files[0].type === 'application/pdf') {
                this.pdfFileInput.files = files;
                this.handleFileSelect();
            }
        });
    }
    
    handleFileSelect() {
        const file = this.pdfFileInput.files[0];
        if (file) {
            if (file.type !== 'application/pdf') {
                this.showError('Please select a PDF file.');
                return;
            }
            if (file.size > 100 * 1024 * 1024) {
                this.showError('File size must be less than 100MB.');
                return;
            }
            this.uploadBtn.disabled = false;
        } else {
            this.uploadBtn.disabled = true;
        }
    }
    
    async uploadPDF() {
        if (this.isUploading) return;
        
        const file = this.pdfFileInput.files[0];
        if (!file) {
            this.showError('Please select a PDF file.');
            return;
        }
        
        this.isUploading = true;
        this.showUploadProgress();
        
        const formData = new FormData();
        formData.append('pdf_file', file);
        
        try {
            const response = await fetch('/upload/', {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.currentDocumentId = result.document_id;
                this.showDocumentInfo(result);
                this.enableChat();
                this.showSuccess('PDF uploaded and processed successfully!');
            } else {
                this.showError(result.error || 'Upload failed');
                this.resetUpload();
            }
        } catch (error) {
            this.showError('Network error: ' + error.message);
            this.resetUpload();
        } finally {
            this.isUploading = false;
            this.hideUploadProgress();
        }
    }
    
    showUploadProgress() {
        this.uploadSection.style.display = 'none';
        this.uploadProgress.style.display = 'block';
    }
    
    hideUploadProgress() {
        this.uploadProgress.style.display = 'none';
    }
    
    showDocumentInfo(result) {
        this.docFilename.textContent = result.filename;
        this.docPages.textContent = result.total_pages;
        this.docChunks.textContent = result.chunk_count;
        
        this.docInfo.style.display = 'block';
        this.cleanupBtn.style.display = 'inline-block';
    }
    
    enableChat() {
        this.chatPlaceholder.style.display = 'none';
        this.chatInputSection.style.display = 'flex';
        this.exportSection.style.display = 'block';
        this.chatInput.disabled = false;
        this.sendBtn.disabled = false;
        this.chatInput.focus();
    }
    
    async sendMessage() {
        if (this.isChatting) return;
        
        const question = this.chatInput.value.trim();
        if (!question) return;
        
        if (!this.currentDocumentId) {
            this.showError('Please upload a PDF first.');
            return;
        }
        
        this.isChatting = true;
        this.chatInput.disabled = true;
        this.sendBtn.disabled = true;
        
        // Add user message to chat
        this.addMessageToChat('user', question);
        this.chatInput.value = '';
        
        // Show typing indicator
        const typingId = this.addTypingIndicator();
        
        try {
            const response = await fetch('/chat/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    question: question,
                    document_id: this.currentDocumentId
                })
            });
            
            const result = await response.json();
            
            // Remove typing indicator
            this.removeTypingIndicator(typingId);
            
            if (result.success) {
                this.addMessageToChat('assistant', result.answer, result.sources);
            } else {
                this.addMessageToChat('system', 'Error: ' + (result.error || 'Failed to get response'));
            }
        } catch (error) {
            this.removeTypingIndicator(typingId);
            this.addMessageToChat('system', 'Network error: ' + error.message);
        } finally {
            this.isChatting = false;
            this.chatInput.disabled = false;
            this.sendBtn.disabled = false;
            this.chatInput.focus();
        }
    }
    
    addMessageToChat(type, content, sources = null) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `chat-message ${type}`;
        
        const bubbleDiv = document.createElement('div');
        bubbleDiv.className = `message-bubble ${type}`;
        
        // Add message content
        const contentDiv = document.createElement('div');
        if (type === 'assistant' && typeof marked !== 'undefined') {
            // Render Markdown for assistant responses
            contentDiv.innerHTML = marked.parse(content);
        } else {
            // Use plain text for user messages and when Markdown is not available
            contentDiv.textContent = content;
        }
        bubbleDiv.appendChild(contentDiv);
        
        // Add timestamp
        const timeDiv = document.createElement('div');
        timeDiv.className = 'message-time';
        timeDiv.textContent = new Date().toLocaleTimeString();
        bubbleDiv.appendChild(timeDiv);
        
        // Add sources for assistant messages
        if (type === 'assistant' && sources && sources.length > 0) {
            const sourcesDiv = document.createElement('div');
            sourcesDiv.className = 'message-sources';
            sourcesDiv.innerHTML = '<strong>Sources:</strong>';
            
            sources.forEach(source => {
                const sourceItem = document.createElement('div');
                sourceItem.className = 'source-item';
                
                const confidenceClass = this.getConfidenceClass(source.relevance_score);
                sourceItem.innerHTML = `
                    <span class="source-page">Page ${source.page_number}</span>
                    <span class="confidence-score ${confidenceClass}">${(source.relevance_score * 100).toFixed(0)}%</span>
                    <div class="source-reference">"${source.text_snippet}"</div>
                `;
                sourcesDiv.appendChild(sourceItem);
            });
            
            bubbleDiv.appendChild(sourcesDiv);
        }
        
        messageDiv.appendChild(bubbleDiv);
        this.chatMessages.appendChild(messageDiv);
        
        // Scroll to bottom
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }
    
    getConfidenceClass(score) {
        if (score >= 0.7) return 'high';
        if (score >= 0.5) return 'medium';
        return 'low';
    }
    
    addTypingIndicator() {
        const typingId = 'typing-' + Date.now();
        const messageDiv = document.createElement('div');
        messageDiv.className = 'chat-message assistant';
        messageDiv.id = typingId;
        
        const bubbleDiv = document.createElement('div');
        bubbleDiv.className = 'message-bubble assistant';
        bubbleDiv.innerHTML = '<div class="loading-dots">Thinking...</div>';
        
        messageDiv.appendChild(bubbleDiv);
        this.chatMessages.appendChild(messageDiv);
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
        
        return typingId;
    }
    
    removeTypingIndicator(typingId) {
        const element = document.getElementById(typingId);
        if (element) {
            element.remove();
        }
    }
    
    async summarizeDocument() {
        if (!this.currentDocumentId) {
            this.showError('Please upload a PDF first.');
            return;
        }
        
        this.loadingText.textContent = 'Generating summary...';
        this.loadingModal.show();
        
        try {
            const response = await fetch('/summarize/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    document_id: this.currentDocumentId
                })
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.showSummary(result.summary, result.key_points, result.cached);
            } else {
                this.showError(result.error || 'Failed to generate summary');
            }
        } catch (error) {
            this.showError('Network error: ' + error.message);
        } finally {
            this.loadingModal.hide();
        }
    }
    
    showSummary(summary, keyPoints, cached) {
        let content = '';
        
        if (cached) {
            content += '<div class="alert alert-info"><i class="fas fa-info-circle me-2"></i>Cached summary</div>';
        }
        
        // Render Markdown for summary if available
        const summaryHtml = typeof marked !== 'undefined' ? marked.parse(summary) : summary.replace(/\n/g, '<br>');
        content += `<div class="summary-text">${summaryHtml}</div>`;
        
        if (keyPoints && keyPoints.length > 0) {
            content += '<div class="key-points"><h6 class="mt-3 mb-2">Key Points:</h6>';
            keyPoints.forEach(point => {
                content += `<div class="key-point">${point}</div>`;
            });
            content += '</div>';
        }
        
        this.summaryContent.innerHTML = content;
        this.summarySection.style.display = 'block';
        
        // Scroll to summary
        this.summarySection.scrollIntoView({ behavior: 'smooth' });
    }
    
    async exportConversation() {
        try {
            const response = await fetch('/export/');
            
            // Check if response is successful
            if (response.ok) {
                // Check content type to determine if it's PDF or JSON error
                const contentType = response.headers.get('content-type');
                
                if (contentType && contentType.includes('application/pdf')) {
                    // Handle PDF download
                    const blob = await response.blob();
                    
                    // Extract filename from Content-Disposition header
                    const contentDisposition = response.headers.get('content-disposition');
                    let filename = 'chat-export.pdf';
                    
                    if (contentDisposition) {
                        const filenameMatch = contentDisposition.match(/filename="([^"]+)"/);
                        if (filenameMatch) {
                            filename = filenameMatch[1];
                        }
                    }
                    
                    // Create download link
                    const link = document.createElement('a');
                    link.href = URL.createObjectURL(blob);
                    link.download = filename;
                    document.body.appendChild(link);
                    link.click();
                    document.body.removeChild(link);
                    
                    // Clean up object URL
                    URL.revokeObjectURL(link.href);
                    
                    this.showSuccess('Chat exported as PDF successfully!');
                } else {
                    // Handle JSON error response
                    const result = await response.json();
                    this.showError(result.error || 'Export failed');
                }
            } else {
                // Handle HTTP error
                try {
                    const result = await response.json();
                    this.showError(result.error || 'Export failed');
                } catch {
                    this.showError(`Export failed with status: ${response.status}`);
                }
            }
        } catch (error) {
            this.showError('Export error: ' + error.message);
        }
    }
    
    resetUpload() {
        this.uploadSection.style.display = 'block';
        this.docInfo.style.display = 'none';
        this.summarySection.style.display = 'none';
        this.pdfFileInput.value = '';
        this.uploadBtn.disabled = true;
        this.currentDocumentId = null;
        
        // Reset chat
        this.chatMessages.innerHTML = '<div class="text-center text-muted py-5" id="chat-placeholder"><i class="fas fa-upload fa-3x mb-3"></i><h6>Upload a PDF to start chatting!</h6><p>Once you upload a document, you can ask questions about its content.</p></div>';
        this.chatPlaceholder = document.getElementById('chat-placeholder');
        this.chatInputSection.style.display = 'none';
        this.exportSection.style.display = 'none';
        this.cleanupBtn.style.display = 'none';
    }
    
    async cleanup() {
        if (!this.currentDocumentId) return;
        
        try {
            await fetch('/cleanup/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });
        } catch (error) {
            console.error('Cleanup error:', error);
        }
        
        this.resetUpload();
    }
    
    showError(message) {
        this.showToast(message, 'error');
    }
    
    showSuccess(message) {
        this.showToast(message, 'success');
    }
    
    showToast(message, type) {
        const toastContainer = this.getOrCreateToastContainer();
        
        const toast = document.createElement('div');
        toast.className = `toast align-items-center text-white bg-${type === 'error' ? 'danger' : 'success'} border-0`;
        toast.setAttribute('role', 'alert');
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body">
                    <i class="fas fa-${type === 'error' ? 'exclamation-circle' : 'check-circle'} me-2"></i>
                    ${message}
                </div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        `;
        
        toastContainer.appendChild(toast);
        
        const bsToast = new bootstrap.Toast(toast);
        bsToast.show();
        
        // Remove from DOM after hide
        toast.addEventListener('hidden.bs.toast', () => {
            toast.remove();
        });
    }
    
    getOrCreateToastContainer() {
        let container = document.getElementById('toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'toast-container';
            container.className = 'toast-container position-fixed top-0 end-0 p-3';
            container.style.zIndex = '1050';
            document.body.appendChild(container);
        }
        return container;
    }
}

// Initialize the app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new PDFChatApp();
});