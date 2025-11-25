<template>
  <div class="flex flex-col h-full bg-transparent">
    <!-- Header -->
    <header class="bg-white shadow-sm border-b border-gray-200 px-6 py-4 flex-shrink-0">
      <div class="flex items-center justify-between">
        <div class="flex flex-col items-center space-y-2 sm:flex-row sm:items-center sm:space-y-0 sm:space-x-3">
          <NaradaLogo size="100px" />
          <div class="text-center sm:text-left">
            <h1 class="text-lg font-semibold text-gray-900">Asistent Educațional</h1>
            <p class="text-sm text-gray-600">Powered by AI pentru învățare personalizată</p>
          </div>
        </div>

        <!-- Persona Display (for existing conversations) -->
        <div class="flex items-center space-x-4" v-if="messages.length > 0">
          <div class="flex items-center space-x-2">
            <label class="text-sm font-medium text-gray-700">Persona:</label>
            <span class="px-3 py-2 bg-gray-100 border border-gray-300 rounded-md text-sm font-medium text-gray-700">
              {{ getPersonaDisplayName(currentPersona) }}
            </span>
          </div>

        </div>
      </div>
    </header>

    <!-- Chat Messages -->
    <div class="flex-1 overflow-y-auto px-6 py-4" ref="messagesContainer">
      <div class="max-w-4xl mx-auto space-y-4">
        <!-- Welcome Message with Persona Selector -->
        <div v-if="messages.length === 0" class="text-center py-16">
          <div class="flex justify-center mb-6">
            <NaradaLogo size="150px" />
          </div>
          <h3 class="text-2xl font-bold text-gray-900 mb-3">
            Bun venit!
          </h3>
          <p class="text-gray-600 max-w-lg mx-auto mb-8 text-lg">
            Asistentul tău educațional inteligent, gata să te ajute cu orice întrebare.
          </p>
          
          <!-- Persona Selector -->
          <div class="max-w-md mx-auto">
            <h4 class="text-lg font-semibold text-gray-800 mb-4">
              Cu cine vorbesc astăzi?
            </h4>
            <div class="grid grid-cols-1 gap-3">
              <label 
                v-for="persona in [{ id: 'elev', name: 'Elev', icon: '🎓', desc: 'Sunt un elev și am nevoie de ajutor cu lecțiile' }, 
                                  { id: 'profesor', name: 'Profesor', icon: '👨‍🏫', desc: 'Sunt profesor și caut resurse educaționale' }, 
                                  { id: 'parinte', name: 'Părinte', icon: '👨‍👩‍👧‍👦', desc: 'Sunt părinte și vreau să ajut copilul meu' }]"
                :key="persona.id"
                :for="persona.id"
                class="relative cursor-pointer"
              >
                <input 
                  :id="persona.id"
                  v-model="selectedPersona" 
                  :value="persona.id" 
                  type="radio" 
                  name="persona" 
                  class="sr-only"
                />
                <div :class="[
                  'flex items-center p-4 border-2 rounded-xl transition-all duration-200',
                  selectedPersona === persona.id 
                    ? 'border-primary-500 bg-primary-50 shadow-md transform scale-105' 
                    : 'border-gray-200 bg-white hover:border-primary-300 hover:bg-primary-25'
                ]">
                  <div class="text-2xl mr-4">{{ persona.icon }}</div>
                  <div class="flex-1 text-left">
                    <div :class="[
                      'font-semibold',
                      selectedPersona === persona.id ? 'text-primary-700' : 'text-gray-900'
                    ]">
                      {{ persona.name }}
                    </div>
                    <div :class="[
                      'text-sm mt-1',
                      selectedPersona === persona.id ? 'text-primary-600' : 'text-gray-500'
                    ]">
                      {{ persona.desc }}
                    </div>
                  </div>
                  <div v-if="selectedPersona === persona.id" class="text-primary-500">
                    <svg class="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
                      <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd" />
                    </svg>
                  </div>
                </div>
              </label>
            </div>
          </div>
        </div>

        <!-- Messages -->
        <div
            v-for="(message, index) in messages"
            :key="index"
            :class="[
            'flex',
            message.role === 'user' ? 'justify-end' : 'justify-start'
          ]"
        >
          <div
              :class="[
              'max-w-3xl rounded-lg px-4 py-3',
              message.role === 'user'
                ? 'bg-primary-600 text-white'
                : 'bg-white border border-gray-200 text-gray-900'
            ]"
          >
            <div v-if="message.role === 'assistant'" class="flex items-start space-x-2">
              <div class="w-6 h-6 bg-primary-100 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
                <span class="text-xs font-medium text-primary-600">N</span>
              </div>
              <div class="flex-1">
                <div v-html="formatMessage(message.content)" class="prose prose-sm max-w-none"></div>
                <div v-if="message.sources && message.sources.length > 0" class="mt-3 pt-3 border-t border-gray-100">
                  <p class="text-xs font-medium text-gray-500 mb-2">Surse:</p>
                  <div class="flex flex-wrap gap-1">
                    <button
                        v-for="(source, idx) in message.sources"
                        :key="idx"
                        @click="showSourceModal(source)"
                        class="inline-flex items-center px-2 py-1 rounded-full text-xs bg-primary-50 text-primary-700 hover:bg-primary-100 transition-colors cursor-pointer"
                        :style="{ backgroundColor: '#fdf2f8 !important', color: '#9B2577 !important' }"
                        :title="`Click pentru a vedea conținutul din ${source.filename || 'document'}`"
                    >
                      <DocumentIcon class="w-3 h-3 mr-1"/>
                      {{ source.filename || `Document ${idx + 1}` }}
                    </button>
                  </div>
                </div>
                <!-- Message Feedback -->
                <MessageFeedback 
                  v-if="message.id"
                  :key="message.id"
                  :message-id="message.id"
                />
              </div>
            </div>
            <div v-else class="relative group">
              <div v-if="!isEditingLastMessage || !isLastUserMessage(index)" class="flex items-start justify-between">
                <div class="flex-1">{{ message.content }}</div>
                <button
                  v-if="message.role === 'user' && isLastUserMessage(index) && messages.length > 0"
                  @click="startEditLastMessage(message.content)"
                  class="opacity-0 group-hover:opacity-100 transition-all duration-200 ml-3 px-2 py-1 text-xs font-medium text-gray-500 hover:text-white hover:bg-gray-600 rounded-md border border-gray-300 hover:border-gray-600"
                  title="Editează mesajul"
                >
                  <svg class="w-3 h-3 mr-1 inline" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"></path>
                  </svg>
                  Edit
                </button>
              </div>
              
              <!-- Edit mode -->
              <div v-if="isEditingLastMessage && isLastUserMessage(index)" class="mt-3 p-4 bg-gray-50 rounded-lg border border-gray-200">
                <textarea
                  v-model="editedMessage"
                  class="w-full p-3 border-0 bg-transparent text-gray-900 placeholder-gray-500 resize-none focus:outline-none text-base leading-relaxed"
                  :rows="Math.max(3, Math.ceil(editedMessage.length / 70))"
                  placeholder="Editează mesajul..."
                  :style="{ color: '#111827 !important', backgroundColor: 'transparent !important' }"
                  @keydown.enter.prevent="saveEditedMessage"
                  @keydown.escape.prevent="cancelEdit"
                  autofocus
                ></textarea>
                <div class="flex items-center justify-between pt-3 mt-3 border-t border-gray-200">
                  <div class="text-xs text-gray-500">
                    Apasă Enter pentru salvare, Escape pentru anulare
                  </div>
                  <div class="flex space-x-2">
                    <button
                      @click="cancelEdit"
                      class="px-3 py-1.5 text-gray-600 hover:text-gray-800 text-sm transition-colors"
                    >
                      ✕ Anulează
                    </button>
                    <button
                      @click="saveEditedMessage"
                      :disabled="!editedMessage.trim()"
                      class="px-3 py-1.5 bg-primary-600 text-white text-sm rounded hover:bg-primary-700 disabled:opacity-50 transition-colors"
                      :style="{ backgroundColor: '#9B2577 !important' }"
                    >
                      ✓ Salvează
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Streaming Message -->
        <div v-if="isStreaming" class="flex justify-start">
          <div class="max-w-3xl bg-white border border-gray-200 rounded-lg px-4 py-3">
            <div class="flex items-start space-x-2">
              <div class="w-6 h-6 bg-primary-100 rounded-full flex items-center justify-center flex-shrink-0 mt-0.5">
                <span class="text-xs font-medium text-primary-600">N</span>
              </div>
              <div class="flex-1">
                <div v-html="formatMessage(streamingMessage)" class="prose prose-sm max-w-none"></div>
                <div class="flex items-center justify-between mt-3">
                  <div class="flex items-center space-x-1">
                    <div class="w-2 h-2 bg-primary-400 rounded-full animate-pulse"></div>
                    <div class="w-2 h-2 bg-primary-400 rounded-full animate-pulse" style="animation-delay: 0.2s;"></div>
                    <div class="w-2 h-2 bg-primary-400 rounded-full animate-pulse" style="animation-delay: 0.4s;"></div>
                    <span class="text-xs text-gray-500 ml-3">Se generează...</span>
                  </div>
                  <div class="ml-6">
                    <button
                    @click="stopGeneration"
                    class="inline-flex items-center px-3 py-1.5 border border-red-200 text-xs font-medium rounded-md text-red-700 bg-red-50 hover:bg-red-100 hover:border-red-300 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-1 transition-all duration-200"
                  >
                    <XMarkIcon class="w-3 h-3 mr-1.5" />
                    Oprește
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Input Area -->
    <div class="bg-white border-t border-gray-200 px-6 py-4 flex-shrink-0">
      <div class="max-w-4xl mx-auto">
        <form @submit.prevent="sendMessage" class="flex space-x-4">
          <div class="flex-1">
            <textarea
                v-model="newMessage"
                :disabled="isStreaming"
                placeholder="Scrie întrebarea ta aici..."
                rows="1"
                class="block w-full rounded-lg border-gray-300 shadow-sm focus:border-primary-500 focus:ring-primary-500 resize-none bg-white text-gray-900 placeholder-gray-500"
                @keydown.enter.prevent="handleEnterKey"
                ref="messageInput"
                :style="{ color: '#111827 !important', backgroundColor: '#ffffff !important' }"
            ></textarea>
          </div>
          <button
              type="submit"
              :disabled="!newMessage.trim() || isStreaming"
              class="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-lg shadow-sm text-white bg-primary-600 hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <PaperAirplaneIcon v-if="!isStreaming" class="w-4 h-4"/>
            <ArrowPathIcon v-else class="w-4 h-4 animate-spin"/>
          </button>
        </form>
      </div>
    </div>
    
    <!-- Source Modal -->
    <div v-if="showModal" class="fixed inset-0 bg-gray-600 bg-opacity-50 overflow-y-auto h-full w-full z-50" @click="hideSourceModal">
      <div class="relative top-20 mx-auto p-5 border w-11/12 md:w-3/4 lg:w-1/2 shadow-lg rounded-md bg-white" @click.stop>
        <div class="mt-3">
          <div class="flex items-center justify-between mb-4">
            <h3 class="text-lg font-medium text-gray-900">Conținut din Document</h3>
            <button @click="hideSourceModal" class="text-gray-400 hover:text-gray-600">
              <XMarkIcon class="w-6 h-6" />
            </button>
          </div>
          
          <div v-if="selectedSource" class="space-y-4">
            <div class="border-b border-gray-200 pb-2">
              <div class="flex items-center space-x-2 mb-2">
                <DocumentIcon class="w-5 h-5 text-primary-600" />
                <h4 class="font-medium text-gray-900">{{ selectedSource.filename }}</h4>
              </div>
              <div class="flex items-center space-x-4 text-sm text-gray-500">
                <span v-if="selectedSource.score" class="inline-flex items-center px-2 py-1 rounded-full text-xs bg-green-100 text-green-800">
                  Relevanță: {{ Math.round(selectedSource.score * 100) }}%
                </span>
              </div>
            </div>
            
            <div class="bg-gray-50 rounded-lg p-4 max-h-96 overflow-y-auto">
              <h5 class="text-sm font-medium text-gray-700 mb-2">Fragment de text:</h5>
              <div class="text-sm text-gray-900 leading-relaxed whitespace-pre-wrap">{{ selectedSource.content }}</div>
            </div>
            
            <div class="flex justify-end space-x-3">
              <button
                @click="downloadSourceDocument"
                class="inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500"
                :style="{ color: '#374151 !important', backgroundColor: '#ffffff !important' }"
              >
                <ArrowDownTrayIcon class="w-4 h-4 mr-2" />
                Descarcă Documentul
              </button>
              <button
                @click="hideSourceModal"
                class="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-primary-600 hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500"
              >
                Închide
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import {nextTick, onMounted, ref, watch} from 'vue'
import {ArrowDownTrayIcon, ArrowPathIcon, DocumentIcon, PaperAirplaneIcon, XMarkIcon} from '@heroicons/vue/24/outline'
import {chatAPI, documentsAPI, type ChatMessage, type ChatMessageWithSources, type ChatRequest, type DocumentSource} from '../services/api'
import {v4 as uuidv4} from 'uuid'
import NaradaLogo from './NaradaLogo.vue'
import MessageFeedback from './MessageFeedback.vue'

