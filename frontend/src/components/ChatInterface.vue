<template>
  <div class="flex flex-col h-full bg-gray-50">
    <!-- Header -->
    <header class="bg-white shadow-sm border-b border-gray-200 px-6 py-4 flex-shrink-0">
      <div class="flex items-center justify-between">
        <div class="flex items-center space-x-3">
          <div class="w-8 h-8 bg-primary-600 rounded-full flex items-center justify-center">
            <ChatBubbleLeftRightIcon class="w-5 h-5 text-white"/>
          </div>
          <div>
            <h1 class="text-xl font-semibold text-gray-900">Narada Chatbot</h1>
            <p class="text-sm text-gray-500">Asistent educațional inteligent</p>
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

          <div class="flex items-center space-x-2">
            <label class="text-sm font-medium text-gray-700">RAG:</label>
            <input
                v-model="useRag"
                type="checkbox"
                class="rounded border-gray-300 text-primary-600 focus:ring-primary-500"
            />
          </div>
        </div>
      </div>
    </header>

    <!-- Chat Messages -->
    <div class="flex-1 overflow-y-auto px-6 py-4" ref="messagesContainer">
      <div class="max-w-4xl mx-auto space-y-4">
        <!-- Welcome Message with Persona Selector -->
        <div v-if="messages.length === 0" class="text-center py-16">
          <div class="w-20 h-20 bg-primary-100 rounded-full flex items-center justify-center mx-auto mb-6">
            <ChatBubbleLeftRightIcon class="w-10 h-10 text-primary-600"/>
          </div>
          <h3 class="text-2xl font-bold text-gray-900 mb-3">
            Bun venit la Narada!
          </h3>
          <p class="text-gray-600 max-w-lg mx-auto mb-8 text-lg">
            Asistentul tău educațional inteligent, gata să te ajute cu orice întrebare.
          </p>
          
          <!-- Persona Selector -->
          <div class="max-w-md mx-auto">
            <h4 class="text-lg font-semibold text-gray-800 mb-4">
              Cu cine vorbești astăzi?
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
            
            <!-- RAG Option -->
            <div class="mt-6 p-4 bg-gray-50 rounded-lg">
              <label class="flex items-center cursor-pointer">
                <input
                  v-model="useRag"
                  type="checkbox"
                  class="rounded border-gray-300 text-primary-600 focus:ring-primary-500 mr-3"
                />
                <div class="flex-1">
                  <div class="font-medium text-gray-900">Folosește documentele încărcate</div>
                  <div class="text-sm text-gray-600">Răspunsurile vor fi bazate pe materialele educaționale disponibile</div>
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
                        :title="`Click pentru a vedea conținutul din ${source.filename || 'document'}`"
                    >
                      <DocumentIcon class="w-3 h-3 mr-1"/>
                      {{ source.filename || `Document ${idx + 1}` }}
                    </button>
                  </div>
                </div>
              </div>
            </div>
            <div v-else>
              {{ message.content }}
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
                <div class="flex items-center space-x-1 mt-2">
                  <div class="w-2 h-2 bg-primary-400 rounded-full animate-pulse"></div>
                  <div class="w-2 h-2 bg-primary-400 rounded-full animate-pulse" style="animation-delay: 0.2s;"></div>
                  <div class="w-2 h-2 bg-primary-400 rounded-full animate-pulse" style="animation-delay: 0.4s;"></div>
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
                class="block w-full rounded-lg border-gray-300 shadow-sm focus:border-primary-500 focus:ring-primary-500 resize-none"
                @keydown.enter.prevent="handleEnterKey"
                ref="messageInput"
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
import {ArrowDownTrayIcon, ArrowPathIcon, ChatBubbleLeftRightIcon, DocumentIcon, PaperAirplaneIcon, XMarkIcon} from '@heroicons/vue/24/outline'
import {chatAPI, documentsAPI, type ChatMessage, type ChatRequest} from '../services/api'
import {v4 as uuidv4} from 'uuid'

// Props
interface Props {
  sessionId?: string
}

const props = withDefaults(defineProps<Props>(), {
  sessionId: ''
})

// Reactive data
const messages = ref<(ChatMessage & { sources?: any[] })[]>([])
const newMessage = ref('')
const isStreaming = ref(false)
const streamingMessage = ref('')
const selectedPersona = ref<'elev' | 'profesor' | 'parinte'>('elev')
const currentPersona = ref<'elev' | 'profesor' | 'parinte' | null>(null) // For existing sessions
const useRag = ref(true)
const currentSessionId = ref<string>('')
const messagesContainer = ref<HTMLElement>()
const messageInput = ref<HTMLTextAreaElement>()

// Modal state
const showModal = ref(false)
const selectedSource = ref<any>(null)

// Initialize session
onMounted(() => {
  currentSessionId.value = props.sessionId || uuidv4()
  console.log(currentSessionId.value)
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

// Load session messages
const loadSessionMessages = async (sessionId: string) => {
  try {
    const response = await chatAPI.getSessionMessages(sessionId)
    // Set current persona from session data
    currentPersona.value = response.persona
    messages.value = response.messages.map((msg: any) => ({
      role: msg.role,
      content: msg.content,
      sources: msg.sources || []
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
const showSourceModal = (source: any) => {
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
    const blob = await documentsAPI.downloadDocument(selectedSource.value.filename)
    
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

// Send message
const sendMessage = async () => {
  if (!newMessage.value.trim() || isStreaming.value) return

  const userMessage: ChatMessage = {
    role: 'user',
    content: newMessage.value.trim()
  }

  messages.value.push(userMessage)
  const messageToSend = newMessage.value.trim()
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

  try {
    await chatAPI.streamChat(
        request,
        // onMessage
        (data) => {
          if (data.text) {
            streamingMessage.value += data.text
            scrollToBottom()
          }

          if (data.done) {
            const assistantMessage: ChatMessage & { sources?: any[] } = {
              role: 'assistant',
              content: streamingMessage.value
            }

            if (data.sources) {
              assistantMessage.sources = data.sources
            }

            messages.value.push(assistantMessage)
            streamingMessage.value = ''
            isStreaming.value = false
            scrollToBottom()
          }
        },
        // onError
        (error) => {
          console.error('Chat error:', error)
          const errorMessage: ChatMessage = {
            role: 'assistant',
            content: 'A apărut o eroare în procesarea mesajului. Te rugăm să încerci din nou.'
          }
          messages.value.push(errorMessage)
          isStreaming.value = false
          streamingMessage.value = ''
          scrollToBottom()
        },
        // onComplete
        () => {
          isStreaming.value = false
          scrollToBottom()
        },
        useRag.value,
        currentSessionId.value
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
</style>
