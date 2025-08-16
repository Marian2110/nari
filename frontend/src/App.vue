<script setup lang="ts">
import {ref} from 'vue'
import {ChatBubbleLeftRightIcon, DocumentIcon} from '@heroicons/vue/24/outline'
import ChatSidebar from './components/ChatSidebar.vue'
import DocumentManager from './components/DocumentManager.vue'
import NaradaLogo from './components/NaradaLogo.vue'

const activeTab = ref('chat')
</script>

<template>
  <div class="h-screen flex flex-col bg-gradient-to-br from-primary-50 via-white to-secondary-100">
    <!-- Tab Navigation -->
    <div class="bg-white border-b border-gray-200">
      <nav class="flex space-x-8 px-6" aria-label="Tabs">
        <button
            @click="activeTab = 'chat'"
            :class="[
            activeTab === 'chat'
              ? 'border-primary-500 text-primary-600'
              : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300',
            'whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm flex items-center space-x-2'
          ]"
        >
          <ChatBubbleLeftRightIcon class="w-5 h-5"/>
          <span>Chat</span>
        </button>
        <button
            @click="activeTab = 'documents'"
            :class="[
            activeTab === 'documents'
              ? 'border-primary-500 text-primary-600'
              : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300',
            'whitespace-nowrap py-4 px-1 border-b-2 font-medium text-sm flex items-center space-x-2'
          ]"
        >
          <DocumentIcon class="w-5 h-5"/>
          <span>Documente</span>
        </button>
      </nav>
    </div>

    <!-- Tab Content -->
    <div class="flex-1 overflow-hidden">
      <ChatSidebar v-if="activeTab === 'chat'"/>
      <div v-else-if="activeTab === 'documents'" class="h-full p-6 overflow-y-auto">
        <div class="max-w-4xl mx-auto">
          <DocumentManager/>
        </div>
      </div>
    </div>
  </div>
</template>

<style>
* {
  box-sizing: border-box;
}

body {
  margin: 0;
  padding: 0;
}

#app {
  min-height: 100vh;
  font-weight: normal;
}
</style>
