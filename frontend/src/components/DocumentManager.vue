<template>
  <div class="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
    <div class="mb-6">
      <h3 class="text-lg font-medium text-gray-900 mb-2">Gestionare Documente</h3>
      <p class="text-sm text-gray-600">
        Încarcă documente pentru a îmbunătăți răspunsurile chatbot-ului cu informații specifice.
      </p>
    </div>

    <!-- Upload Section -->
    <div class="mb-6">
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
    <div v-if="documents.length > 0" class="mt-6">
      <h4 class="text-sm font-medium text-gray-900 mb-3">
        Documente încărcate ({{ documents.length }}):
      </h4>
      <div class="space-y-2 max-h-64 overflow-y-auto">
        <div
            v-for="(doc, index) in documents"
            :key="index"
            class="flex items-center justify-between p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors"
        >
          <div class="flex items-center space-x-3">
            <DocumentIcon class="w-5 h-5 text-gray-400"/>
            <div>
              <p class="text-sm font-medium text-gray-900">{{ doc.source || doc.filename || doc.id }}</p>
              <p class="text-xs text-gray-500">
                {{ doc.chunk_count }} {{ doc.chunk_count === 1 ? 'fragment' : 'fragmente' }} • {{ doc.file_type || 'Tip necunoscut' }}
              </p>
            </div>
          </div>
          <button
              @click="downloadDocument(doc.source || doc.filename || doc.id)"
              :disabled="downloadingDocuments.includes(doc.source || doc.filename || doc.id)"
              class="inline-flex items-center px-3 py-1 border border-gray-300 text-xs font-medium rounded text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 disabled:opacity-50"
              title="Descarcă documentul"
          >
            <ArrowDownTrayIcon v-if="!downloadingDocuments.includes(doc.source || doc.filename || doc.id)" class="w-4 h-4 mr-1"/>
            <ArrowPathIcon v-else class="w-4 h-4 mr-1 animate-spin"/>
            {{ downloadingDocuments.includes(doc.source || doc.filename || doc.id) ? 'Descarcă...' : 'Descarcă' }}
          </button>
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
import {onMounted, ref} from 'vue'
import {
  ArrowDownTrayIcon,
  ArrowPathIcon,
  CheckCircleIcon,
  DocumentArrowUpIcon,
  DocumentIcon,
  XCircleIcon,
} from '@heroicons/vue/24/outline'
import {documentsAPI} from '../services/api'

interface UploadProgress {
  name: string
  status: 'uploading' | 'success' | 'error'
  error?: string
}

// Reactive data
const documents = ref<any[]>([])
const uploadProgress = ref<UploadProgress[]>([])
const downloadingDocuments = ref<string[]>([])
const isLoading = ref(false)
const isSyncing = ref(false)

// Load documents on mount
onMounted(() => {
  loadDocuments()
})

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

// Upload files
const uploadFiles = async (files: File[]) => {
  // Initialize progress tracking
  const progressItems = files.map(file => ({
    name: file.name,
    status: 'uploading' as const
  }))
  uploadProgress.value = [...uploadProgress.value, ...progressItems]

  // Upload files individually
  for (let i = 0; i < files.length; i++) {
    const file = files[i]
    const progressIndex = uploadProgress.value.findIndex(
        p => p.name === file.name && p.status === 'uploading'
    )

    try {
      await documentsAPI.uploadDocument(file)
      if (progressIndex !== -1) {
        uploadProgress.value[progressIndex].status = 'success'
      }
    } catch (error) {
      console.error(`Failed to upload ${file.name}:`, error)
      if (progressIndex !== -1) {
        uploadProgress.value[progressIndex].status = 'error'
        uploadProgress.value[progressIndex].error = error instanceof Error ? error.message : 'Upload failed'
      }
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

// Download document
const downloadDocument = async (documentName: string) => {
  // Add to downloading list
  downloadingDocuments.value.push(documentName)
  
  try {
    const blob = await documentsAPI.downloadDocument(documentName)
    
    // Create download link
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = documentName
    document.body.appendChild(link)
    link.click()
    
    // Cleanup
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
    
  } catch (error) {
    console.error('Failed to download document:', error)
    // You could show a toast notification here
  } finally {
    // Remove from downloading list
    const index = downloadingDocuments.value.indexOf(documentName)
    if (index > -1) {
      downloadingDocuments.value.splice(index, 1)
    }
  }
}

// Format file size
const formatFileSize = (bytes: number): string => {
  if (bytes === 0) return '0 Bytes'
  const k = 1024
  const sizes = ['Bytes', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}
</script>