// Props
interface Props {
  sessionId?: string
}

const props = withDefaults(defineProps<Props>(), {
  sessionId: ''
})

// Reactive data
const messages = ref<ChatMessageWithSources[]>([])
const newMessage = ref('')
const isStreaming = ref(false)
const streamingMessage = ref('')
const selectedPersona = ref<'elev' | 'profesor' | 'parinte'>('elev')
const currentPersona = ref<'elev' | 'profesor' | 'parinte' | null>(null) // For existing sessions
const currentSessionId = ref<string>('')
const messagesContainer = ref<HTMLElement>()
const messageInput = ref<HTMLTextAreaElement>()
const isEditingLastMessage = ref(false)
const editedMessage = ref('')
const abortController = ref<AbortController | null>(null)
const currentStreamingSources = ref<DocumentSource[]>([])

// Modal state
const showModal = ref(false)
const selectedSource = ref<DocumentSource | null>(null)

// Initialize session
onMounted(() => {
  currentSessionId.value = props.sessionId || uuidv4()
  if (props.sessionId) {
    loadSessionMessages(props.sessionId)
  }
})

// Watch for session changes
watch(() => props.sessionId, (newSessionId) => {
  if (newSessionId) {
    currentSessionId.value = newSessionId
    loadSessionMessages(newSessionId)
  } else {
    currentSessionId.value = uuidv4()
    messages.value = []
  }
})

