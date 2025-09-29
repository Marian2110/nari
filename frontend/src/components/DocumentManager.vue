<template>
  <div class="bg-white rounded-lg shadow-sm border border-gray-200 p-6 min-h-full flex flex-col">
    <div class="mb-6">
      <h3 class="text-lg font-medium text-gray-900 mb-2">Gestionare Documente</h3>
      <p class="text-sm text-gray-600">
        Încarcă documente pentru a îmbunătăți răspunsurile chatbot-ului cu informații specifice.
      </p>
    </div>

    <!-- Document Search Section -->
    <div class="mb-6 border-b border-gray-200 pb-6">
      <h4 class="text-md font-medium text-gray-900 mb-4">Căutare în Documente</h4>

      <!-- Search Input -->
      <div class="relative">
        <div class="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
          <MagnifyingGlassIcon class="h-5 w-5 text-gray-400"/>
        </div>
        <input
            v-model="searchQuery"
            type="text"
            class="block w-full pl-10 pr-32 py-2 border border-gray-300 rounded-md leading-5 bg-white placeholder-gray-500 focus:outline-none focus:placeholder-gray-400 focus:ring-1 focus:ring-primary-500 focus:border-primary-500"
            placeholder="Caută în conținutul documentelor..."
            @keyup.enter="performSearch"
        />
        <div class="absolute inset-y-0 right-0 flex items-center">
          <select
              v-model="searchLimit"
              class="h-full py-0 pl-2 pr-7 border-transparent bg-transparent text-gray-500 sm:text-sm rounded-md focus:ring-primary-500 focus:border-primary-500"
          >
            <option value="3">3</option>
            <option value="5">5</option>
            <option value="10">10</option>
          </select>
          <button
              @click="performSearch"
              :disabled="isSearching || !searchQuery.trim()"
              class="ml-2 mr-2 inline-flex items-center px-3 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-primary-600 hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <MagnifyingGlassIcon v-if="!isSearching" class="h-4 w-4 mr-1"/>
            <ArrowPathIcon v-else class="h-4 w-4 mr-1 animate-spin"/>
            {{ isSearching ? 'Caut...' : 'Caută' }}
          </button>
        </div>
      </div>

      <!-- Search Results -->
      <div v-if="searchResults.length > 0" class="mt-4">
        <div class="flex items-center justify-between mb-3">
          <h5 class="text-sm font-medium text-gray-900">Rezultate căutare</h5>
          <span class="text-sm text-gray-500">{{ searchResults.length }} rezultate</span>
        </div>

        <div class="space-y-2 max-h-96 overflow-y-auto">
          <div
              v-for="(result, index) in searchResults"
              :key="index"
              class="border border-gray-200 rounded-lg p-4 hover:shadow-md transition-shadow cursor-pointer bg-white"
              @click="selectSearchResult(result)"
          >
            <div class="flex items-start justify-between mb-2">
              <div class="flex items-center space-x-2">
                <DocumentTextIcon class="h-5 w-5 text-primary-600 flex-shrink-0"/>
                <span class="font-medium text-gray-900 text-sm">
                  {{ result.metadata?.filename || result.metadata?.source || 'Document necunoscut' }}
                </span>
              </div>
              <span class="bg-green-100 text-green-800 px-2 py-1 rounded-full text-xs font-medium">
                {{ (result.score * 100).toFixed(1) }}%
              </span>
            </div>

            <p class="text-gray-700 text-sm leading-relaxed line-clamp-2">
              {{ result.content }}
            </p>

            <!-- Metadata -->
            <div v-if="result.metadata" class="mt-2 flex flex-wrap gap-1">
              <span
                  v-for="(value, key) in getRelevantMetadata(result.metadata)"
                  :key="key"
                  class="inline-flex items-center px-2 py-1 rounded-full text-xs bg-gray-100 text-gray-700"
              >
                {{ key }}: {{ value }}
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- No Results -->
      <div
          v-else-if="hasSearched && !isSearching && searchQuery.trim()"
          class="mt-4 text-center py-4 text-gray-500"
      >
        <DocumentTextIcon class="h-8 w-8 mx-auto mb-2 text-gray-300"/>
        <p class="text-sm">Nu s-au găsit rezultate pentru "{{ searchQuery }}"</p>
      </div>
    </div>

    <!-- Upload Section -->
    <div class="mb-6">
      <div class="mb-4">
        <div class="flex items-center space-x-2">
          <input
              id="enable-translation"
              v-model="enableTranslation"
              type="checkbox"
              class="h-4 w-4 text-primary-600 focus:ring-primary-500 border-gray-300 rounded"
          />
          <label for="enable-translation" class="text-sm font-medium text-gray-700">
            Activează traducerea automată în engleză
          </label>
        </div>
        <p class="text-xs text-gray-500 mt-1 ml-6">
          Documentele în limbi străine vor fi traduse automat folosind Azure Document Translation
        </p>
      </div>

      <div class="flex items-center justify-center w-full">
        <label
            for="dropzone-file"
            class="flex flex-col items-center justify-center w-full h-32 border-2 border-gray-300 border-dashed rounded-lg cursor-pointer bg-gray-50 hover:bg-gray-100"
            @drop="handleDrop"
            @dragover.prevent
            @dragenter.prevent
        >
          <div class="flex flex-col items-center justify-center pt-5 pb-6">
            <DocumentArrowUpIcon class="w-8 h-8 mb-2 text-gray-400"/>
            <p class="mb-2 text-sm text-gray-500">
              <span class="font-semibold">Click pentru a încărca</span> sau drag & drop
            </p>
            <p class="text-xs text-gray-500">PDF, DOC, DOCX, TXT (MAX. 10MB)</p>
          </div>
          <input
              id="dropzone-file"
              type="file"
              class="hidden"
              multiple
              accept=".pdf,.doc,.docx,.txt"
              @change="handleFileSelect"
          />
        </label>
      </div>
    </div>

    <!-- Upload Progress -->
    <div v-if="uploadProgress.length > 0" class="mb-6">
      <h4 class="text-sm font-medium text-gray-900 mb-3">Încărcare în progres:</h4>
      <div class="space-y-2">
        <div
            v-for="(progress, index) in uploadProgress"
            :key="index"
            class="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
        >
          <div class="flex items-center space-x-3">
            <DocumentIcon class="w-5 h-5 text-gray-400"/>
            <span class="text-sm text-gray-900">{{ progress.name }}</span>
          </div>
          <div class="flex items-center space-x-2">
            <div v-if="progress.status === 'uploading'" class="flex items-center space-x-2">
              <ArrowPathIcon class="w-4 h-4 animate-spin text-blue-500"/>
              <span class="text-sm text-blue-600">Încărcare...</span>
            </div>
            <div v-else-if="progress.status === 'success'" class="flex items-center space-x-2">
              <CheckCircleIcon class="w-4 h-4 text-green-500"/>
              <span class="text-sm text-green-600">Succes</span>
            </div>
            <div v-else-if="progress.status === 'error'" class="flex items-center space-x-2">
              <XCircleIcon class="w-4 h-4 text-red-500"/>
              <span class="text-sm text-red-600">Eroare</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Actions -->
    <div class="flex items-center justify-between">
      <button
          @click="syncBlobs"
          :disabled="isSyncing"
          class="inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-lg text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 disabled:opacity-50"
      >
        <ArrowPathIcon :class="['w-4 h-4 mr-2', { 'animate-spin': isSyncing }]"/>
        Sincronizare Azure Blob
      </button>

      <button
          @click="loadDocuments"
          :disabled="isLoading"
          class="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-lg text-white bg-primary-600 hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 disabled:opacity-50"
      >
        <ArrowPathIcon :class="['w-4 h-4 mr-2', { 'animate-spin': isLoading }]"/>
        Reîmprospătare Listă
      </button>
    </div>

    <!-- Documents List -->
    <div v-if="documents.length > 0" class="mt-6 flex-1 flex flex-col">
      <h4 class="text-sm font-medium text-gray-900 mb-3">
        Documente încărcate ({{ documents.length }}):
      </h4>
      <div class="space-y-2 flex-1 overflow-y-auto">
        <div
            v-for="(doc, index) in documents"
            :key="index"
            class="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors"
        >
          <div class="flex items-center space-x-3">
            <DocumentIcon class="w-5 h-5 text-gray-400"/>
            <div>
              <p class="text-sm font-medium text-gray-900">
                {{ doc.source || doc.filename || doc.id }}
                <span v-if="doc.is_translated"
                      class="ml-2 inline-flex items-center px-2 py-1 rounded-full text-xs bg-green-100 text-green-800">
                  <GlobeAltIcon class="w-3 h-3 mr-1"/>
                  Tradus
                </span>
              </p>
              <p class="text-xs text-gray-500">
                {{ doc.chunk_count }} {{ doc.chunk_count === 1 ? 'fragment' : 'fragmente' }} •
                {{ doc.file_type || 'Tip necunoscut' }}
              </p>
            </div>
          </div>
          <div class="flex items-center space-x-2">
            <!-- Enhanced Download Dropdown -->
            <div class="relative inline-block text-left">
              <!-- Main Download Button -->
              <div class="flex">
                <button
                    @click="downloadDocument(doc.source || doc.filename || doc.id, 'original')"
                    :disabled="downloadingDocuments.includes(doc.source || doc.filename || doc.id)"
                    class="inline-flex items-center px-3 py-1 border border-gray-300 text-xs font-medium rounded-l text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 disabled:opacity-50"
                    title="Descarcă documentul original"
                >
                  <ArrowDownTrayIcon v-if="!downloadingDocuments.includes(doc.source || doc.filename || doc.id)"
                                     class="w-4 h-4 mr-1"/>
                  <ArrowPathIcon v-else class="w-4 h-4 mr-1 animate-spin"/>
                  {{ downloadingDocuments.includes(doc.source || doc.filename || doc.id) ? 'Descarcă...' : 'Descarcă' }}
                </button>

                <!-- Dropdown Arrow Button -->
                <button
                    @click.stop="toggleDropdown(doc.source || doc.filename || doc.id)"
                    :disabled="downloadingDocuments.includes(doc.source || doc.filename || doc.id)"
                    class="inline-flex items-center px-2 py-1 border border-l-0 border-gray-300 text-xs font-medium rounded-r text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 disabled:opacity-50"
                    title="Opțiuni de descărcare"
                >
                  <ChevronDownIcon class="w-3 h-3"/>
                </button>
              </div>

              <!-- Dropdown Menu -->
              <div
                  v-if="openDropdown === (doc.source || doc.filename || doc.id)"
                  class="origin-top-right absolute right-0 mt-2 w-56 rounded-md shadow-lg bg-white ring-1 ring-black ring-opacity-5 focus:outline-none z-50"
                  @click.stop
              >
                <div class="py-1" role="menu">
                  <!-- Show Translated Option Only If Document Has is_translated Flag -->
                  <button
                      v-if="doc.is_translated"
                      @click="downloadDocument(doc.source || doc.filename || doc.id, 'translated')"
                      class="group flex items-center px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 hover:text-gray-900 w-full text-left"
                      role="menuitem"
                  >
                    <GlobeAltIcon class="mr-3 h-4 w-4 text-green-500"/>
                    <div>
                      <div class="font-medium">Descarcă Tradus</div>
                      <div class="text-xs text-gray-500">Versiunea tradusă în engleză</div>
                    </div>
                  </button>

                  <!-- Show Message If No Translated Version Available -->
                  <div
                      v-if="!doc.is_translated"
                      class="px-4 py-2 text-sm text-gray-500 italic"
                  >
                    Nu există versiunea tradusă
                  </div>
                </div>
              </div>
            </div>
            <button
                @click="deleteDocument(doc.source || doc.filename || doc.id)"
                :disabled="deletingDocuments.includes(doc.source || doc.filename || doc.id)"
                class="inline-flex items-center px-3 py-1 border border-red-300 text-xs font-medium rounded text-red-700 bg-white hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500 disabled:opacity-50"
                title="Șterge documentul"
            >
              <TrashIcon v-if="!deletingDocuments.includes(doc.source || doc.filename || doc.id)" class="w-4 h-4 mr-1"/>
              <ArrowPathIcon v-else class="w-4 h-4 mr-1 animate-spin"/>
              {{ deletingDocuments.includes(doc.source || doc.filename || doc.id) ? 'Șterge...' : 'Șterge' }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Empty State -->
    <div v-else-if="!isLoading" class="mt-6 text-center py-6">
      <DocumentIcon class="w-12 h-12 text-gray-300 mx-auto mb-3"/>
      <p class="text-sm text-gray-500">Nu există documente încărcate încă.</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import {onMounted, onUnmounted, ref} from 'vue'
import {
  ArrowDownTrayIcon,
  ArrowPathIcon,
  CheckCircleIcon,
  ChevronDownIcon,
  DocumentArrowUpIcon,
  DocumentIcon,
  DocumentTextIcon,
  GlobeAltIcon,
  MagnifyingGlassIcon,
  TrashIcon,
  XCircleIcon,
} from '@heroicons/vue/24/outline'
import {documentsAPI, type DocumentSearchResult} from '../services/api'

interface UploadProgress {
  name: string
  status: 'uploading' | 'success' | 'error'
  error?: string
}

// Reactive data
const documents = ref<any[]>([])
const uploadProgress = ref<UploadProgress[]>([])
const downloadingDocuments = ref<string[]>([])
const deletingDocuments = ref<string[]>([])
const isLoading = ref(false)
const isSyncing = ref(false)
const enableTranslation = ref(false)

// Search data
const searchQuery = ref('')
const searchLimit = ref(5)
const isSearching = ref(false)
const hasSearched = ref(false)
const searchResults = ref<DocumentSearchResult[]>([])
const selectedResult = ref<DocumentSearchResult | null>(null)

// Dropdown state - simpler approach
const openDropdown = ref<string | null>(null)

// Load documents on mount
onMounted(() => {
  loadDocuments()

  // Close dropdowns when clicking outside
  document.addEventListener('click', closeAllDropdowns)
})

// Cleanup on unmount
onUnmounted(() => {
  document.removeEventListener('click', closeAllDropdowns)
})

// Cleanup event listeners
const closeAllDropdowns = () => {
  openDropdown.value = null
}

// Toggle dropdown for specific document
const toggleDropdown = (documentName: string) => {

  if (openDropdown.value === documentName) {
    // Close this dropdown
    openDropdown.value = null
  } else {
    // Close any other dropdown and open this one
    openDropdown.value = documentName
  }

}

// Load documents list
const loadDocuments = async () => {
  isLoading.value = true
  try {
    const response = await documentsAPI.listDocuments()
    documents.value = response.documents || []
  } catch (error) {
    console.error('Failed to load documents:', error)
  } finally {
    isLoading.value = false
  }
}

// Handle file selection
const handleFileSelect = (event: Event) => {
  const target = event.target as HTMLInputElement
  if (target.files) {
    uploadFiles(Array.from(target.files))
  }
}

// Handle drag and drop
const handleDrop = (event: DragEvent) => {
  event.preventDefault()
  if (event.dataTransfer?.files) {
    uploadFiles(Array.from(event.dataTransfer.files))
  }
}

// Show notification (using browser alert for now - could be replaced with toast library)
const showNotification = (message: string, type: 'success' | 'error' | 'info' = 'info') => {
  // For now using alert, but this could be enhanced with a proper toast notification system
  const icon = type === 'success' ? '✅' : type === 'error' ? '❌' : 'ℹ️'
  alert(`${icon} ${message}`)
}

// Monitor job for completion and errors
const monitorJobForErrors = async (jobId: string) => {
  let attempts = 0
  const maxAttempts = 30 // Check for 5 minutes (10s intervals)

  const checkJob = async () => {
    try {

      const jobStatus = await documentsAPI.getJobStatus(jobId)

      if (jobStatus.status === 'completed') {
        // Job completed successfully - check for warnings (should be rare now)
        if (jobStatus.warning) {
          showJobNotification(jobStatus.warning, jobStatus.warning_type || 'info')
        }
        return // Stop monitoring
      } else if (jobStatus.status === 'failed') {
        // Job failed - show appropriate notification based on error type
        const errorMsg = jobStatus.error || 'Processing failed'
        const errorType = jobStatus.error_type || 'unknown'

        if (errorType === 'duplicate') {
          showJobNotification(`Document already exists: ${errorMsg}`, 'duplicate_error')
        } else {
          showJobNotification(`Processing failed: ${errorMsg}`, 'error')
        }
        return // Stop monitoring
      }

      attempts++

      // Continue monitoring if not at max attempts and job still processing
      if (attempts < maxAttempts && jobStatus.status === 'processing') {
        setTimeout(checkJob, 10000) // Check every 10 seconds
      } else if (attempts >= maxAttempts) {
      }
    } catch (error) {
      console.error('Error monitoring job:', error)
      // Stop monitoring on error but don't notify user unless it's critical
    }
  }

  // Start monitoring after a short delay
  setTimeout(checkJob, 5000)
}

// Show job-specific notification based on type
const showJobNotification = (message: string, type: 'duplicates_only' | 'partial_duplicates' | 'info' | 'error' | 'duplicate_error') => {
  let icon = 'ℹ️'
  let notificationType: 'success' | 'error' | 'info' = 'info'

  if (type === 'error') {
    icon = '❌'
    notificationType = 'error'
  } else if (type === 'duplicate_error') {
    icon = '⚠️'
    notificationType = 'info'
  } else if (type === 'duplicates_only') {
    icon = '⚠️'
    notificationType = 'info'
  } else if (type === 'partial_duplicates') {
    icon = '⚠️'
    notificationType = 'info'
  }

  showNotification(
      `${icon} ${message}\n\nCheck the "Job Monitoring" tab for detailed results.`,
      notificationType
  )
}

// Upload files
const uploadFiles = async (files: File[]) => {
  // Initialize progress tracking
  const progressItems = files.map(file => ({
    name: file.name,
    status: 'uploading' as const
  }))
  uploadProgress.value = [...uploadProgress.value, ...progressItems]

  try {
    // Upload all files as a single job
    const response = await documentsAPI.uploadDocuments(files, enableTranslation.value)

    // Mark all files as success (they are now being processed in background)
    uploadProgress.value.forEach(item => {
      if (item.status === 'uploading') {
        item.status = 'success'
      }
    })

    // Show job ID to user with better formatting
    showNotification(
        `Upload started successfully!\nJob ID: ${response.job_id.split('-')[0]}...\n\nTrack progress in the "Job Monitoring" tab to see detailed results and any duplicate warnings.`,
        'success'
    )

    // Start monitoring job for duplicates and errors
    monitorJobForErrors(response.job_id)

  } catch (error: any) {
    console.error('Failed to upload files:', error)

    // Check if it's a 400 error (validation/duplicate error)
    let errorMessage = 'Upload failed'
    if (error.response && error.response.status === 400) {
      errorMessage = error.response.data.detail || 'Invalid request'
    } else if (error instanceof Error) {
      errorMessage = error.message
    }

    // Mark all uploading files as failed
    uploadProgress.value.forEach(item => {
      if (item.status === 'uploading') {
        item.status = 'error'
        item.error = errorMessage
      }
    })

    // Show user-friendly error message
    if (error.response && error.response.status === 400 && errorMessage.includes('already exists')) {
      showNotification(
          `Document Duplicate Error\n\n${errorMessage}\n\nPlease delete the existing document or rename your file.`,
          'error'
      )
    } else {
      showNotification(`Upload Error: ${errorMessage}`, 'error')
    }
  }

  // Refresh documents list
  setTimeout(() => {
    loadDocuments()
    // Clear progress after a delay
    setTimeout(() => {
      uploadProgress.value = []
    }, 3000)
  }, 1000)
}

// Sync blobs from Azure
const syncBlobs = async () => {
  isSyncing.value = true
  try {
    await documentsAPI.syncBlobs()
    // Refresh documents list after sync
    setTimeout(() => {
      loadDocuments()
    }, 1000)
  } catch (error) {
    console.error('Failed to sync blobs:', error)
  } finally {
    isSyncing.value = false
  }
}

// Download document with version support
const downloadDocument = async (documentName: string, version: 'original' | 'translated' = 'original') => {
  // Add to downloading list

  downloadingDocuments.value.push(documentName)

  // Close dropdown
  closeAllDropdowns()

  try {
    let blob: Blob | null = null
    let downloadFilename = documentName

    // Choose appropriate API method based on version
    if (version === 'original') {
      blob = await documentsAPI.downloadOriginalDocument(documentName)
      downloadFilename = documentName // Keep original name
    } else if (version === 'translated') {
      blob = await documentsAPI.downloadTranslatedDocument(documentName)
      downloadFilename = `translated_${documentName}` // Add prefix to distinguish
    } else {
      throw new Error('Unsupported document version requested')
    }

    if (!blob) {
      throw new Error('Document blob not retrieved')
    }

    // Create download link
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = downloadFilename
    document.body.appendChild(link)
    link.click()

    // Cleanup
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)

    // Show success message
    const versionLabel = version === 'original' ? 'original' : 'tradus'
    showNotification(`Documentul ${downloadFilename} (${versionLabel}) a fost descărcat cu succes!`, 'success')

  } catch (error: any) {
    console.error('Failed to download document:', error)

    // Show user-friendly error message
    let errorMessage = 'Eroare la descărcarea documentului'
    if (error.response?.status === 404) {
      const versionLabel = version === 'original' ? 'originală' : 'tradusă'
      errorMessage = `Versiunea ${versionLabel} a documentului nu a fost găsită.`
    } else if (error instanceof Error) {
      errorMessage = error.message
    }

    showNotification(errorMessage, 'error')
  } finally {
    // Remove from downloading list
    const index = downloadingDocuments.value.indexOf(documentName)
    if (index > -1) {
      downloadingDocuments.value.splice(index, 1)
    }
  }
}

