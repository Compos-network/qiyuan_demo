<template>
  <div v-if="pieces.length" class="confetti-layer" aria-hidden="true">
    <span v-for="piece in pieces" :key="piece.id" class="piece" :style="piece.style"></span>
  </div>
</template>

<script setup>
import { onBeforeUnmount, ref } from 'vue';

const COLORS = ['#ff6a3d', '#ffd23f', '#0fae86', '#17233b', '#ffffff', '#ffb020'];
const pieces = ref([]);
let timer = null;

function burst() {
  const list = Array.from({ length: 46 }, (_, index) => {
    const left = Math.random() * 100;
    const delay = Math.random() * 0.3;
    const duration = 1.5 + Math.random() * 1.2;
    const width = 6 + Math.random() * 7;
    const drift = (Math.random() - 0.5) * 180;

    return {
      id: index,
      style: {
        left: `${left}%`,
        width: `${width}px`,
        height: `${width * 0.62}px`,
        background: COLORS[index % COLORS.length],
        animationDelay: `${delay}s`,
        animationDuration: `${duration}s`,
        '--drift': `${drift}px`,
        transform: `rotate(${Math.random() * 360}deg)`
      }
    };
  });

  pieces.value = list;
  clearTimeout(timer);
  timer = setTimeout(() => {
    pieces.value = [];
  }, 3200);
}

onBeforeUnmount(() => clearTimeout(timer));

defineExpose({ burst });
</script>

<style scoped>
.confetti-layer {
  position: fixed;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
  z-index: 80;
}

.piece {
  position: absolute;
  top: -14px;
  border-radius: 2px;
  animation-name: confetti-fall;
  animation-timing-function: cubic-bezier(0.22, 0.62, 0.38, 1);
  animation-fill-mode: forwards;
  box-shadow: 0 1px 3px rgba(23, 35, 59, 0.18);
}

@keyframes confetti-fall {
  to {
    transform: translate(var(--drift), 108vh) rotate(540deg);
    opacity: 0.85;
  }
}
</style>
