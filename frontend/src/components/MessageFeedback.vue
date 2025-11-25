<template>
  <div class="flex items-center space-x-2 mt-2">
    <!-- Thumbs Up Button -->
    <button
      @click="handleFeedback('thumbs_up')"
      :class="[
        'p-2 rounded-lg transition-all duration-200 hover:scale-110',
        feedbackGiven?.feedback_type === 'thumbs_up'
          ? 'bg-green-100 text-green-600 hover:bg-green-200'
          : 'text-gray-400 hover:text-green-600 hover:bg-green-50',
        isTransitioning && feedbackGiven?.feedback_type === 'thumbs_up' ? 'opacity-50' : ''
      ]"
      :disabled="loading"
      title="Helpful"
    >
      <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
        <path d="M2 10.5a1.5 1.5 0 113 0v6a1.5 1.5 0 01-3 0v-6zM6 10.333v5.43a2 2 0 001.106 1.79l.05.025A4 4 0 008.943 18h5.416a2 2 0 001.962-1.608l1.2-6A2 2 0 0015.56 8H12V4a2 2 0 00-2-2 1 1 0 00-1 1v.667a4 4 0 01-.8 2.4L6.8 7.933a4 4 0 00-.8 2.4z" />
      </svg>
    </button>

    <!-- Thumbs Down Button -->
    <button
      @click="handleFeedback('thumbs_down')"
      :class="[
        'p-2 rounded-lg transition-all duration-200 hover:scale-110',
        feedbackGiven?.feedback_type === 'thumbs_down' || feedbackGiven?.feedback_type === 'report_issue'
          ? 'bg-red-100 text-red-600 hover:bg-red-200'
          : 'text-gray-400 hover:text-red-600 hover:bg-red-50',
        isTransitioning && (feedbackGiven?.feedback_type === 'thumbs_down' || feedbackGiven?.feedback_type === 'report_issue') ? 'opacity-50' : ''
      ]"
      :disabled="loading"
      title="Not helpful"
    >
      <svg class="w-4 h-4" fill="currentColor" viewBox="0 0 20 20" transform="rotate(180)">
        <path d="M2 10.5a1.5 1.5 0 113 0v6a1.5 1.5 0 01-3 0v-6zM6 10.333v5.43a2 2 0 001.106 1.79l.05.025A4 4 0 008.943 18h5.416a2 2 0 001.962-1.608l1.2-6A2 2 0 0015.56 8H12V4a2 2 0 00-2-2 1 1 0 00-1 1v.667a4 4 0 01-.8 2.4L6.8 7.933a4 4 0 00-.8 2.4z" />
      </svg>
    </button>

    <!-- Loading indicator -->
    <div v-if="loading" class="text-gray-400">
      <svg class="animate-spin w-4 h-4" fill="none" viewBox="0 0 24 24">
        <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
        <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
      </svg>
    </div>

    <!-- Feedback success indicator -->
    <div v-if="feedbackGiven && !showDetails" 
         :class="[
           'text-xs text-green-600 font-medium transition-opacity duration-300',
           isTransitioning ? 'opacity-0' : 'opacity-100'
         ]">
      ✓ Mulțumim pentru feedback!
    </div>
    
    <!-- Error message -->
    <div v-if="errorMessage" class="text-xs text-red-600 font-medium">
      ⚠️ {{ errorMessage }}
    </div>
  </div>

  <!-- Feedback Details Modal/Dropdown -->
  <div v-if="showFeedbackForm" class="mt-3 p-4 bg-gray-50 rounded-lg border">
    <h4 class="text-sm font-medium text-gray-900 mb-3">
      {{ selectedFeedbackType === 'thumbs_up' ? 'Spune-ne de ce a fost util:' : 'Spune-ne ce nu a mers bine:' }}
    </h4>

    <!-- Rating for positive feedback -->
    <div v-if="selectedFeedbackType === 'thumbs_up'" class="mb-3">
      <label class="block text-xs text-gray-600 mb-2">Rating (opțional):</label>
      <div class="flex space-x-1">
        <button
          v-for="star in 5"
          :key="star"
          @click="feedbackForm.rating = star"
          @mouseenter="hoveredRating = star"
          @mouseleave="hoveredRating = null"
          :class="[
            'text-xl transition-all duration-200 hover:scale-110 cursor-pointer',
            getStarColor(star)
          ]"
        >
          <svg class="w-5 h-5" fill="currentColor" viewBox="0 0 20 20">
            <path d="M9.049 2.927c.3-.921 1.603-.921 1.902 0l1.07 3.292a1 1 0 00.95.69h3.462c.969 0 1.371 1.24.588 1.81l-2.8 2.034a1 1 0 00-.364 1.118l1.07 3.292c.3.921-.755 1.688-1.54 1.118l-2.8-2.034a1 1 0 00-1.175 0l-2.8 2.034c-.784.57-1.838-.197-1.539-1.118l1.07-3.292a1 1 0 00-.364-1.118L2.98 8.72c-.783-.57-.38-1.81.588-1.81h3.461a1 1 0 00.951-.69l1.07-3.292z" />
          </svg>
        </button>
      </div>
      <div v-if="feedbackForm.rating || hoveredRating" class="text-xs text-gray-500 mt-1">
        {{ hoveredRating || feedbackForm.rating }}/5 stele{{ hoveredRating ? ' (preview)' : ' selectate' }}
      </div>
    </div>

    <!-- Issue category for negative feedback -->
    <div v-if="selectedFeedbackType !== 'thumbs_up'" class="mb-3">
      <label class="block text-xs text-gray-600 mb-2">Tipul problemei:</label>
      <select v-model="feedbackForm.issue_category" class="w-full px-3 py-2 border border-gray-300 rounded-md text-sm">
        <option value="">Selectează o categorie</option>
        <option value="accuracy">Informații inexacte</option>
        <option value="bug">Problemă tehnică</option>
        <option value="inappropriate">Conținut nepotrivit</option>
        <option value="other">Altceva</option>
      </select>
    </div>

    <!-- Comment -->
    <div class="mb-3">
      <label class="block text-xs text-gray-600 mb-2">Comentariu (opțional):</label>
      <textarea
        v-model="feedbackForm.comment"
        class="w-full px-3 py-2 border border-gray-300 rounded-md text-sm"
        rows="3"
        placeholder="Adaugă un comentariu..."
      ></textarea>
    </div>

    <!-- Actions -->
    <div class="flex justify-end space-x-2">
      <button
        @click="cancelFeedback"
        class="px-3 py-2 text-sm text-gray-600 hover:text-gray-800"
      >
        Anulează
      </button>
      <button
        @click="submitFeedback"
        :disabled="loading || (selectedFeedbackType !== 'thumbs_up' && feedbackForm.issue_category === '')"
        class="px-4 py-2 bg-blue-600 text-white text-sm rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
      >
        Trimite
      </button>
    </div>
  </div>

  <!-- Show existing feedback details -->
  <div v-if="showDetails && feedbackGiven" class="mt-2 text-xs text-gray-600">
    <div class="flex items-center space-x-2">
      <span>Feedback: {{ getFeedbackTypeLabel(feedbackGiven.feedback_type) }}</span>
      <span v-if="feedbackGiven.rating">⭐ {{ feedbackGiven.rating }}/5</span>
      <span v-if="feedbackGiven.issue_category">({{ getIssueCategoryLabel(feedbackGiven.issue_category) }})</span>
    </div>
    <div v-if="feedbackGiven.comment" class="mt-1 italic">
      "{{ feedbackGiven.comment }}"
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch } from 'vue'
import { feedbackAPI, type FeedbackType, type IssueCategory, type FeedbackResponse } from '../services/api'