// Get persona display name
const getPersonaDisplayName = (persona: string | null): string => {
  const displayNames = {
    'elev': 'Elev',
    'profesor': 'Profesor', 
    'parinte': 'Părinte'
  }
  return displayNames[persona as keyof typeof displayNames] || 'Necunoscut'
}

// Check if this is the last user message
const isLastUserMessage = (index: number): boolean => {
  // Find the last user message in the array
  for (let i = messages.value.length - 1; i >= 0; i--) {
    if (messages.value[i].role === 'user') {
      return i === index
    }
  }
  return false
}

// Load session messages
const loadSessionMessages = async (sessionId: string) => {
  try {
    const response = await chatAPI.getSessionMessages(sessionId)
    // Set current persona from session data
    currentPersona.value = response.persona
    messages.value = response.messages.map((msg: ChatMessage): ChatMessageWithSources => ({
      id: msg.id,
      role: msg.role,
      content: msg.content,
      sources: [] // Sources are not included in basic message loading
    }))
    await scrollToBottom()
  } catch (error) {
    console.error('Failed to load session messages:', error)
    messages.value = []
    currentPersona.value = null
  }
}

// Format message content (simple markdown to HTML)  
const formatMessage = (content: string) => {
  return content
      .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.*?)\*/g, '<em>$1</em>')
      .replace(/\n/g, '<br>')
}

