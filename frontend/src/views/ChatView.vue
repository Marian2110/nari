<script setup lang="ts">
import ChatSidebar from '../components/ChatSidebar.vue'
</script>

<template>
  <!-- Full screen layout for chat - ChatSidebar handles everything -->
  <div class="h-screen bg-gradient-to-br from-primary-50 via-white to-secondary-100">
    <ChatSidebar />
  </div>
</template>

<style scoped>
/* Ensure ChatSidebar gets full screen height */
</style>
