<template>
  <div class="flex h-full">
    <!-- Sidebar for Chat Sessions -->
    <aside 
      :style="{ width: sidebarWidth + 'px' }"
      class="bg-gray-800 text-white flex-shrink-0 relative"
    >
      <div class="h-full flex flex-col">
        <div class="p-4 text-lg font-semibold border-b border-gray-700">
          Chat Sessions
        </div>
        <ul class="flex-1 overflow-y-auto">
          <li v-for="session in sessions" :key="session.session_id" class="border-b border-gray-700 group">
            <div class="flex items-stretch">
              <button
                  @click="loadSession(session.session_id)"
                  :class="[
                  'flex-1 text-left p-3 hover:bg-gray-700 min-w-0',
                  activeSessionId === session.session_id ? 'bg-gray-700 border-l-4 border-primary-500' : ''
                ]"
              >
                <div class="font-medium truncate pr-2">
                  {{ session.title || 'Unnamed Session' }}
                </div>
                <div class="text-sm text-gray-400">
                  {{ formatDate(session.updated_at) }}
                </div>
              </button>
              
              <!-- Session Actions - Always visible on hover -->
              <div class="opacity-0 group-hover:opacity-100 flex items-center px-2 space-x-1 transition-opacity flex-shrink-0">
                <button
                    @click.stop="startEditSession(session)"
                    class="p-1 text-gray-400 hover:text-white hover:bg-gray-600 rounded transition-colors"
                    title="Redenumește sesiunea"
                >
                  <PencilIcon class="w-4 h-4" />
                </button>
                <button
                    @click.stop="confirmDeleteSession(session)"
                    class="p-1 text-gray-400 hover:text-red-400 hover:bg-gray-600 rounded transition-colors"
                    title="Șterge sesiunea"
                >
                  <TrashIcon class="w-4 h-4" />
                </button>
              </div>
            </div>
          </li>
        </ul>
        <div class="p-4 border-t border-gray-700">
          <button @click="createNewSession"
                  class="w-full bg-primary-600 hover:bg-primary-700 text-white px-3 py-2 rounded">
            New Chat Session
          </button>
        </div>
      </div>
      
      <!-- Resize Handle -->
      <div 
        class="absolute top-0 right-0 w-1 h-full bg-gray-600 hover:bg-gray-500 cursor-col-resize transition-colors"
        @mousedown="startResize"
        title="Drag to resize sidebar"
      ></div>
    </aside>

    <!-- Main Content -->
    <main class="flex-1 flex flex-col">
      <ChatInterface v-if="activeSessionId" :sessionId="activeSessionId"/>
      <div v-else class="flex items-center justify-center h-full">
        <p class="text-xl text-gray-600">Select or start a new chat session</p>
      </div>
    </main>

    <!-- Edit Session Modal -->
    <div v-if="editingSession" class="fixed inset-0 z-50 overflow-y-auto" aria-labelledby="modal-title" role="dialog" aria-modal="true">
      <div class="flex items-end justify-center min-h-screen pt-4 px-4 pb-20 text-center sm:block sm:p-0">
        <div class="fixed inset-0 bg-gray-500 bg-opacity-75 transition-opacity" @click="cancelEdit"></div>
        <div class="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-lg sm:w-full">
          <div class="bg-white px-4 pt-5 pb-4 sm:p-6 sm:pb-4">
            <h3 class="text-lg leading-6 font-medium text-gray-900 mb-4">Redenumește Sesiunea</h3>
            <input
                v-model="newTitle"
                type="text"
                class="mt-1 block w-full border border-gray-300 rounded-md px-3 py-2 focus:outline-none focus:ring-primary-500 focus:border-primary-500"
                placeholder="Introdu noul titlu..."
                @keyup.enter="saveEdit"
                @keyup.escape="cancelEdit"
            />
          </div>
          <div class="bg-gray-50 px-4 py-3 sm:px-6 sm:flex sm:flex-row-reverse">
            <button
                @click="saveEdit"
                :disabled="isUpdating"
                class="w-full inline-flex justify-center rounded-md border border-transparent shadow-sm px-4 py-2 bg-primary-600 text-base font-medium text-white hover:bg-primary-700 focus:outline-none sm:ml-3 sm:w-auto sm:text-sm disabled:opacity-50"
            >
              {{ isUpdating ? 'Salvez...' : 'Salvează' }}
            </button>
            <button
                @click="cancelEdit"
                class="mt-3 w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none sm:mt-0 sm:ml-3 sm:w-auto sm:text-sm"
            >
              Anulează
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Delete Confirmation Modal -->
    <div v-if="sessionToDelete" class="fixed inset-0 z-50 overflow-y-auto" aria-labelledby="modal-title" role="dialog" aria-modal="true">
      <div class="flex items-end justify-center min-h-screen pt-4 px-4 pb-20 text-center sm:block sm:p-0">
        <div class="fixed inset-0 bg-gray-500 bg-opacity-75 transition-opacity" @click="cancelDelete"></div>
        <div class="inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-lg sm:w-full">
          <div class="bg-white px-4 pt-5 pb-4 sm:p-6 sm:pb-4">
            <div class="flex items-start">
              <div class="mx-auto flex-shrink-0 flex items-center justify-center h-12 w-12 rounded-full bg-red-100 sm:mx-0 sm:h-10 sm:w-10">
                <ExclamationTriangleIcon class="h-6 w-6 text-red-600" />
              </div>
              <div class="mt-3 text-center sm:mt-0 sm:ml-4 sm:text-left">
                <h3 class="text-lg leading-6 font-medium text-gray-900">Șterge Sesiunea</h3>
                <div class="mt-2">
                  <p class="text-sm text-gray-500">
                    Ești sigur că vrei să ștergi sesiunea "{{ sessionToDelete.title }}"? Această acțiune nu poate fi anulată.
                  </p>
                </div>
              </div>
            </div>
          </div>
          <div class="bg-gray-50 px-4 py-3 sm:px-6 sm:flex sm:flex-row-reverse">
            <button
                @click="deleteSession"
                :disabled="isDeleting"
                class="w-full inline-flex justify-center rounded-md border border-transparent shadow-sm px-4 py-2 bg-red-600 text-base font-medium text-white hover:bg-red-700 focus:outline-none sm:ml-3 sm:w-auto sm:text-sm disabled:opacity-50"
            >
              {{ isDeleting ? 'Șterg...' : 'Șterge' }}
            </button>
            <button
                @click="cancelDelete"
                class="mt-3 w-full inline-flex justify-center rounded-md border border-gray-300 shadow-sm px-4 py-2 bg-white text-base font-medium text-gray-700 hover:bg-gray-50 focus:outline-none sm:mt-0 sm:ml-3 sm:w-auto sm:text-sm"
            >
              Anulează
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import {onMounted, ref, onUnmounted} from 'vue'
import {PencilIcon, TrashIcon, ExclamationTriangleIcon} from '@heroicons/vue/24/outline'
import {chatAPI, type ChatSession} from '../services/api'
import ChatInterface from './ChatInterface.vue'

