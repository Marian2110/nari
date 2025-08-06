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

        <!-- Persona Selector -->
        <div class="flex items-center space-x-4">
          <div class="flex items-center space-x-2">
            <label class="text-sm font-medium text-gray-700">Persona:</label>
            <select
                v-model="selectedPersona"
                class="rounded-md border-gray-300 text-sm focus:border-primary-500 focus:ring-primary-500"
            >
              <option value="elev">Elev</option>
              <option value="profesor">Profesor</option>
              <option value="parinte">Părinte</option>
            </select>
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
        <!-- Welcome Message -->
        <div v-if="messages.length === 0" class="text-center py-12">
          <div class="w-16 h-16 bg-primary-100 rounded-full flex items-center justify-center mx-auto mb-4">
            <ChatBubbleLeftRightIcon class="w-8 h-8 text-primary-600"/>
          </div>
          <h3 class="text-lg font-medium text-gray-900 mb-2">
            Bun venit la Narada Chatbot!
          </h3>
          <p class="text-gray-600 max-w-md mx-auto">
            Sunt aici să te ajut cu întrebările tale educaționale.
            Selectează persona potrivită și începe conversația.
          </p>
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

// Load session messages
const loadSessionMessages = async (sessionId: string) => {
  try {
    const response = await chatAPI.getSessionMessages(sessionId)
    messages.value = response.messages.map((msg: any) => ({
      role: msg.role,
      content: msg.content,
      sources: msg.sources || []
    }))
    await scrollToBottom()
  } catch (error) {
    console.error('Failed to load session messages:', error)
    messages.value = []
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