// Auto-resize textarea
const handleEnterKey = (event: KeyboardEvent) => {
  if (!event.shiftKey) {
    sendMessage()
  }
}

// Scroll to bottom
const scrollToBottom = async () => {
  await nextTick()
  if (messagesContainer.value) {
    messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
  }
}

// Modal functions
const showSourceModal = (source: DocumentSource) => {
  selectedSource.value = source
  showModal.value = true
}

const hideSourceModal = () => {
  showModal.value = false
  selectedSource.value = null
}

const downloadSourceDocument = async () => {
  if (!selectedSource.value?.filename) {
    console.error('No filename available for download')
    return
  }
  
  try {
  // Use the explicit original document download method
  const blob = await documentsAPI.downloadOriginalDocument(selectedSource.value.filename)
    
    // Create download link
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = selectedSource.value.filename
    document.body.appendChild(link)
    link.click()
    
    // Cleanup
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
  } catch (error) {
    console.error('Failed to download document:', error)
    alert('Nu am putut descărca documentul. Te rugăm să încerci din nou.')
  }
}

// Stop generation
const stopGeneration = () => {
  if (abortController.value) {
    abortController.value.abort()
  }
  
  // Save the partial response immediately for display
  if (streamingMessage.value.trim()) {
    const assistantMessage: ChatMessageWithSources = {
      role: 'assistant',
      content: streamingMessage.value + ' (Răspuns întrerupt)'
    }
    
    // Include sources if available
    if (currentStreamingSources.value.length > 0) {
      assistantMessage.sources = currentStreamingSources.value
    }
    
    messages.value.push(assistantMessage)
  }
  
  // Reset streaming state
  isStreaming.value = false
  streamingMessage.value = ''
  currentStreamingSources.value = []
  abortController.value = null
  scrollToBottom()
}