interface Props {
  messageId: string
  showDetails?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  showDetails: false
})

const emit = defineEmits<{
  feedbackSubmitted: [feedback: FeedbackResponse]
}>()

// State
const loading = ref(false)
const feedbackGiven = ref<FeedbackResponse | null>(null)
const showFeedbackForm = ref(false)
const selectedFeedbackType = ref<FeedbackType | null>(null)
const errorMessage = ref<string | null>(null)

const feedbackForm = reactive({
  rating: null as number | null,
  issue_category: '' as IssueCategory | '',
  comment: ''
})

// State for hover effect
const hoveredRating = ref<number | null>(null)
// State for fade-out animation
const isTransitioning = ref(false)

// Reset state when messageId changes (component reuse)
watch(() => props.messageId, () => {
  // Reset all state when component is reused for different message
  feedbackGiven.value = null
  showFeedbackForm.value = false
  selectedFeedbackType.value = null
  feedbackForm.rating = null
  feedbackForm.issue_category = ''
  feedbackForm.comment = ''
  hoveredRating.value = null
  isTransitioning.value = false
  errorMessage.value = null
}, { immediate: true })

// No need to load existing feedback - session-only feedback for better UX
// Users don't have access to old conversations anyway

function handleFeedback(type: FeedbackType) {
  if (feedbackGiven.value) {
    // Feedback already given, do nothing or show details
    return
  }

  // Clear any previous error
  errorMessage.value = null
  selectedFeedbackType.value = type
  
  if (type === 'thumbs_up') {
    // For positive feedback, submit immediately or show rating form
    showFeedbackForm.value = true
  } else {
    // For negative feedback, always show form for issue category
    showFeedbackForm.value = true
  }
}

