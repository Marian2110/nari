<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { 
  ChartBarIcon, 
  CpuChipIcon, 
  QueueListIcon, 
  CircleStackIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  XCircleIcon,
  ArrowPathIcon,
  TrashIcon
} from '@heroicons/vue/24/outline'
import { adminAPI, type AdminDashboardResponse } from '@/services/admin'
import JobMonitor from './JobMonitor.vue'

// State
const dashboardData = ref<AdminDashboardResponse | null>(null)
const loading = ref(false)
const error = ref<string | null>(null)
const lastUpdated = ref<Date | null>(null)

// Actions state
const retryQueueLoading = ref(false)
const cleanupCacheLoading = ref(false)
const showCleanupConfirm = ref(false)
const cleanupDays = ref(7)

// Computed properties
const healthStatusIcon = computed(() => {
  if (!dashboardData.value) return CheckCircleIcon
  
  const status = dashboardData.value.dashboard.system_health.status
  switch (status) {
    case 'healthy': return CheckCircleIcon
    case 'warning': return ExclamationTriangleIcon
    case 'critical': return XCircleIcon
    default: return CheckCircleIcon
  }
})

const healthStatusClass = computed(() => {
  if (!dashboardData.value) return 'text-green-500'
  
  const status = dashboardData.value.dashboard.system_health.status
  switch (status) {
    case 'healthy': return 'text-green-500'
    case 'warning': return 'text-yellow-500'
    case 'critical': return 'text-red-500'
    default: return 'text-gray-500'
  }
})

// Methods
const loadDashboard = async () => {
  loading.value = true
  error.value = null
  
  try {
    dashboardData.value = await adminAPI.getDashboard()
    lastUpdated.value = new Date()
  } catch (err: any) {
    error.value = err.message || 'Failed to load dashboard'
    console.error('Dashboard load error:', err)
  } finally {
    loading.value = false
  }
}

const processRetryQueue = async () => {
  retryQueueLoading.value = true
  
  try {
    const result = await adminAPI.processRetryQueue()
    console.log('Retry queue processed:', result)
    
    // Reload dashboard to get updated stats
    await loadDashboard()
    
    // Show success notification
    alert(`✅ ${result.message}\nJobs retried: ${result.processing_stats.jobs_retried}`)
  } catch (err: any) {
    console.error('Retry queue processing failed:', err)
    alert(`❌ Failed to process retry queue: ${err.message}`)
  } finally {
    retryQueueLoading.value = false
  }
}

const cleanupCache = async () => {
  cleanupCacheLoading.value = true
  showCleanupConfirm.value = false
  
  try {
    const result = await adminAPI.cleanupCache(cleanupDays.value)
    console.log('Cache cleaned:', result)
    
    // Reload dashboard to get updated stats
    await loadDashboard()
    
    // Show success notification
    alert(`✅ ${result.message}\nFiles removed: ${result.cleanup_stats.files_removed}`)
  } catch (err: any) {
    console.error('Cache cleanup failed:', err)
    alert(`❌ Failed to cleanup cache: ${err.message}`)
  } finally {
    cleanupCacheLoading.value = false
  }
}