// Edit last message functions
const startEditLastMessage = (content: string) => {
  isEditingLastMessage.value = true
  editedMessage.value = content
}

const cancelEdit = () => {
  isEditingLastMessage.value = false
  editedMessage.value = ''
}

const saveEditedMessage = async () => {
  if (!editedMessage.value.trim()) return
  
  // Find the last user message
  let lastUserMessageIndex = -1
  for (let i = messages.value.length - 1; i >= 0; i--) {
    if (messages.value[i].role === 'user') {
      lastUserMessageIndex = i
      break
    }
  }
  
  if (lastUserMessageIndex >= 0) {
    messages.value[lastUserMessageIndex].content = editedMessage.value.trim()
    
    // Remove any assistant responses that come after the last user message
    messages.value = messages.value.slice(0, lastUserMessageIndex + 1)
    
    // Reset edit state
    isEditingLastMessage.value = false
    editedMessage.value = ''
    
    // Re-send the conversation with the edited message
    const request: ChatRequest = {
      messages: messages.value,
      persona: currentPersona.value || selectedPersona.value
    }

    isStreaming.value = true
    streamingMessage.value = ''
    currentStreamingSources.value = []
    abortController.value = new AbortController()

    try {
      await chatAPI.streamChat(
          request,
          // onMessage
          (data) => {
            // Store sources if received (early or at completion)
            if (data.sources && Array.isArray(data.sources)) {
              currentStreamingSources.value = data.sources
            }
            
            if (data.text) {
              streamingMessage.value += data.text
              scrollToBottom()
            }

            if (data.done) {
              const assistantMessage: ChatMessageWithSources = {
                id: data.message_id, // Use message_id from streaming
                role: 'assistant',
                content: streamingMessage.value
              }

              if (data.sources && Array.isArray(data.sources)) {
                assistantMessage.sources = data.sources
              }


              messages.value.push(assistantMessage)
              streamingMessage.value = ''
              isStreaming.value = false
              abortController.value = null
              scrollToBottom()
            }
          },
        // onError
        (error: unknown) => {
          console.error('Chat error:', error)
          // Don't show error message if stream was manually aborted
          if (error instanceof Error && error.name !== 'AbortError') {
            const errorMessage: ChatMessage = {
              role: 'assistant',
              content: 'A apărut o eroare în procesarea mesajului editat. Te rugăm să încerci din nou.'
            }
            messages.value.push(errorMessage)
          }
          isStreaming.value = false
          streamingMessage.value = ''
          abortController.value = null
          scrollToBottom()
        },
          // onComplete
          () => {
            isStreaming.value = false
            abortController.value = null
            scrollToBottom()
          },
          currentSessionId.value,
          abortController.value?.signal
      )
    } catch (error) {
      console.error('Failed to send edited message:', error)
      const errorMessage: ChatMessage = {
        role: 'assistant',
        content: 'Nu am putut trimite mesajul editat. Verifică conexiunea și încearcă din nou.'
      }
      messages.value.push(errorMessage)
      isStreaming.value = false
      streamingMessage.value = ''
      abortController.value = null
      scrollToBottom()
    }
  }
}