async function submitFeedback() {
  if (!selectedFeedbackType.value) return

  loading.value = true

  try {
    const request = {
      message_id: props.messageId,
      feedback_type: selectedFeedbackType.value,
      rating: feedbackForm.rating ?? undefined,
      issue_category: feedbackForm.issue_category ? feedbackForm.issue_category as IssueCategory : undefined,
      comment: feedbackForm.comment || undefined
    }

    const response = await feedbackAPI.submitFeedback(request)
    feedbackGiven.value = response
    showFeedbackForm.value = false
    
    // Reset form
    feedbackForm.rating = null
    feedbackForm.issue_category = ''
    feedbackForm.comment = ''
    
    emit('feedbackSubmitted', response)
    
    // Auto-clear feedback state after 5 seconds for more temporal feedback
    setTimeout(() => {
      // Start fade-out animation
      isTransitioning.value = true
      
      // Clear state after animation completes
      setTimeout(() => {
        feedbackGiven.value = null
        selectedFeedbackType.value = null
        isTransitioning.value = false
      }, 300) // 300ms for fade animation
    }, 4700) // Start fading at 4.7s to complete at 5s
  } catch (error) {
    console.error('Error submitting feedback:', error)
    errorMessage.value = 'Nu am putut trimite feedback-ul. Te rugăm să încerci din nou mai târziu.'
    showFeedbackForm.value = false
    selectedFeedbackType.value = null
    
    // Auto-clear error after 5 seconds
    setTimeout(() => {
      errorMessage.value = null
    }, 5000)
  } finally {
    loading.value = false
  }
}

function cancelFeedback() {
  showFeedbackForm.value = false
  selectedFeedbackType.value = null
  feedbackForm.rating = null
  feedbackForm.issue_category = ''
  feedbackForm.comment = ''
}

function getFeedbackTypeLabel(type: FeedbackType): string {
  const labels = {
    thumbs_up: 'Util',
    thumbs_down: 'Nu a fost util',
    report_issue: 'Problemă raportată'
  }
  return labels[type] || type
}

function getIssueCategoryLabel(category: IssueCategory): string {
  const labels = {
    accuracy: 'Informații inexacte',
    bug: 'Problemă tehnică',
    inappropriate: 'Conținut nepotrivit',
    other: 'Altceva'
  }
  return labels[category] || category
}

function getStarColor(star: number): string {
  const currentRating = feedbackForm.rating || 0
  const previewRating = hoveredRating.value || 0
  const effectiveRating = Math.max(currentRating, previewRating)
  
  if (effectiveRating >= star) {
    return hoveredRating.value && hoveredRating.value >= star
      ? 'text-yellow-300'  // Hover state - lighter yellow
      : 'text-yellow-400'  // Selected state - normal yellow
  } else {
    return 'text-gray-300 hover:text-yellow-200'
  }
}
</script>