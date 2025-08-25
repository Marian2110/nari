<template>
  <div class="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
    <div class="flex justify-between items-center mb-6">
      <h3 class="text-lg font-semibold text-gray-900">
        Job Monitoring
      </h3>
      <div class="flex gap-2">
        <button
            @click="refreshJobs"
            :disabled="isRefreshing"
            class="px-3 py-2 bg-blue-500 text-white rounded-md text-sm hover:bg-blue-600 disabled:opacity-50 transition-colors"
        >
          <span v-if="isRefreshing">🔄</span>
          <span v-else>Refresh</span>
        </button>
        <button
            @click="cleanupCompletedJobs"
            :disabled="isCleaningUp || completedJobs.length === 0"
            class="px-3 py-2 bg-red-500 text-white rounded-md text-sm hover:bg-red-600 disabled:opacity-50 transition-colors"
            title="Clean up all completed/failed jobs"
        >
          Cleanup ({{ completedJobs.length }})
        </button>
      </div>
    </div>

    <!-- Summary Stats -->
    <div v-if="jobsData" class="grid grid-cols-4 gap-4 mb-6">
      <div class="bg-blue-50 p-4 rounded-lg">
        <div class="text-2xl font-bold text-blue-600">{{ jobsData.summary.total_jobs }}</div>
        <div class="text-sm text-blue-800">Total Jobs</div>
      </div>
      <div class="bg-yellow-50 p-4 rounded-lg">
        <div class="text-2xl font-bold text-yellow-600">{{ jobsData.summary.status_counts.processing || 0 }}</div>
        <div class="text-sm text-yellow-800">Processing</div>
      </div>
      <div class="bg-green-50 p-4 rounded-lg">
        <div class="text-2xl font-bold text-green-600">{{ jobsData.summary.status_counts.completed || 0 }}</div>
        <div class="text-sm text-green-800">Completed</div>
      </div>
      <div class="bg-red-50 p-4 rounded-lg">
        <div class="text-2xl font-bold text-red-600">{{ jobsData.summary.status_counts.failed || 0 }}</div>
        <div class="text-sm text-red-800">Failed</div>
      </div>
    </div>

    <!-- Jobs List -->
    <div v-if="isLoading" class="text-center py-8">
      <div class="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500 mx-auto"></div>
      <p class="mt-2 text-gray-600">Loading jobs...</p>
    </div>

    <div v-else-if="error" class="text-center py-8">
      <p class="text-red-600">{{ error }}</p>
      <button @click="refreshJobs" class="mt-2 px-4 py-2 bg-blue-500 text-white rounded-md hover:bg-blue-600">
        Retry
      </button>
    </div>

    <div v-else-if="!jobsData || jobsData.jobs.length === 0" class="text-center py-8">
      <p class="text-gray-500">📭 No background jobs found</p>
    </div>

    <div v-else class="space-y-4">
      <div
          v-for="job in jobsData.jobs"
          :key="job.job_id"
          class="border border-gray-200 rounded-lg p-4 hover:shadow-sm transition-shadow"
          :class="getJobStatusColor(job.status)"
      >
        <div class="flex justify-between items-start mb-3">
          <div class="flex-1">
            <div class="flex items-center gap-2 mb-1">
              <!-- Show job ID when completed/failed, current file when processing -->
              <span class="text-sm font-medium text-gray-900">
                {{ job.status === 'processing' ? (job.current_file || 'Processing...') : job.job_id }}
              </span>
              <span
                  class="px-2 py-1 rounded-full text-xs font-medium"
                  :class="getStatusBadgeColor(job.status)"
              >
                {{ getStatusIcon(job.status) }} {{ job.status.toUpperCase() }}
              </span>
            </div>
            <div class="text-sm text-gray-600">
              Started: {{ formatDate(job.started_at) }}
              <span v-if="job.completed_at">• Completed: {{ formatDate(job.completed_at) }}</span>
            </div>
          </div>
          <div class="flex gap-2">
            <button
                @click="showJobDetails(job.job_id)"
                class="px-3 py-1 bg-gray-100 text-gray-700 rounded text-sm hover:bg-gray-200"
            >
              Details
            </button>
            <button
                v-if="job.status !== 'processing'"
                @click="cleanupJob(job.job_id)"
                class="px-3 py-1 bg-red-100 text-red-700 rounded text-sm hover:bg-red-200"
            >
              Clean
            </button>
          </div>
        </div>

        <!-- Progress Bar (only for processing jobs) -->
        <div v-if="job.status === 'processing'" class="mb-3">
          <div class="w-full bg-gray-200 rounded-full h-2">
            <div
                class="h-2 rounded-full transition-all duration-300"
                :class="getProgressBarColor(job.status)"
                :style="{ width: job.progress_percentage + '%' }"
            ></div>
          </div>
        </div>
      </div>
    </div>

    <!-- Job Details Modal -->
    <div
        v-if="selectedJobDetails"
        class="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4"
        @click.self="closeJobDetails"
    >
      <div class="bg-white rounded-lg p-6 w-full max-w-4xl max-h-[90vh] overflow-y-auto">
        <div class="flex justify-between items-center mb-4">
          <h4 class="text-lg font-semibold">Job Details: {{ selectedJobDetails.job_id }}</h4>
          <button
              @click="closeJobDetails"
              class="text-gray-500 hover:text-gray-700 text-xl"
          >
            ✕
          </button>
        </div>

        <div class="grid grid-cols-2 gap-6 mb-6">
          <div class="space-y-2">
            <div><strong>Status:</strong>
              <span
                  class="px-2 py-1 rounded-full text-xs font-medium ml-2"
                  :class="getStatusBadgeColor(selectedJobDetails.status)"
              >
                {{ getStatusIcon(selectedJobDetails.status) }} {{ selectedJobDetails.status.toUpperCase() }}
              </span>
            </div>
            <div><strong>Progress:</strong> {{ selectedJobDetails.progress.percentage }}%</div>
            <div><strong>Files:</strong> {{
                selectedJobDetails.progress.processed_files
              }}/{{ selectedJobDetails.progress.total_files }}
            </div>
            <div><strong>Started:</strong> {{ formatDate(selectedJobDetails.started_at) }}</div>
            <div v-if="selectedJobDetails.completed_at">
              <strong>Completed:</strong> {{ formatDate(selectedJobDetails.completed_at) }}
            </div>
          </div>
          <div class="space-y-2">
            <div><strong>Successful:</strong> {{ selectedJobDetails.results.successful }}</div>
            <div><strong>Failed:</strong> {{ selectedJobDetails.results.failed }}</div>
            <div v-if="selectedJobDetails.progress.current_file">
              <strong>Current File:</strong> {{ selectedJobDetails.progress.current_file }}
            </div>
            <div v-if="selectedJobDetails.error">
              <strong class="text-red-600">Error:</strong> {{ selectedJobDetails.error }}
            </div>
          </div>
        </div>

        <!-- Completed Results -->
        <div v-if="selectedJobDetails.completed_results" class="space-y-6">
          <div v-if="selectedJobDetails.completed_results.summary" class="bg-gray-50 p-4 rounded-lg">
            <h5 class="font-semibold mb-2">📈 Summary</h5>
            <div class="grid grid-cols-4 gap-4 text-sm">
              <div><strong>Total Successful:</strong> {{
                  selectedJobDetails.completed_results.summary.total_successful
                }}
              </div>
              <div><strong>Total Failed:</strong> {{ selectedJobDetails.completed_results.summary.total_failed }}</div>
              <div><strong>Total Chunks:</strong> {{
                  selectedJobDetails.completed_results.summary.total_chunks_created
                }}
              </div>
              <div><strong>Total Time:</strong>
                {{ calculateJobDuration(selectedJobDetails.started_at, selectedJobDetails.completed_at) }}
              </div>
            </div>
          </div>

          <!-- Processed Files -->
          <div v-if="selectedJobDetails.completed_results.processed_files?.length > 0">
            <h5 class="font-semibold mb-2">Processed Files</h5>
            <div class="space-y-2 max-h-60 overflow-y-auto">
              <div
                  v-for="file in selectedJobDetails.completed_results.processed_files"
                  :key="file.filename"
                  class="bg-green-50 border border-green-200 rounded p-3 text-sm"
              >
                <div class="font-medium text-green-800">{{ file.filename }}</div>
                <div class="grid grid-cols-3 gap-4 mt-2 text-green-700">
                  <div><strong>Chunks:</strong> {{ file.chunks_created }}</div>
                  <div><strong>Pages:</strong> {{ file.total_pages }}</div>
                </div>
                <div class="mt-1 text-green-600">
                  <strong>Content:</strong> {{ file.content_types.join(', ') }}
                  <span v-if="file.has_tables"> | Tables</span>
                  <span v-if="file.has_formulas"> | Formulas</span>
                  <span v-if="file.cache_used"> | Cached</span>
                </div>
              </div>
            </div>
          </div>

          <!-- Failed Files -->
          <div v-if="selectedJobDetails.completed_results.failed_files?.length > 0">
            <h5 class="font-semibold mb-2 text-red-600">Failed Files</h5>
            <div class="space-y-2 max-h-40 overflow-y-auto">
              <div
                  v-for="file in selectedJobDetails.completed_results.failed_files"
                  :key="file.filename"
                  class="bg-red-50 border border-red-200 rounded p-3 text-sm"
              >
                <div class="font-medium text-red-800">{{ file.filename }}</div>
                <div class="mt-1 text-red-700"><strong>Error:</strong> {{ file.error }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
// Import computed from Vue
import {computed, onMounted, onUnmounted, ref} from 'vue'
import {documentsAPI, type JobsListResponse, type JobStatus} from '../services/api'

// State
const jobsData = ref<JobsListResponse | null>(null)
const selectedJobDetails = ref<JobStatus | null>(null)
const isLoading = ref(false)
const isRefreshing = ref(false)
const isCleaningUp = ref(false)
const error = ref('')

// Auto-refresh interval
let refreshInterval: number | null = null

// Computed
const completedJobs = computed(() => {
  if (!jobsData.value) return []
  return jobsData.value.jobs.filter(job => job.status === 'completed' || job.status === 'failed')
})

// Methods
const refreshJobs = async () => {
  if (isRefreshing.value) return

  isRefreshing.value = true
  error.value = ''

  try {
    jobsData.value = await documentsAPI.getUploadJobs()
  } catch (err: any) {
    console.error('Failed to fetch jobs:', err)
    error.value = err.message || 'Failed to fetch jobs'
  } finally {
    isRefreshing.value = false
  }
}

const loadJobs = async () => {
  if (isLoading.value || isRefreshing.value) return

  isLoading.value = true
  error.value = ''

  try {
    jobsData.value = await documentsAPI.getUploadJobs()
  } catch (err: any) {
    console.error('Failed to load jobs:', err)
    error.value = err.message || 'Failed to load jobs'
  } finally {
    isLoading.value = false
  }
}

const showJobDetails = async (jobId: string) => {
  try {
    selectedJobDetails.value = await documentsAPI.getJobStatus(jobId)
  } catch (err: any) {
    console.error('Failed to fetch job details:', err)
    // Show error toast or alert
  }
}

const closeJobDetails = () => {
  selectedJobDetails.value = null
}

const cleanupJob = async (jobId: string) => {
  try {
    await documentsAPI.cleanupJob(jobId)
    await refreshJobs() // Refresh the list
  } catch (err: any) {
    console.error('Failed to cleanup job:', err)
    // Show error toast or alert
  }
}

const cleanupCompletedJobs = async () => {
  if (isCleaningUp.value || completedJobs.value.length === 0) return

  isCleaningUp.value = true

  try {
    // Clean up all completed/failed jobs
    const cleanupPromises = completedJobs.value.map(job => documentsAPI.cleanupJob(job.job_id))
    await Promise.all(cleanupPromises)

    await refreshJobs() // Refresh the list
  } catch (err: any) {
    console.error('Failed to cleanup jobs:', err)
  } finally {
    isCleaningUp.value = false
  }
}

// Helper functions
const getJobStatusColor = (status: string) => {
  switch (status) {
    case 'processing':
      return 'border-l-4 border-l-yellow-500'
    case 'completed':
      return 'border-l-4 border-l-green-500'
    case 'failed':
      return 'border-l-4 border-l-red-500'
    default:
      return 'border-l-4 border-l-gray-500'
  }
}

const getStatusBadgeColor = (status: string) => {
  switch (status) {
    case 'processing':
      return 'bg-yellow-100 text-yellow-800'
    case 'completed':
      return 'bg-green-100 text-green-800'
    case 'failed':
      return 'bg-red-100 text-red-800'
    default:
      return 'bg-gray-100 text-gray-800'
  }
}

const getStatusIcon = (status: string) => {
  switch (status) {
    case 'processing':
      return '⏳'
    case 'completed':
      return '✅'
    case 'failed':
      return '❌'
    default:
      return '❓'
  }
}

const getProgressBarColor = (status: string) => {
  switch (status) {
    case 'processing':
      return 'bg-yellow-500'
    case 'completed':
      return 'bg-green-500'
    case 'failed':
      return 'bg-red-500'
    default:
      return 'bg-gray-500'
  }
}

const formatDate = (dateString: string) => {
  return new Date(dateString).toLocaleString()
}

const calculateJobDuration = (startTime: string, endTime?: string) => {
  if (!endTime) return '0s'

  const start = new Date(startTime)
  const end = new Date(endTime)
  const durationMs = end.getTime() - start.getTime()
  const durationSeconds = Math.round(durationMs / 1000)

  if (durationSeconds < 60) {
    return `${durationSeconds}s`
  } else if (durationSeconds < 3600) {
    const minutes = Math.floor(durationSeconds / 60)
    const seconds = durationSeconds % 60
    return seconds > 0 ? `${minutes}m ${seconds}s` : `${minutes}m`
  } else {
    const hours = Math.floor(durationSeconds / 3600)
    const minutes = Math.floor((durationSeconds % 3600) / 60)
    const seconds = durationSeconds % 60
    let result = `${hours}h`
    if (minutes > 0) result += ` ${minutes}m`
    if (seconds > 0) result += ` ${seconds}s`
    return result
  }
}

// Lifecycle
onMounted(async () => {
  await loadJobs()

  // Set up auto-refresh every 12 seconds for active jobs (optimized to reduce server load)
  refreshInterval = window.setInterval(async () => {
    if (jobsData.value?.jobs.some(job => job.status === 'processing')) {
      await refreshJobs()
    }
  }, 12000)
})

onUnmounted(() => {
  if (refreshInterval) {
    clearInterval(refreshInterval)
  }
})
</script>

<style scoped>
/* Additional custom styles if needed */
.animate-spin {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
</style>