const formatBytes = (bytes: number): string => {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

const formatTimestamp = (timestamp: string): string => {
  return new Date(timestamp).toLocaleString()
}

// Auto-refresh every 30 seconds
let refreshInterval: number

onMounted(() => {
  loadDashboard()
  refreshInterval = setInterval(loadDashboard, 30000) // 30 seconds
})

// Cleanup interval on unmount
import { onUnmounted } from 'vue'
onUnmounted(() => {
  if (refreshInterval) {
    clearInterval(refreshInterval)
  }
})
</script>

<template>
  <div class="space-y-6">
    <!-- Header -->
    <div class="bg-white shadow rounded-lg p-6">
      <div class="flex items-center justify-between">
        <div>
          <h1 class="text-2xl font-bold text-gray-900 flex items-center space-x-2">
            <CpuChipIcon class="w-8 h-8 text-primary-600"/>
            <span>Admin Dashboard</span>
          </h1>
          <p class="text-gray-600 mt-1">System monitoring and administration</p>
        </div>
        <div class="flex items-center space-x-4">
          <button
            @click="loadDashboard"
            :disabled="loading"
            class="flex items-center space-x-2 bg-primary-600 text-white px-4 py-2 rounded-lg hover:bg-primary-700 disabled:opacity-50"
          >
            <ArrowPathIcon class="w-4 h-4" :class="{ 'animate-spin': loading }"/>
            <span>Refresh</span>
          </button>
        </div>
      </div>
    </div>

    <!-- Loading State -->
    <div v-if="loading && !dashboardData" class="bg-white shadow rounded-lg p-8 text-center">
      <ArrowPathIcon class="w-8 h-8 text-primary-600 mx-auto animate-spin mb-4"/>
      <p class="text-gray-600">Loading dashboard...</p>
    </div>

    <!-- Error State -->
    <div v-else-if="error" class="bg-red-50 border border-red-200 rounded-lg p-6">
      <div class="flex items-center space-x-2">
        <XCircleIcon class="w-5 h-5 text-red-500"/>
        <h3 class="text-red-800 font-medium">Dashboard Load Failed</h3>
      </div>
      <p class="text-red-700 mt-2">{{ error }}</p>
      <button
        @click="loadDashboard"
        class="mt-4 bg-red-600 text-white px-4 py-2 rounded hover:bg-red-700"
      >
        Try Again
      </button>
    </div>

    <!-- Dashboard Content -->
    <div v-else-if="dashboardData" class="space-y-6">
      <!-- System Health Summary -->
      <div class="bg-white shadow rounded-lg p-6">
        <div class="flex items-center justify-between mb-4">
          <h2 class="text-xl font-semibold text-gray-900 flex items-center space-x-2">
            <component :is="healthStatusIcon" class="w-6 h-6" :class="healthStatusClass"/>
            <span>System Health</span>
          </h2>
          <div class="text-right">
            <div class="text-2xl font-bold" :class="healthStatusClass">
              {{ dashboardData.dashboard.system_health.score }}%
            </div>
            <div class="text-sm text-gray-500 capitalize">
              {{ dashboardData.dashboard.system_health.status }}
            </div>
          </div>
        </div>
        
        <div class="bg-gray-100 rounded-lg p-4">
          <p class="text-gray-700 mb-2">{{ dashboardData.summary }}</p>
          <p class="text-sm text-gray-500">Last updated: {{ formatTimestamp(dashboardData.timestamp) }}</p>
          
          <!-- Health Issues -->
          <div v-if="dashboardData.dashboard.system_health.issues.length > 0" class="mt-4">
            <h4 class="text-sm font-medium text-gray-900 mb-2">Issues Detected:</h4>
            <ul class="space-y-1">
              <li v-for="issue in dashboardData.dashboard.system_health.issues" :key="issue"
                  class="flex items-center space-x-2 text-sm text-yellow-700">
                <ExclamationTriangleIcon class="w-4 h-4 text-yellow-500"/>
                <span>{{ issue }}</span>
              </li>
            </ul>
          </div>
        </div>
      </div>

      <!-- Stats Grid -->
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <!-- Processing Stats -->
        <div class="bg-white shadow rounded-lg p-6">
          <div class="flex items-center space-x-2 mb-4">
            <CpuChipIcon class="w-6 h-6 text-blue-600"/>
            <h3 class="text-lg font-semibold text-gray-900">Processing</h3>
          </div>
          <div class="space-y-3">
            <div>
              <div class="text-sm text-gray-600">Cache Status</div>
              <div class="flex items-center space-x-2">
                <div class="w-3 h-3 rounded-full" 
                     :class="dashboardData.dashboard.processing_stats.cache_connected ? 'bg-green-500' : 'bg-red-500'">
                </div>
                <span class="text-sm font-medium">
                  {{ dashboardData.dashboard.processing_stats.cache_connected ? 'Connected' : 'Disconnected' }}
                </span>
              </div>
            </div>
            <div>
              <div class="text-sm text-gray-600">Cache Keys</div>
              <div class="text-lg font-semibold text-gray-900">
                {{ dashboardData.dashboard.processing_stats.cache_keys.toLocaleString() }}
              </div>
            </div>
            <div>
              <div class="text-sm text-gray-600">Architecture</div>
              <div class="text-sm font-medium text-green-600">
                {{ dashboardData.dashboard.processing_stats.solid_architecture ? 'SOLID' : 'Legacy' }}
              </div>
            </div>
          </div>
        </div>

        <!-- Queue Status -->
        <div class="bg-white shadow rounded-lg p-6">
          <div class="flex items-center space-x-2 mb-4">
            <QueueListIcon class="w-6 h-6 text-orange-600"/>
            <h3 class="text-lg font-semibold text-gray-900">Queue Status</h3>
          </div>
          <div class="space-y-3">
            <div>
              <div class="text-sm text-gray-600">Retry Queue</div>
              <div class="text-lg font-semibold" 
                   :class="dashboardData.dashboard.queue_status.retry_queue_count > 0 ? 'text-yellow-600' : 'text-green-600'">
                {{ dashboardData.dashboard.queue_status.retry_queue_count }}
              </div>
            </div>
            <div>
              <div class="text-sm text-gray-600">Failed Jobs</div>
              <div class="text-lg font-semibold"
                   :class="dashboardData.dashboard.queue_status.dead_letter_queue_count > 0 ? 'text-red-600' : 'text-green-600'">
                {{ dashboardData.dashboard.queue_status.dead_letter_queue_count }}
              </div>
            </div>
            <div>
              <div class="text-sm text-gray-600">Queue Health</div>
              <div class="text-sm font-medium capitalize"
                   :class="dashboardData.dashboard.queue_status.system_health === 'healthy' ? 'text-green-600' : 'text-yellow-600'">
                {{ dashboardData.dashboard.queue_status.system_health.replace('_', ' ') }}
              </div>
            </div>
          </div>
        </div>

        <!-- Cache Overview -->
        <div class="bg-white shadow rounded-lg p-6">
          <div class="flex items-center space-x-2 mb-4">
            <CircleStackIcon class="w-6 h-6 text-purple-600"/>
            <h3 class="text-lg font-semibold text-gray-900">Cache</h3>
          </div>
          <div class="space-y-3">
            <div>
              <div class="text-sm text-gray-600">Redis Status</div>
              <div class="flex items-center space-x-2">
                <div class="w-3 h-3 rounded-full" 
                     :class="dashboardData.dashboard.cache_overview.connected ? 'bg-green-500' : 'bg-red-500'">
                </div>
                <span class="text-sm font-medium">
                  {{ dashboardData.dashboard.cache_overview.connected ? 'Connected' : 'Disconnected' }}
                </span>
              </div>
            </div>
            <div>
              <div class="text-sm text-gray-600">Local Cache Size</div>
              <div class="text-lg font-semibold text-gray-900">
                {{ dashboardData.dashboard.cache_overview.local_cache.size_mb }} MB
              </div>
            </div>
            <div>
              <div class="text-sm text-gray-600">Cache Files</div>
              <div class="text-lg font-semibold text-gray-900">
                {{ dashboardData.dashboard.cache_overview.local_cache.file_count.toLocaleString() }}
              </div>
            </div>
          </div>
        </div>

        <!-- Document Stats -->
        <div class="bg-white shadow rounded-lg p-6">
          <div class="flex items-center space-x-2 mb-4">
            <ChartBarIcon class="w-6 h-6 text-green-600"/>
            <h3 class="text-lg font-semibold text-gray-900">Documents</h3>
          </div>
          <div class="space-y-3">
            <div>
              <div class="text-sm text-gray-600">Total Documents</div>
              <div class="text-lg font-semibold text-gray-900">
                {{ dashboardData.dashboard.document_stats.total_documents.toLocaleString() }}
              </div>
            </div>
            <div>
              <div class="text-sm text-gray-600">Total Chunks</div>
              <div class="text-lg font-semibold text-gray-900">
                {{ dashboardData.dashboard.document_stats.total_chunks.toLocaleString() }}
              </div>
            </div>
            <div>
              <div class="text-sm text-gray-600">With Tables</div>
              <div class="text-lg font-semibold text-gray-900">
                {{ dashboardData.dashboard.document_stats.documents_with_tables }}
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Job Monitoring -->
      <JobMonitor />

      <!-- Admin Actions -->
      <div class="bg-white shadow rounded-lg p-6">
        <h2 class="text-xl font-semibold text-gray-900 mb-4">Admin Actions</h2>
        <div class="flex flex-wrap gap-4">
          <!-- Retry Queue Button -->
          <button
            @click="processRetryQueue"
            :disabled="retryQueueLoading || dashboardData.dashboard.queue_status.retry_queue_count === 0"
            class="flex items-center space-x-2 bg-orange-600 text-white px-4 py-2 rounded-lg hover:bg-orange-700 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <ArrowPathIcon class="w-4 h-4" :class="{ 'animate-spin': retryQueueLoading }"/>
            <span v-if="retryQueueLoading">Processing...</span>
            <span v-else>Process Retry Queue ({{ dashboardData.dashboard.queue_status.retry_queue_count }})</span>
          </button>

          <!-- Cleanup Cache Button -->
          <button
            @click="showCleanupConfirm = true"
            :disabled="cleanupCacheLoading"
            class="flex items-center space-x-2 bg-red-600 text-white px-4 py-2 rounded-lg hover:bg-red-700 disabled:opacity-50"
          >
            <TrashIcon class="w-4 h-4"/>
            <span>Cleanup Cache</span>
          </button>
        </div>
      </div>
    </div>

    <!-- Cleanup Confirmation Modal -->
    <div v-if="showCleanupConfirm" class="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div class="bg-white rounded-lg p-6 max-w-md w-full mx-4">
        <h3 class="text-lg font-semibold text-gray-900 mb-4">Confirm Cache Cleanup</h3>
        <p class="text-gray-600 mb-4">
          This will remove cache files older than the specified number of days. This action cannot be undone.
        </p>
        
        <div class="mb-4">
          <label for="cleanup-days" class="block text-sm font-medium text-gray-700 mb-2">
            Remove files older than:
          </label>
          <input
            id="cleanup-days"
            v-model.number="cleanupDays"
            type="number"
            min="1"
            max="365"
            class="w-24 border border-gray-300 rounded-md px-3 py-2 text-sm"
          >
          <span class="ml-2 text-sm text-gray-600">days</span>
        </div>
        
        <div class="flex space-x-4">
          <button
            @click="cleanupCache"
            :disabled="cleanupCacheLoading"
            class="bg-red-600 text-white px-4 py-2 rounded hover:bg-red-700 disabled:opacity-50"
          >
            <span v-if="cleanupCacheLoading">Cleaning...</span>
            <span v-else>Confirm Cleanup</span>
          </button>
          <button
            @click="showCleanupConfirm = false"
            :disabled="cleanupCacheLoading"
            class="bg-gray-300 text-gray-700 px-4 py-2 rounded hover:bg-gray-400 disabled:opacity-50"
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Custom styles for better visual hierarchy */
.space-y-6 > * + * {
  margin-top: 1.5rem;
}

.space-y-3 > * + * {
  margin-top: 0.75rem;
}

.grid {
  gap: 1.5rem;
}
</style>