// Send message
const sendMessage = async () => {
  if (!newMessage.value.trim() || isStreaming.value) return

  const userMessage: ChatMessage = {
    role: 'user',
    content: newMessage.value.trim()
  }

  messages.value.push(userMessage)
  newMessage.value = ''

  await scrollToBottom()

  // Set current persona if this is the first message (new conversation)
  if (messages.value.length === 1) {
    currentPersona.value = selectedPersona.value
  }

  const request: ChatRequest = {
    messages: messages.value,
    persona: selectedPersona.value
  }

  isStreaming.value = true
  streamingMessage.value = ''
  currentStreamingSources.value = []
  abortController.value = new AbortController()

  try {
    await chatAPI.streamChat(
        request,
        // onMessage
        (data) => {
          // Store sources if received (early or at completion)
          if (data.sources && Array.isArray(data.sources)) {
            currentStreamingSources.value = data.sources
          }
          
          if (data.text) {
            streamingMessage.value += data.text
            scrollToBottom()
          }

          if (data.done) {
            const assistantMessage: ChatMessageWithSources = {
              id: data.message_id, // Use message_id from streaming
              role: 'assistant',
              content: streamingMessage.value
            }

            if (data.sources && Array.isArray(data.sources)) {
              assistantMessage.sources = data.sources
              currentStreamingSources.value = data.sources // Store for potential manual stop
            }


            messages.value.push(assistantMessage)
            streamingMessage.value = ''
            isStreaming.value = false
            currentStreamingSources.value = [] // Clear after successful completion
            abortController.value = null
            scrollToBottom()
          }
        },
        // onError
        (error: unknown) => {
          console.error('Chat error:', error)
          // Don't show error message if stream was manually aborted
          if (typeof error === 'object' && error !== null && 'name' in error && (error as { name: string }).name !== 'AbortError') {
            const errorMessage: ChatMessage = {
              role: 'assistant',
              content: 'A apărut o eroare în procesarea mesajului. Te rugăm să încerci din nou.'
            }
            messages.value.push(errorMessage)
          }
          isStreaming.value = false
          streamingMessage.value = ''
          abortController.value = null
          scrollToBottom()
        },
        // onComplete
        () => {
          isStreaming.value = false
          abortController.value = null
          scrollToBottom()
        },
        currentSessionId.value,
        abortController.value?.signal
    )
  } catch (error) {
    console.error('Failed to send message:', error)
    const errorMessage: ChatMessage = {
      role: 'assistant',
      content: 'Nu am putut trimite mesajul. Verifică conexiunea și încearcă din nou.'
    }
    messages.value.push(errorMessage)
    isStreaming.value = false
    streamingMessage.value = ''
    abortController.value = null
    scrollToBottom()
  }
}
</script>

<style scoped>
.prose h1, .prose h2, .prose h3, .prose h4, .prose h5, .prose h6 {
  margin-top: 0.5rem;
  margin-bottom: 0.5rem;
}

.prose p {
  margin-top: 0.25rem;
  margin-bottom: 0.25rem;
}

.prose ul, .prose ol {
  margin-top: 0.25rem;
  margin-bottom: 0.25rem;
}

/* Force colors for Dark Reader compatibility */
textarea, input[type="text"], input[type="search"] {
  background-color: #ffffff !important;
  color: #111827 !important;
}

textarea::placeholder, input::placeholder {
  color: #6b7280 !important;
  opacity: 1 !important;
}

/* Fix modal backgrounds */
.bg-white {
  background-color: #ffffff !important;
}

/* Ensure proper text colors in messages */
.text-gray-900 {
  color: #111827 !important;
}

.text-white {
  color: #ffffff !important;
}

/* Fix white buttons with gray text for Dark Reader */
button.bg-white, 
button[class*="bg-white"],
button.text-gray-700 {
  background-color: #ffffff !important;
  color: #374151 !important;
}

/* Fix edit/cancel buttons */
button.bg-gray-300 {
  background-color: #d1d5db !important;
  color: #374151 !important;
}

/* Ensure primary buttons stay correct */
button.bg-primary-600,
button[class*="bg-primary"] {
  color: #ffffff !important;
}

/* Fix primary light buttons (sources) - using Narada brand colors */
.bg-primary-50 {
  background-color: #fdf2f8 !important;
}

.text-primary-700 {
  color: #9B2577 !important;
}

button.bg-primary-50 {
  background-color: #fdf2f8 !important;
  color: #9B2577 !important;
}

/* Target sources buttons specifically */
button.bg-primary-50.text-primary-700 {
  background-color: #fdf2f8 !important;
  color: #9B2577 !important;
}

/* Target inline-flex buttons with bg-primary-50 */
button.inline-flex.bg-primary-50 {
  background-color: #fdf2f8 !important;
  color: #9B2577 !important;
}

/* Additional hover state fix */
button.bg-primary-50:hover,
button.bg-primary-50.hover\:bg-primary-100:hover {
  background-color: #fce7f3 !important;
  color: #9B2577 !important;
}

/* Fix Stop button specifically */
button:has(.w-3.h-3) {
  background-color: #ffffff !important;
  color: #374151 !important;
}
</style>