const sessions = ref<ChatSession[]>([])
const activeSessionId = ref<string | null>(null)

// Sidebar resize state
const sidebarWidth = ref(256) // Default 256px (w-64)
const isResizing = ref(false)
const minWidth = 200
const maxWidth = 600

// Edit session state
const editingSession = ref<ChatSession | null>(null)
const newTitle = ref('')
const isUpdating = ref(false)

// Delete session state
const sessionToDelete = ref<ChatSession | null>(null)
const isDeleting = ref(false)

// Load chat sessions on mount
onMounted(async () => {
  try {
    const response = await chatAPI.getChatSessions()
    sessions.value = response.sessions

    // If no active session and there are existing sessions, select the first one
    if (!activeSessionId.value && sessions.value.length > 0) {
      activeSessionId.value = sessions.value[0].session_id
    }
    // If no sessions exist, create a new one
    else if (!activeSessionId.value && sessions.value.length === 0) {
      createNewSession()
    }
  } catch (error) {
    console.error('Failed to load chat sessions:', error)
    // If API fails, still create a new session so user can chat
    createNewSession()
  }
})

// Load a specific session
async function loadSession(sessionId: string) {
  activeSessionId.value = sessionId
}

// Create a new chat session
function createNewSession() {
  const newSessionId = 'session-' + Date.now()
  sessions.value.unshift({
    session_id: newSessionId,
    title: 'New Session',
    persona: 'elev',
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    message_count: 0
  })
  activeSessionId.value = newSessionId
}

