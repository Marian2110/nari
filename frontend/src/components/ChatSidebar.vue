<template>
  <div class="flex h-full">
    <!-- Sidebar for Chat Sessions -->
    <aside class="w-64 bg-gray-800 text-white flex-shrink-0">
      <div class="h-full flex flex-col">
        <div class="p-4 text-lg font-semibold border-b border-gray-700">
          Chat Sessions
        </div>
        <ul class="flex-1 overflow-y-auto">
          <li v-for="session in sessions" :key="session.session_id" class="border-b border-gray-700">
            <button
                @click="loadSession(session.session_id)"
                :class="[
                'w-full text-left p-3 hover:bg-gray-700',
                activeSessionId === session.session_id ? 'bg-gray-700 border-l-4 border-primary-500' : ''
              ]"
            >
              <div class="font-medium truncate">
                {{ session.title || 'Unnamed Session' }}
              </div>
              <div class="text-sm text-gray-400">
                {{ formatDate(session.updated_at) }}
              </div>
            </button>
          </li>
        </ul>
        <div class="p-4 border-t border-gray-700">
          <button @click="createNewSession"
                  class="w-full bg-primary-600 hover:bg-primary-700 text-white px-3 py-2 rounded">
            New Chat Session
          </button>
        </div>
      </div>
    </aside>

    <!-- Main Content -->
    <main class="flex-1 flex flex-col">
      <ChatInterface v-if="activeSessionId" :sessionId="activeSessionId"/>
      <div v-else class="flex items-center justify-center h-full">
        <p class="text-xl text-gray-600">Select or start a new chat session</p>
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import {onMounted, ref} from 'vue'
import {chatAPI, type ChatSession} from '../services/api'
import ChatInterface from './ChatInterface.vue'

const sessions = ref<ChatSession[]>([])
const activeSessionId = ref<string | null>(null)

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

// Format date
function formatDate(dateString: string) {
  const date = new Date(dateString)
  return date.toLocaleString()
}
</script>

<style scoped>
/* Add any custom styles here */
</style>
