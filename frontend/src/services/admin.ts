import api from './api'

// ===== ADMIN DASHBOARD TYPES =====

export interface AdminProcessingStats {
  cache_type: string
  cache_connected: boolean
  cache_keys: number
  memory_usage: string
  queued_jobs: number
  dlq_jobs: number
  job_tracking_dir: string
  solid_architecture: boolean
  system_status: string
  resilience_enabled: boolean
  features: {
    caching: boolean
    retry_queue: boolean
    dead_letter_queue: boolean
    batch_processing: boolean
  }
}

export interface AdminQueueStatus {
  retry_queue_count: number
  dead_letter_queue_count: number
  system_health: 'healthy' | 'attention_needed'
}

export interface AdminCacheOverview {
  connected: boolean
  keys: number
  memory_usage: string
  local_cache: {
    path: string
    size_mb: number
    file_count: number
  }
}

export interface AdminDocumentStats {
  total_documents: number
  total_chunks: number
  documents_with_tables: number
  documents_with_formulas: number
  content_type_distribution: Record<string, number>
}

export interface AdminSystemHealth {
  score: number
  status: 'healthy' | 'warning' | 'critical'
  issues: string[]
}

export interface AdminDashboardData {
  processing_stats: AdminProcessingStats
  queue_status: AdminQueueStatus
  cache_overview: AdminCacheOverview
  document_stats: AdminDocumentStats
  system_health: AdminSystemHealth
}

export interface AdminDashboardResponse {
  dashboard: AdminDashboardData
  timestamp: string
  summary: string
}

// ===== RETRY QUEUE TYPES =====

export interface RetryQueueResponse {
  message: string
  processing_stats: {
    total_failed_jobs: number
    jobs_retried: number
    jobs_permanently_failed: number
    errors: string[]
  }
}

// ===== CACHE CLEANUP TYPES =====

export interface CacheCleanupResponse {
  message: string
  cleanup_stats: {
    files_removed: number
    cutoff_days: number
  }
}

// ===== QUEUE STATUS TYPES =====

export interface QueueJob {
  job_id: string
  file_name: string
  retry_count: number
  status: string
  created_at: string
  error_message: string
}

export interface QueueStatusResponse {
  queue_overview: {
    retry_queue_count: number
    dead_letter_queue_count: number
    system_health: 'healthy' | 'attention_needed'
  }
  sample_jobs: {
    retry_queue: QueueJob[]
    dead_letter_queue: QueueJob[]
  }
  processing_stats: AdminProcessingStats
}

// ===== CACHE INFO TYPES =====

export interface CacheDetails {
  path: string
  size_bytes: number
  size_mb: number
  file_count: number
}

export interface CacheInfoResponse {
  cache_overview: {
    cache_directory: string
    total_size_bytes: number
    total_size_mb: number
    enabled: boolean
  }
  cache_details: Record<string, CacheDetails>
  processing_stats: AdminProcessingStats
}

// ===== ADMIN API FUNCTIONS =====

export const adminAPI = {
  /**
   * Get consolidated admin dashboard data
   * This is the main endpoint for loading the admin interface
   */
  async getDashboard(): Promise<AdminDashboardResponse> {
    const response = await api.get('/documents/admin/dashboard')
    return response.data
  },

  /**
   * Process all jobs in the retry queue
   * Useful for recovering from batch processing failures
   */
  async processRetryQueue(): Promise<RetryQueueResponse> {
    const response = await api.post('/documents/admin/retry-queue')
    return response.data
  },

  /**
   * Clean up old cache files to free disk space
   * @param days - Remove cache files older than this many days (default: 7)
   */
  async cleanupCache(days: number = 7): Promise<CacheCleanupResponse> {
    const response = await api.post('/documents/admin/cleanup-cache', null, {
      params: { days }
    })
    return response.data
  },

  /**
   * Get detailed status of processing queues and failed jobs
   * Provides sample job information for debugging
   */
  async getQueueStatus(): Promise<QueueStatusResponse> {
    const response = await api.get('/documents/admin/queue-status')
    return response.data
  },

  /**
   * Get detailed information about the resilience cache system
   * Includes cache directory structure and sizes
   */
  async getCacheInfo(): Promise<CacheInfoResponse> {
    const response = await api.get('/documents/admin/cache-info')
    return response.data
  }
}

export default adminAPI
