<script setup lang="ts">
import { ref, onMounted, computed, watch } from 'vue'
import {
  ChartBarIcon,
  ChatBubbleLeftRightIcon,
  HandThumbUpIcon,
  HandThumbDownIcon,
  ExclamationTriangleIcon,
  EyeIcon,
  ArrowPathIcon,
  FunnelIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  StarIcon
} from '@heroicons/vue/24/outline'
import {
  HandThumbUpIcon as HandThumbUpSolidIcon,
  HandThumbDownIcon as HandThumbDownSolidIcon,
  ExclamationTriangleIcon as ExclamationTriangleSolidIcon
} from '@heroicons/vue/24/solid'
import {
  feedbackAPI,
  type AdminFeedbackListResponse,
  type FeedbackStatistics,
  type FeedbackWithMessageDetails
} from '@/services/api'

// State
const statistics = ref<FeedbackStatistics | null>(null)
const feedbackList = ref<AdminFeedbackListResponse | null>(null)
const selectedFeedback = ref<FeedbackWithMessageDetails | null>(null)
const loading = ref(false)
const statisticsLoading = ref(false)
const error = ref<string | null>(null)

// Filters and pagination
const filters = ref({
  feedback_type: '',
  issue_category: '',
  date_from: '',
  date_to: '',
  rating_min: null as number | null,
  rating_max: null as number | null,
  sort_by: 'created_at',
  sort_order: 'desc'
})

const pagination = ref({
  limit: 20,
  offset: 0
})

const showFilters = ref(false)
const showDetailModal = ref(false)

// Computed properties
const feedbackTypeOptions = [
  { value: '', label: 'Toate tipurile' },
  { value: 'thumbs_up', label: 'Thumbs Up' },
  { value: 'thumbs_down', label: 'Thumbs Down' },
  { value: 'report_issue', label: 'Raportare problemă' }
]

const issueCategoryOptions = [
  { value: '', label: 'Toate categoriile' },
  { value: 'accuracy', label: 'Acuratețe' },
  { value: 'bug', label: 'Bug' },
  { value: 'inappropriate', label: 'Conținut inadecvat' },
  { value: 'other', label: 'Altele' }
]

const sortOptions = [
  { value: 'created_at', label: 'Data creării' },
  { value: 'feedback_type', label: 'Tip feedback' },
  { value: 'rating', label: 'Rating' }
]

const currentPage = computed(() => Math.floor(pagination.value.offset / pagination.value.limit) + 1)
const totalPages = computed(() => {
  if (!feedbackList.value) return 0
  return Math.ceil(feedbackList.value.total / pagination.value.limit)
})

// Methods
const loadStatistics = async () => {
  statisticsLoading.value = true
  try {
    const params: { date_from?: string; date_to?: string } = {}
    if (filters.value.date_from) params.date_from = filters.value.date_from
    if (filters.value.date_to) params.date_to = filters.value.date_to
    
    statistics.value = await feedbackAPI.getFeedbackStatistics(params)
  } catch (err: unknown) {
    console.error('Failed to load statistics:', err)
    error.value = 'Eșec la încărcarea statisticilor'
  } finally {
    statisticsLoading.value = false
  }
}

const loadFeedbackList = async () => {
  loading.value = true
  error.value = null
  
  try {
    const params = {
      ...filters.value,
      ...pagination.value,
      rating_min: filters.value.rating_min || undefined,
      rating_max: filters.value.rating_max || undefined,
      feedback_type: filters.value.feedback_type || undefined,
      issue_category: filters.value.issue_category || undefined,
      date_from: filters.value.date_from || undefined,
      date_to: filters.value.date_to || undefined
    }
    
    feedbackList.value = await feedbackAPI.getAdminFeedbackList(params)
  } catch (err: unknown) {
    console.error('Failed to load feedback list:', err)
    error.value = 'Eșec la încărcarea feedback-urilor'
  } finally {
    loading.value = false
  }
}