// Format date with proper timezone handling
function formatDate(dateString: string) {
  const date = new Date(dateString)
  // Check if the date string includes timezone info
  if (!dateString.includes('Z') && !dateString.includes('+') && !dateString.includes('-', 10)) {
    // If no timezone info, treat as UTC
    return new Date(dateString + 'Z').toLocaleString()
  }
  // If timezone info is present, use as is
  return date.toLocaleString()
}

// === EDIT SESSION FUNCTIONS ===

// Start editing a session
function startEditSession(session: ChatSession) {
  editingSession.value = session
  newTitle.value = session.title || ''
}

// Save edit
async function saveEdit() {
  if (!editingSession.value || !newTitle.value.trim()) return

  isUpdating.value = true
  try {
    await chatAPI.updateSessionTitle(editingSession.value.session_id, newTitle.value.trim())
    
    // Update local session
    const sessionIndex = sessions.value.findIndex(s => s.session_id === editingSession.value!.session_id)
    if (sessionIndex !== -1) {
      sessions.value[sessionIndex].title = newTitle.value.trim()
      sessions.value[sessionIndex].updated_at = new Date().toISOString()
    }
    
    // Close modal
    editingSession.value = null
    newTitle.value = ''
  } catch (error) {
    console.error('Failed to update session title:', error)
    alert('Nu am putut actualiza titlul. Te rugăm să încerci din nou.')
  } finally {
    isUpdating.value = false
  }
}

// Cancel edit
function cancelEdit() {
  editingSession.value = null
  newTitle.value = ''
}

// === DELETE SESSION FUNCTIONS ===

// Show delete confirmation
function confirmDeleteSession(session: ChatSession) {
  sessionToDelete.value = session
}

// Delete session
async function deleteSession() {
  if (!sessionToDelete.value) return

  isDeleting.value = true
  try {
    await chatAPI.deleteSession(sessionToDelete.value.session_id)
    
    // Remove from local list
    const sessionIndex = sessions.value.findIndex(s => s.session_id === sessionToDelete.value!.session_id)
    if (sessionIndex !== -1) {
      sessions.value.splice(sessionIndex, 1)
    }
    
    // If deleted session was active, switch to another session or create new
    if (activeSessionId.value === sessionToDelete.value.session_id) {
      if (sessions.value.length > 0) {
        activeSessionId.value = sessions.value[0].session_id
      } else {
        createNewSession()
      }
    }
    
    // Close modal
    sessionToDelete.value = null
  } catch (error) {
    console.error('Failed to delete session:', error)
    alert('Nu am putut șterge sesiunea. Te rugăm să încerci din nou.')
  } finally {
    isDeleting.value = false
  }
}

// Cancel delete
function cancelDelete() {
  sessionToDelete.value = null
}

// === SIDEBAR RESIZE FUNCTIONS ===

// Start resizing
function startResize(event: MouseEvent) {
  isResizing.value = true
  document.addEventListener('mousemove', handleResize)
  document.addEventListener('mouseup', stopResize)
  // Prevent text selection while resizing
  document.body.style.userSelect = 'none'
  event.preventDefault()
}

// Handle resize
function handleResize(event: MouseEvent) {
  if (!isResizing.value) return
  
  const newWidth = event.clientX
  
  // Constrain width to min/max bounds
  if (newWidth >= minWidth && newWidth <= maxWidth) {
    sidebarWidth.value = newWidth
  } else if (newWidth < minWidth) {
    sidebarWidth.value = minWidth
  } else if (newWidth > maxWidth) {
    sidebarWidth.value = maxWidth
  }
}

// Stop resizing
function stopResize() {
  isResizing.value = false
  document.removeEventListener('mousemove', handleResize)
  document.removeEventListener('mouseup', stopResize)
  // Restore text selection
  document.body.style.userSelect = ''
}

// Cleanup event listeners on unmount
onUnmounted(() => {
  if (isResizing.value) {
    stopResize()
  }
})
</script>

<style scoped>
/* Add any custom styles here */
</style>
