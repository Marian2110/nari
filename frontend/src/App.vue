<script setup lang="ts">
// Router-based navigation - no more tab switching
</script>

<template>
  <!-- Router-based app - each view handles its own layout -->
  <div class="min-h-screen">
    <router-view />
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