const viewFeedbackDetails = async (feedbackId: string) => {
  try {
    selectedFeedback.value = await feedbackAPI.getFeedbackWithDetails(feedbackId)
    showDetailModal.value = true
  } catch (err: unknown) {
    console.error('Failed to load feedback details:', err)
    alert('Eșec la încărcarea detaliilor feedback-ului')
  }
}

const applyFilters = () => {
  pagination.value.offset = 0
  loadFeedbackList()
  loadStatistics()
}

const resetFilters = () => {
  filters.value = {
    feedback_type: '',
    issue_category: '',
    date_from: '',
    date_to: '',
    rating_min: null,
    rating_max: null,
    sort_by: 'created_at',
    sort_order: 'desc'
  }
  applyFilters()
}

const goToPage = (page: number) => {
  pagination.value.offset = (page - 1) * pagination.value.limit
  loadFeedbackList()
}

const getFeedbackTypeIcon = (type: string, useSolidVariant: boolean = false) => {
  switch (type) {
    case 'thumbs_up':
      return useSolidVariant ? HandThumbUpSolidIcon : HandThumbUpIcon
    case 'thumbs_down':
      return useSolidVariant ? HandThumbDownSolidIcon : HandThumbDownIcon
    case 'report_issue':
      return useSolidVariant ? ExclamationTriangleSolidIcon : ExclamationTriangleIcon
    default:
      return ChatBubbleLeftRightIcon
  }
}

const getFeedbackTypeColor = (type: string) => {
  switch (type) {
    case 'thumbs_up':
      return 'text-green-600'
    case 'thumbs_down':
      return 'text-red-600'
    case 'report_issue':
      return 'text-orange-600'
    default:
      return 'text-gray-600'
  }
}

const formatDate = (dateString: string) => {
  const date = new Date(dateString);
  if (isNaN(date.getTime())) {
    return 'Invalid date';
  }
  return date.toLocaleString('ro-RO');
}

const truncateText = (text: string | null | undefined, maxLength: number = 100) => {
  if (text == null) return '';
  return text.length > maxLength ? text.substring(0, maxLength) + '...' : text;
}

// Watch for sort changes
watch(() => filters.value.sort_by, loadFeedbackList)
watch(() => filters.value.sort_order, loadFeedbackList)

// Initialize
onMounted(() => {
  loadStatistics()
  loadFeedbackList()
})
</script>

