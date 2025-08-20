<template>
  <div class="narada-logo" :style="{ width: size }">
    <img 
      src="/narada-logo.png" 
      alt="Narada"
      :class="className"
      :style="{ width: '100%', height: 'auto' }"
    />
  </div>
</template>

<script setup lang="ts">
interface Props {
  size?: string
  className?: string
}

withDefaults(defineProps<Props>(), {
  size: '120px',
  className: ''
})
</script>

<script lang="ts">
export default {
  name: 'NaradaLogo'
};
</script>

<style scoped>
.narada-logo {
  display: inline-block;
}
</style>
