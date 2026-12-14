<template>
  <div class="travel-ripples" aria-hidden="true">
    <span v-for="ring in 3" :key="ring" :style="{ animationDelay: `${(ring - 3) * 5}s` }" />
  </div>
  <div ref="particleLayer" class="travel-particles" aria-hidden="true">
    <span ref="cursorRing" class="travel-cursor" />
  </div>
</template>

<script setup lang="ts">
import { gsap } from 'gsap'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { MOTION_ALLOWED } from '@/utils/viewMotion'

const particleLayer = ref<HTMLDivElement | null>(null)
const cursorRing = ref<HTMLSpanElement | null>(null)
const media = gsap.matchMedia()

onMounted(() => {
  const layer = particleLayer.value
  const ring = cursorRing.value
  const shell = layer?.parentElement
  if (!layer || !ring || !shell) return

  media.add(`${MOTION_ALLOWED} and (hover: hover) and (pointer: fine)`, () => {
    const particles = new Map<HTMLSpanElement, Animation>()
    const moveX = gsap.quickTo(ring, 'x', { duration: 0.16 })
    const moveY = gsap.quickTo(ring, 'y', { duration: 0.16 })
    let lastTrail = -Infinity

    function spawn(x: number, y: number, dx: number, dy: number, burst: boolean) {
      if (!layer || particles.size >= 48) return
      const dot = document.createElement('span')
      dot.className = 'travel-spark'
      dot.style.left = `${x}px`
      dot.style.top = `${y}px`
      layer.append(dot)
      const animation = dot.animate([
        { transform: 'translate(-50%, -50%) scale(1)', opacity: burst ? 0.85 : 0.35 },
        { transform: `translate(${dx}px, ${dy}px) scale(0.25)`, opacity: 0 }
      ], { duration: burst ? 440 : 300, easing: 'ease-out' })
      particles.set(dot, animation)
      animation.onfinish = () => {
        dot.remove()
        particles.delete(dot)
      }
    }

    function move(event: PointerEvent) {
      if (!ring || event.pointerType !== 'mouse') return
      if (!ring.classList.contains('visible')) {
        moveX(event.clientX, event.clientX)
        moveY(event.clientY, event.clientY)
        ring.classList.add('visible')
      } else {
        moveX(event.clientX)
        moveY(event.clientY)
      }
      if (event.timeStamp - lastTrail < 45) return
      lastTrail = event.timeStamp
      spawn(event.clientX, event.clientY, 0, 6, false)
    }

    function hide() {
      ring?.classList.remove('visible')
    }

    function burst(event: MouseEvent) {
      if (!event.detail || !(event.target instanceof Element)) return
      if ('pointerType' in event && event.pointerType === 'touch') return
      if (!event.target.closest('a[href], button:not(:disabled), summary, [role="button"]')) return
      for (let index = 0; index < 8; index++) {
        const angle = index * Math.PI / 4
        const distance = 12 + Math.random() * 16
        spawn(event.clientX, event.clientY, Math.cos(angle) * distance, Math.sin(angle) * distance, true)
      }
    }

    shell.addEventListener('pointermove', move, { passive: true })
    shell.addEventListener('pointerleave', hide)
    shell.addEventListener('click', burst)
    window.addEventListener('blur', hide)
    return () => {
      shell.removeEventListener('pointermove', move)
      shell.removeEventListener('pointerleave', hide)
      shell.removeEventListener('click', burst)
      window.removeEventListener('blur', hide)
      hide()
      for (const [dot, animation] of particles) {
        animation.cancel()
        dot.remove()
      }
      particles.clear()
    }
  })
})

onBeforeUnmount(() => media.revert())
</script>

<style scoped>
.travel-ripples { position: absolute; inset: 0; overflow: hidden; z-index: -1; pointer-events: none; }
.travel-ripples span {
  position: absolute; top: min(36vw, 430px); left: 50%; width: min(65vw, 690px); aspect-ratio: 1;
  border: 1px solid #a5442b; border-radius: 50%; opacity: 0;
  animation: travel-ripple 15s ease-out infinite;
}
@keyframes travel-ripple {
  0% { transform: translate(-50%, -50%) scale(0.45); opacity: 0; }
  25% { opacity: 0.14; }
  100% { transform: translate(-50%, -50%) scale(2.2); opacity: 0; }
}
.travel-particles { position: fixed; inset: 0; z-index: 999; pointer-events: none; }
.travel-cursor {
  position: absolute; top: -11px; left: -11px; width: 22px; height: 22px;
  border: 1px solid #a5442b; border-radius: 50%; opacity: 0; transition: opacity 150ms;
}
.travel-cursor.visible { opacity: 0.5; }
.travel-particles :deep(.travel-spark) {
  position: absolute; width: 5px; height: 5px; border-radius: 50%; background: #a5442b;
}
@media (prefers-reduced-motion: reduce) {
  .travel-ripples, .travel-particles { display: none; }
  .travel-ripples span { animation: none; }
}
</style>
