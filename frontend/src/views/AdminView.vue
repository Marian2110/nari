<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowLeftIcon, DocumentIcon } from '@heroicons/vue/24/outline'
import AdminDashboard from '../components/AdminDashboard.vue'

const router = useRouter()

// Simple admin access control (in production, this should be proper authentication)
const isAdmin = ref(true) // TODO: Replace with proper auth check

// Redirect non-admin users (in production, use proper auth guard)
onMounted(() => {
  if (!isAdmin.value) {
    router.push('/')
  }
})

const goToDocuments = () => {
  router.push('/documents')
}

const goToChat = () => {
  router.push('/')
}
</script>

<template>
  <div class="min-h-full bg-gradient-to-br from-primary-50 via-white to-secondary-100">
    <!-- Access control check -->
    <div v-if="!isAdmin" class="min-h-full flex items-center justify-center">
      <div class="text-center">
        <h1 class="text-2xl font-bold text-gray-900 mb-4">Acces Restricționat</h1>
        <p class="text-gray-600 mb-6">Nu aveți permisiunea să accesați această pagină.</p>
        <button
          @click="goToChat"
          class="bg-primary-600 text-white px-6 py-3 rounded-lg hover:bg-primary-700"
        >
          Înapoi la Chat
        </button>
      </div>
    </div>

    <!-- Admin content -->
    <div v-else>
      <!-- Header with navigation -->
      <div class="bg-white shadow-sm border-b border-gray-200">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div class="flex items-center justify-between h-16">
            <!-- Left side - Navigation -->
            <div class="flex items-center space-x-4">
              <button
                @click="goToDocuments"
                class="flex items-center space-x-2 text-gray-600 hover:text-gray-900 px-3 py-2 rounded-lg hover:bg-gray-100 transition-colors"
              >
                <ArrowLeftIcon class="w-5 h-5" />
                <span class="hidden sm:inline">Înapoi la Documente</span>
              </button>
              
              <div class="h-8 w-px bg-gray-200 hidden sm:block"></div>
              
              <div>
                <h1 class="text-xl font-semibold text-gray-900">Admin Dashboard</h1>
                <p class="text-sm text-gray-500 hidden sm:block">Monitorizare sistem și administrare</p>
              </div>
            </div>

            <!-- Right side - Quick actions -->
            <div class="flex items-center space-x-3">
              <button
                @click="goToDocuments"
                class="flex items-center space-x-2 text-gray-600 hover:text-gray-900 px-3 py-2 rounded-lg hover:bg-gray-100 transition-colors"
              >
                <DocumentIcon class="w-5 h-5" />
                <span class="hidden sm:inline">Documente</span>
              </button>
              
              <!-- Admin badge -->
              <div class="bg-purple-100 text-purple-800 px-3 py-1 rounded-full text-sm font-medium">
                Admin
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Main content -->
      <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <AdminDashboard />
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Ensure full height layout */
.min-h-full {
  min-height: 100vh;
}
</style>