<template>
  <div class="space-y-6">
    <!-- Header -->
    <div class="flex items-center justify-between">
      <div class="flex items-center space-x-3">
        <ChatBubbleLeftRightIcon class="w-8 h-8 text-blue-600" />
        <div>
          <h2 class="text-2xl font-bold text-gray-900">Management Feedback</h2>
          <p class="text-gray-600">Gestionează și monitorizează feedback-ul utilizatorilor</p>
        </div>
      </div>
      <div class="flex items-center space-x-2">
        <button
          @click="showFilters = !showFilters"
          class="flex items-center space-x-2 px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
        >
          <FunnelIcon class="w-4 h-4" />
          <span>Filtre</span>
        </button>
        <button
          @click="loadFeedbackList"
          :disabled="loading"
          class="flex items-center space-x-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 disabled:opacity-50"
        >
          <ArrowPathIcon class="w-4 h-4" :class="{ 'animate-spin': loading }" />
          <span>Reîmprospătează</span>
        </button>
      </div>
    </div>

    <!-- Statistics Cards -->
    <div v-if="statistics" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
      <div class="bg-white p-6 rounded-lg shadow border-l-4 border-blue-500">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sm text-gray-600">Total Feedback</p>
            <p class="text-2xl font-bold text-gray-900">{{ statistics.total_feedback }}</p>
          </div>
          <ChartBarIcon class="w-8 h-8 text-blue-500" />
        </div>
      </div>

      <div class="bg-white p-6 rounded-lg shadow border-l-4 border-green-500">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sm text-gray-600">Pozitive</p>
            <p class="text-2xl font-bold text-gray-900">{{ statistics.thumbs_up }}</p>
          </div>
          <HandThumbUpSolidIcon class="w-8 h-8 text-green-500" />
        </div>
      </div>

      <div class="bg-white p-6 rounded-lg shadow border-l-4 border-red-500">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sm text-gray-600">Negative</p>
            <p class="text-2xl font-bold text-gray-900">{{ statistics.thumbs_down }}</p>
          </div>
          <HandThumbDownSolidIcon class="w-8 h-8 text-red-500" />
        </div>
      </div>

      <div class="bg-white p-6 rounded-lg shadow border-l-4 border-orange-500">
        <div class="flex items-center justify-between">
          <div>
            <p class="text-sm text-gray-600">Probleme raportate</p>
            <p class="text-2xl font-bold text-gray-900">{{ statistics.report_issue }}</p>
          </div>
          <ExclamationTriangleSolidIcon class="w-8 h-8 text-orange-500" />
        </div>
      </div>
    </div>

    <!-- Additional Statistics -->
    <div v-if="statistics" class="grid grid-cols-1 md:grid-cols-2 gap-6">
      <div class="bg-white p-6 rounded-lg shadow">
        <h3 class="text-lg font-semibold text-gray-900 mb-4">Rating Mediu</h3>
        <div class="flex items-center space-x-2">
          <StarIcon class="w-6 h-6 text-yellow-500" />
          <span class="text-xl font-bold">
            {{ statistics.average_rating ? statistics.average_rating.toFixed(1) : 'N/A' }}
          </span>
          <span class="text-gray-600">/ 5.0</span>
        </div>
      </div>

      <div class="bg-white p-6 rounded-lg shadow">
        <h3 class="text-lg font-semibold text-gray-900 mb-4">Categorii Probleme</h3>
        <div class="space-y-2">
          <div v-for="(count, category) in statistics.issue_categories" :key="category" 
               class="flex justify-between items-center">
            <span class="text-sm text-gray-600 capitalize">{{ category }}</span>
            <span class="text-sm font-semibold">{{ count }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Filters Panel -->
    <div v-if="showFilters" class="bg-white p-6 rounded-lg shadow">
      <h3 class="text-lg font-semibold text-gray-900 mb-4">Filtre</h3>
      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Tip Feedback</label>
          <select v-model="filters.feedback_type" class="w-full border border-gray-300 rounded-md px-3 py-2">
            <option v-for="option in feedbackTypeOptions" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Categorie Problemă</label>
          <select v-model="filters.issue_category" class="w-full border border-gray-300 rounded-md px-3 py-2">
            <option v-for="option in issueCategoryOptions" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">De la data</label>
          <input v-model="filters.date_from" type="date" 
                 class="w-full border border-gray-300 rounded-md px-3 py-2">
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Până la data</label>
          <input v-model="filters.date_to" type="date" 
                 class="w-full border border-gray-300 rounded-md px-3 py-2">
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Rating Min</label>
          <input v-model.number="filters.rating_min" type="number" min="1" max="5" 
                 class="w-full border border-gray-300 rounded-md px-3 py-2">
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Rating Max</label>
          <input v-model.number="filters.rating_max" type="number" min="1" max="5" 
                 class="w-full border border-gray-300 rounded-md px-3 py-2">
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Sortează după</label>
          <select v-model="filters.sort_by" class="w-full border border-gray-300 rounded-md px-3 py-2">
            <option v-for="option in sortOptions" :key="option.value" :value="option.value">
              {{ option.label }}
            </option>
          </select>
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-700 mb-1">Ordine</label>
          <select v-model="filters.sort_order" class="w-full border border-gray-300 rounded-md px-3 py-2">
            <option value="asc">Crescător</option>
            <option value="desc">Descrescător</option>
          </select>
        </div>
      </div>

      <div class="mt-4 flex space-x-2">
        <button @click="applyFilters" 
                class="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700">
          Aplică filtrele
        </button>
        <button @click="resetFilters" 
                class="bg-gray-300 text-gray-700 px-4 py-2 rounded hover:bg-gray-400">
          Resetează
        </button>
      </div>
    </div>

    <!-- Feedback List -->
    <div class="bg-white rounded-lg shadow overflow-hidden">
      <div class="px-6 py-4 border-b border-gray-200">
        <h3 class="text-lg font-semibold text-gray-900">Lista Feedback</h3>
      </div>

      <div v-if="loading" class="p-8 text-center">
        <ArrowPathIcon class="w-8 h-8 text-blue-600 mx-auto animate-spin mb-4" />
        <p class="text-gray-600">Se încarcă feedback-urile...</p>
      </div>

      <div v-else-if="error" class="p-8 text-center text-red-600">
        {{ error }}
      </div>

      <div v-else-if="feedbackList && feedbackList.items.length > 0">
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-gray-200">
            <thead class="bg-gray-50">
              <tr>
                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Tip
                </th>
                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Rating
                </th>
                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Mesaj
                </th>
                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Comentariu
                </th>
                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Data
                </th>
                <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Acțiuni
                </th>
              </tr>
            </thead>
            <tbody class="bg-white divide-y divide-gray-200">
              <tr v-for="item in feedbackList.items" :key="item.id" class="hover:bg-gray-50">
                <td class="px-6 py-4 whitespace-nowrap">
                  <div class="flex items-center space-x-2">
                    <component :is="getFeedbackTypeIcon(item.feedback_type, true)" 
                               class="w-5 h-5" :class="getFeedbackTypeColor(item.feedback_type)" />
                    <span class="text-sm font-medium capitalize">
                      {{ item.feedback_type.replace('_', ' ') }}
                    </span>
                  </div>
                </td>
                <td class="px-6 py-4 whitespace-nowrap">
                  <div v-if="item.rating" class="flex items-center space-x-1">
                    <StarIcon class="w-4 h-4 text-yellow-500" />
                    <span class="text-sm">{{ item.rating }}</span>
                  </div>
                  <span v-else class="text-gray-400 text-sm">-</span>
                </td>
                <td class="px-6 py-4">
                  <p class="text-sm text-gray-900">{{ truncateText(item.message_content, 80) }}</p>
                  <p class="text-xs text-gray-500">Rol: {{ item.message_role }}</p>
                </td>
                <td class="px-6 py-4">
                  <p v-if="item.comment" class="text-sm text-gray-900">
                    {{ truncateText(item.comment, 60) }}
                  </p>
                  <span v-else class="text-gray-400 text-sm">-</span>
                </td>
                <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                  {{ formatDate(item.created_at) }}
                </td>
                <td class="px-6 py-4 whitespace-nowrap">
                  <button @click="viewFeedbackDetails(item.id)"
                          class="flex items-center space-x-1 text-blue-600 hover:text-blue-800">
                    <EyeIcon class="w-4 h-4" />
                    <span class="text-sm">Detalii</span>
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Pagination -->
        <div class="px-6 py-4 border-t border-gray-200 flex items-center justify-between">
          <div class="text-sm text-gray-700">
            Afișând {{ pagination.offset + 1 }} - {{ Math.min(pagination.offset + pagination.limit, feedbackList.total) }} 
            din {{ feedbackList.total }} rezultate
          </div>
          <div class="flex items-center space-x-2">
            <button @click="goToPage(currentPage - 1)" 
                    :disabled="currentPage <= 1"
                    class="p-2 border border-gray-300 rounded disabled:opacity-50">
              <ChevronLeftIcon class="w-4 h-4" />
            </button>
            <span class="px-4 py-2 text-sm">
              Pagina {{ currentPage }} din {{ totalPages }}
            </span>
            <button @click="goToPage(currentPage + 1)" 
                    :disabled="currentPage >= totalPages"
                    class="p-2 border border-gray-300 rounded disabled:opacity-50">
              <ChevronRightIcon class="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      <div v-else class="p-8 text-center text-gray-600">
        Nu există feedback-uri care să corespundă criteriilor selectate.
      </div>
    </div>

    <!-- Detail Modal -->
    <div v-if="showDetailModal && selectedFeedback" 
         class="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div class="bg-white rounded-lg max-w-2xl w-full max-h-[90vh] overflow-y-auto">
        <div class="p-6">
          <div class="flex items-center justify-between mb-6">
            <h3 class="text-xl font-semibold text-gray-900">Detalii Feedback</h3>
            <button @click="showDetailModal = false" 
                    class="text-gray-400 hover:text-gray-600">
              ✕
            </button>
          </div>

          <div class="space-y-4">
            <div class="flex items-center space-x-3">
              <component :is="getFeedbackTypeIcon(selectedFeedback.feedback_type, true)" 
                         class="w-6 h-6" :class="getFeedbackTypeColor(selectedFeedback.feedback_type)" />
              <span class="text-lg font-medium capitalize">
                {{ selectedFeedback.feedback_type.replace('_', ' ') }}
              </span>
              <div v-if="selectedFeedback.rating" class="flex items-center space-x-1 ml-4">
                <StarIcon class="w-5 h-5 text-yellow-500" />
                <span>{{ selectedFeedback.rating }}/5</span>
              </div>
            </div>

            <div v-if="selectedFeedback.issue_category" class="bg-yellow-50 p-3 rounded-lg">
              <p class="text-sm text-yellow-800">
                <strong>Categorie problemă:</strong> {{ selectedFeedback.issue_category }}
              </p>
            </div>

            <div class="bg-gray-50 p-4 rounded-lg">
              <h4 class="text-sm font-medium text-gray-900 mb-2">Mesajul evaluat:</h4>
              <p class="text-sm text-gray-700 whitespace-pre-wrap">{{ selectedFeedback.message_content }}</p>
              <p class="text-xs text-gray-500 mt-2">Rol: {{ selectedFeedback.message_role }}</p>
            </div>

            <div v-if="selectedFeedback.comment" class="bg-blue-50 p-4 rounded-lg">
              <h4 class="text-sm font-medium text-gray-900 mb-2">Comentariul utilizatorului:</h4>
              <p class="text-sm text-gray-700 whitespace-pre-wrap">{{ selectedFeedback.comment }}</p>
            </div>

            <div class="border-t pt-4">
              <div class="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <strong class="text-gray-900">ID Sesiune:</strong>
                  <p class="text-gray-600 font-mono text-xs">{{ selectedFeedback.session_id }}</p>
                </div>
                <div>
                  <strong class="text-gray-900">ID Mesaj:</strong>
                  <p class="text-gray-600 font-mono text-xs">{{ selectedFeedback.message_id }}</p>
                </div>
                <div>
                  <strong class="text-gray-900">Creat la:</strong>
                  <p class="text-gray-600">{{ formatDate(selectedFeedback.created_at) }}</p>
                </div>
                <div>
                  <strong class="text-gray-900">Actualizat la:</strong>
                  <p class="text-gray-600">{{ formatDate(selectedFeedback.updated_at) }}</p>
                </div>
              </div>
            </div>
          </div>

          <div class="mt-6 flex justify-end">
            <button @click="showDetailModal = false"
                    class="bg-gray-300 text-gray-700 px-4 py-2 rounded hover:bg-gray-400">
              Închide
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Ensure proper spacing and visual hierarchy */
.space-y-6 > * + * {
  margin-top: 1.5rem;
}

.space-y-4 > * + * {
  margin-top: 1rem;
}

.space-y-2 > * + * {
  margin-top: 0.5rem;
}

/* Custom scroll for modal - using Tailwind classes directly in template */
</style>