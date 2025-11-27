import axios from 'axios'

// Dynamic API URL detection: localhost development vs production
const getBaseURL = () => {
  // Local development: connect directly to backend
  if (typeof window !== 'undefined' && 
      (window.location.hostname === 'localhost' || 
       window.location.hostname === '127.0.0.1')) {
    return 'http://localhost:8080/api/v1'
  }
  // Production: use nginx proxy
  return '/api/v1'
}

// Separate base URL for V2 (only chat POST/streaming for now)
const getV2BaseURL = () => {
  // Local development: connect directly to backend
  if (typeof window !== 'undefined' && 
      (window.location.hostname === 'localhost' || 
       window.location.hostname === '127.0.0.1')) {
    return 'http://localhost:8080/api/v2'
  }
  // Production: use nginx proxy
  return '/api/v2'
}

// Create axios instance with base configuration
const api = axios.create({
  baseURL: getBaseURL(),
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

const apiV2 = axios.create({
  baseURL: getV2BaseURL(),
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Types for API communication
export interface ChatMessage {
  id?: string; // UUID from database (when loading existing messages)
  role: "system" | "user" | "assistant";
  content: string;
}

// Extended message type with sources for frontend usage
export interface ChatMessageWithSources extends ChatMessage {
  sources?: DocumentSource[]
}

export interface ChatRequest {
  messages: ChatMessage[]
  persona: 'elev' | 'profesor' | 'parinte'
}

export interface DocumentSearchResult {
  content: string;
  metadata: Record<string, unknown>;
  score: number;
}

export interface DocumentUploadResponse {
  message: string
  job_id?: string
  status?: string
  total_files?: number
  tracking_url?: string
  processing_mode?: string
  note?: string
}

export interface DocumentListResponse {
  documents: Array<{
    id: string;
    filename: string;
    metadata: Record<string, unknown>;
  }>;
}

export interface JobProgress {
  total_files: number
  processed_files: number
  percentage: number
  current_file: string
}

export interface JobResult {
  filename: string
  chunks_created: number
  processing_time: number
  content_types: string[]
  has_tables: boolean
  has_formulas: boolean
  total_pages: number
  cache_used: boolean
}

export interface JobError {
  filename: string
  error: string
  error_type?: 'duplicate' | 'critical'
}

export interface JobStatus {
  job_id: string
  status: 'processing' | 'completed' | 'failed'
  progress: JobProgress
  started_at: string
  completed_at?: string
  results: {
    successful: number
    failed: number
  }
  completed_results?: {
    processed_files: JobResult[]
    failed_files: JobError[]
    summary: {
      total_successful: number
      total_failed: number
      total_chunks_created: number
      total_processing_time: number
    }
  }
  error?: string
  error_type?: 'critical' | 'unknown' | 'duplicate'
  warning?: string
  warning_type?: 'duplicates_only' | 'partial_duplicates' | 'info'
}

export interface JobSummary {
  job_id: string
  status: 'processing' | 'completed' | 'failed'
  progress_percentage: number
  total_files: number
  processed_files: number
  successful_files: number
  failed_files: number
  started_at: string
  completed_at?: string
  current_file: string
}

// Feedback types
export type FeedbackType = 'thumbs_up' | 'thumbs_down' | 'report_issue'
export type IssueCategory = 'accuracy' | 'bug' | 'inappropriate' | 'other'

export interface FeedbackSubmissionRequest {
  message_id: string
  feedback_type: FeedbackType
  rating?: number // 1-5 for positive feedback
  issue_category?: IssueCategory // required for negative feedback
  comment?: string
}

export interface FeedbackResponse {
  id: string
  message_id: string
  feedback_type: FeedbackType
  rating?: number
  issue_category?: IssueCategory
  comment?: string
  created_at: string
  updated_at: string
}

export interface FeedbackWithMessageDetails extends FeedbackResponse {
  message_content: string
  message_role: string
  session_id: string
}

export interface AdminFeedbackListItem extends FeedbackResponse {
  message_content: string;
  message_role: string;
  session_id: string;
}

export interface AdminFeedbackListResponse {
  items: AdminFeedbackListItem[];
  total: number;
  limit: number;
  offset: number;
  has_more: boolean;
}

export interface FeedbackStatistics {
  total_feedback: number;
  thumbs_up: number;
  thumbs_down: number;
  report_issue: number;
  average_rating?: number;
  issue_categories: Record<string, number>;
  recent_feedback_count: number;
}

export interface JobsListResponse {
  jobs: JobSummary[]
  summary: {
    total_jobs: number
    status_counts: Record<string, number>
  }
}

export interface ChatSession {
  session_id: string
  title: string
  persona: 'elev' | 'profesor' | 'parinte'
  created_at: string
  updated_at: string
  message_count: number
}

export interface ChatSessionWithMessages extends ChatSession {
  messages: ChatMessage[]
}

export interface ChatHistoryResponse {
  sessions: ChatSession[]
}

// Interface for document source references
export interface DocumentSource {
  title?: string
  page?: number
  source?: string
  filename?: string
  content?: string
  score?: number
  [key: string]: unknown // Allow additional metadata
}

// Interface for content filtering metadata
export interface ContentFilterInfo {
  filtered?: boolean
  reason?: string
  severity?: string
  [key: string]: unknown // Allow additional filter properties
}

// Chat API
// Streamed chat event payload with properly typed sources and content filter
export interface ChatStreamData {
  text?: string;
  done?: boolean;
  message_id?: string;
  sources?: DocumentSource[];
  moderation?: boolean;
  content_filter?: ContentFilterInfo;
  [key: string]: unknown;
}

export const chatAPI = {
  // Stream chat messages using Server-Sent Events
  async streamChat(
    request: ChatRequest,
  onMessage: (data: ChatStreamData) => void,
  onError: (error: unknown) => void,
    onComplete: () => void,
    sessionId?: string,
    signal?: AbortSignal
  ): Promise<void> {
    const params = new URLSearchParams()

    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      'Accept': 'text/event-stream',
    }

    if (sessionId) {
      headers['X-Session-ID'] = sessionId
    }

    try {
  // Use V2 endpoint for chat streaming while other chat endpoints remain on V1
  const url = `${getV2BaseURL()}/chat?${params}`

      const fetchResponse = await fetch(url, {
        method: 'POST',
        headers,
        body: JSON.stringify(request),
        signal: signal
      })

      if (!fetchResponse.ok) {
        const errorText = await fetchResponse.text()
        throw new Error(`HTTP error! status: ${fetchResponse.status}, message: ${errorText}`)
      }

      const reader = fetchResponse.body?.getReader()
      if (!reader) {
        throw new Error('ReadableStream not supported')
      }

      const decoder = new TextDecoder()
      let buffer = ''

      try {
        while (true) {
          const {done, value} = await reader.read()
          if (done) break

          buffer += decoder.decode(value, {stream: true})
          const lines = buffer.split('\n')

          // Keep the last incomplete line in buffer
          buffer = lines.pop() || ''

          for (const line of lines) {
            if (line.startsWith('data: ')) {
              try {
                const jsonStr = line.slice(6).trim()
                if (jsonStr) {
                  const data = JSON.parse(jsonStr)
                  onMessage(data)

                  if (data.done) {
                    onComplete()
                    return
                  }
                }
              } catch (e) {
                console.warn('Failed to parse SSE data:', line, e)
              }
            }
          }
        }

        onComplete()
      } catch (error) {
        console.error('Stream reading error:', error)
        onError(error)
      } finally {
        reader.releaseLock()
      }
    } catch (error) {
      console.error('Chat API error:', error)
      onError(error)
    }
  },


  // Get chat sessions
  async getChatSessions(): Promise<ChatHistoryResponse> {
    const response = await apiV2.get('/chat/sessions')
    return response.data
  },

  // Get messages for a specific session
  async getSessionMessages(sessionId: string): Promise<ChatSessionWithMessages> {
    const response = await apiV2.get(`/chat/sessions/${sessionId}`)
    return response.data
  },

  // Update session title
  async updateSessionTitle(sessionId: string, title: string) {
    const response = await apiV2.put(`/chat/sessions/${sessionId}/title`, {
      title,
    });
    return response.data
  },

  // Delete session
  async deleteSession(sessionId: string) {
    const response = await apiV2.delete(`/chat/sessions/${sessionId}`);
    return response.data
  },
}

// Documents API
export const documentsAPI = {
  // Upload a single document (sent as array to unified endpoint)
  async uploadDocument(file: File, enableTranslation: boolean = false): Promise<DocumentUploadResponse> {
    const formData = new FormData()
    formData.append('files', file)

    if (enableTranslation) {
      formData.append('enable_translation', 'true')
    }

    const response = await api.post('/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  // Upload multiple documents (using same unified endpoint)
  async uploadDocuments(files: File[], enableTranslation: boolean = false) {
    const formData = new FormData()
    files.forEach((file) => {
      formData.append('files', file)
    })
    
    if (enableTranslation) {
      formData.append('enable_translation', 'true')
    }
    
    const response = await api.post('/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  // Search documents
  async searchDocuments(query: string, limit: number = 5) {
    const response = await api.get('/documents/search', {
      params: {query, limit},
    })
    return response.data
  },

  // List all documents
  async listDocuments(): Promise<DocumentListResponse> {
    const response = await api.get('/documents/list')
    return response.data
  },

  // Download original version of document
  async downloadOriginalDocument(documentName: string): Promise<Blob> {
    const response = await api.get(`/documents/download/${encodeURIComponent(documentName)}?version=original`, {
      responseType: 'blob',
    })
    return response.data
  },

  // Download translated version of document  
  async downloadTranslatedDocument(documentName: string): Promise<Blob> {
    const response = await api.get(`/documents/download/${encodeURIComponent(documentName)}?version=translated`, {
      responseType: 'blob',
    })
    return response.data
  },

  // Check which versions of document are available
  async getDocumentVersions(documentName: string): Promise<{
    document_name: string
    versions: {
      original: { available: boolean; size?: number; last_modified?: string; download_url?: string }
      translated: { available: boolean; size?: number; last_modified?: string; download_url?: string }
    }
  }> {
    const response = await api.get(`/documents/${encodeURIComponent(documentName)}/versions`)
    return response.data
  },

  // Delete a document
  async deleteDocument(documentName: string): Promise<{ message: string }> {
    const response = await api.delete(`/documents/${encodeURIComponent(documentName)}`)
    return response.data
  },

  // Job monitoring endpoints
  async getUploadJobs(): Promise<JobsListResponse> {
    const response = await api.get('/documents/upload/jobs')
    return response.data
  },

  async getJobStatus(jobId: string): Promise<JobStatus> {
    const response = await api.get(`/documents/upload/status/${jobId}`)
    return response.data
  },

  async cleanupJob(jobId: string) {
    const response = await api.delete(`/documents/upload/job/${jobId}`)
    return response.data
  },
}

// Feedback API
export const feedbackAPI = {
  // Submit feedback for a message
  async submitFeedback(request: FeedbackSubmissionRequest): Promise<FeedbackResponse> {
    const response = await api.post('/feedback', request)
    return response.data
  },

  // Get specific feedback by ID
  async getFeedback(feedbackId: string): Promise<FeedbackResponse> {
    const response = await api.get(`/feedback/${feedbackId}`)
    return response.data
  },

  // Get all feedback for a specific message
  async getMessageFeedback(messageId: string): Promise<FeedbackResponse[]> {
    const response = await api.get(`/messages/${messageId}/feedback`)
    return response.data
  },

  // Get all feedback for a session
  async getSessionFeedback(sessionId: string): Promise<FeedbackResponse[]> {
    const response = await api.get(`/sessions/${sessionId}/feedback`)
    return response.data
  },

  // Admin: Get feedback with message details
  async getFeedbackWithDetails(feedbackId: string): Promise<FeedbackWithMessageDetails> {
    const response = await api.get(`/admin/feedback/${feedbackId}/details`)
    return response.data
  },

  // Admin: Get paginated list of all feedback
  async getAdminFeedbackList(params: {
    limit?: number
    offset?: number
    feedback_type?: string
    issue_category?: string
    date_from?: string
    date_to?: string
    rating_min?: number
    rating_max?: number
    sort_by?: string
    sort_order?: string
  } = {}): Promise<AdminFeedbackListResponse> {
    const response = await api.get('/admin/feedback', { params })
    return response.data
  },

  // Admin: Get feedback statistics
  async getFeedbackStatistics(params: {
    date_from?: string
    date_to?: string
  } = {}): Promise<FeedbackStatistics> {
    const response = await api.get('/admin/feedback/statistics', { params })
    return response.data
  }
}

export default api