// Delete document
const deleteDocument = async (documentName: string) => {
  // Confirm deletion
  if (!confirm(`Ești sigur că vrei să ștergi documentul "${documentName}"?\n\nAceastă acțiune va șterge documentul și toate fragmentele asociate din baza de date. Acțiunea nu poate fi anulată.`)) {
    return
  }

  // Add to deleting list
  deletingDocuments.value.push(documentName)

  try {
    const response = await documentsAPI.deleteDocument(documentName)

    // Show success message
    alert(`${response.message}`)

    // Refresh documents list
    await loadDocuments()

  } catch (error) {
    console.error('Failed to delete document:', error)
    alert(`Eroare la ștergerea documentului: ${error instanceof Error ? error.message : 'Eroare necunoscută'}`)
  } finally {
    // Remove from deleting list
    const index = deletingDocuments.value.indexOf(documentName)
    if (index > -1) {
      deletingDocuments.value.splice(index, 1)
    }
  }
}

// Perform search
async function performSearch() {
  if (!searchQuery.value.trim()) return

  isSearching.value = true
  hasSearched.value = true

  try {
    const response = await documentsAPI.searchDocuments(searchQuery.value.trim(), searchLimit.value)
    searchResults.value = response.results || []
  } catch (error) {
    console.error('Error searching documents:', error)
    searchResults.value = []
    alert('Eroare la căutarea documentelor. Te rugăm să încerci din nou.')
  } finally {
    isSearching.value = false
  }
}

// Select a search result to view details
function selectSearchResult(result: DocumentSearchResult) {
  selectedResult.value = result
  // You could show a modal or expand the result here
  // For now, we'll just log it
}

// Filter metadata to show only relevant fields
function getRelevantMetadata(metadata: Record<string, any>) {
  const relevantKeys = ['page', 'chunk', 'total_pages', 'file_type']
  const filtered: Record<string, any> = {}

  for (const key of relevantKeys) {
    if (metadata[key] !== undefined && metadata[key] !== null) {
      filtered[key] = metadata[key]
    }
  }

  return filtered
}
</script>

<style scoped>
.line-clamp-2 {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
