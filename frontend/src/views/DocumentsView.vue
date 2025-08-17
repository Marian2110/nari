<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { CpuChipIcon, ArrowLeftIcon } from '@heroicons/vue/24/outline'
import DocumentManager from '../components/DocumentManager.vue'

const router = useRouter()

// Simple admin access control (in production, this should be proper authentication)
const isAdmin = ref(true) // TODO: Replace with proper auth check

const goToAdmin = () => {
  router.push('/admin')
}

const goToChat = () => {
  router.push('/')
}
</script>

<template>
  <div class="min-h-screen bg-gradient-to-br from-primary-50 via-white to-secondary-100 flex flex-col">
    <!-- Header with navigation -->
    <div class="bg-white shadow-sm border-b border-gray-200">
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div class="flex items-center justify-between h-16">
          <!-- Left side - Back to Chat -->
          <div class="flex items-center space-x-4">
            <button
              @click="goToChat"
              class="flex items-center space-x-2 text-gray-600 hover:text-gray-900 px-3 py-2 rounded-lg hover:bg-gray-100 transition-colors"
            >
              <ArrowLeftIcon class="w-5 h-5" />
              <span class="hidden sm:inline">Înapoi la Chat</span>
            </button>
            
            <div class="h-8 w-px bg-gray-200 hidden sm:block"></div>
            
            <div>
              <h1 class="text-xl font-semibold text-gray-900">Gestionare Documente</h1>
              <p class="text-sm text-gray-500 hidden sm:block">Upload, căutare și administrare fișiere</p>
            </div>
          </div>

          <!-- Right side - Admin Access (visible only to admins) -->
          <div v-if="isAdmin" class="flex items-center">
            <button
              @click="goToAdmin"
              class="flex items-center space-x-2 bg-primary-600 text-white px-4 py-2 rounded-lg hover:bg-primary-700 transition-colors shadow-sm"
            >
              <CpuChipIcon class="w-5 h-5" />
              <span>Admin Dashboard</span>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- Main content - ocupă toată înălțimea rămasă -->
    <div class="flex-1 flex flex-col max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <DocumentManager />
    </div>
  </div>
</template>

<style scoped>
/* Additional spacing and layout adjustments if needed */
</style>
