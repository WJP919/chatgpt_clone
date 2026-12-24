<script setup>
import { onMounted, onUnmounted, ref } from 'vue'

const props = defineProps({ quiet: Boolean })
const canvas = ref(null)
const reduced = matchMedia('(prefers-reduced-motion: reduce)')
const { sin, cos, PI, random } = Math
let ctx, resize, frame, gradient, stars, spray
let width, height, last = 0, time = 0

function fit() {
  const el = canvas.value
  width = el.clientWidth
  height = el.clientHeight
  const ratio = Math.min(devicePixelRatio, 1.75)
  el.width = Math.round(width * ratio)
  el.height = Math.round(height * ratio)
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0)
  gradient = ctx.createLinearGradient(0, 0, width, 0)
  gradient.addColorStop(0, '#46ecff')
  gradient.addColorStop(.28, '#309cff')
  gradient.addColorStop(.54, '#536dff')
  gradient.addColorStop(.8, '#a077ff')
  gradient.addColorStop(1, '#db99ff')
  stars = Array.from({ length: Math.min(440, width * height / 2800) }, () => ({
    x: random() * width, y: random() * height, r: .45 + random() ** 4 * 1.6,
    phase: random() * PI * 2,
  }))
  spray = Array.from({ length: Math.min(2200, width * 1.7) }, () => ({
    u: random(), spread: (random() - .5) * random(), phase: random() * PI * 2,
  }))
  draw()
}

// Each row follows a slightly different phase to give the surface depth.
function wave(u, depth) {
  const angle = u * 2 * PI
  const swell = .114 * cos(angle + .24 * sin(time * .36))
  const ripple = .043 * sin(2 * angle - time * .54 + depth * 3.8)
  const fold = .082 * depth * sin(1.5 * angle + time * .32 + .8)
  const amplitude = Math.min(height, width * .76)
  return height * .756 + amplitude * (-swell + ripple + fold + depth * .046)
}

function draw() {
  ctx.clearRect(0, 0, width, height)
  ctx.fillStyle = '#a3ceff'
  for (const star of stars) {
    const x = star.x + 6 * sin(time * .26 + star.phase)
    const y = (star.y + height - (time * star.r * 3) % height) % height
    ctx.globalAlpha = .43 + .32 * sin(star.phase + time * .9)
    if (star.r > 1.72) {
      ctx.fillRect(x - 3, y, 7, .65)
      ctx.fillRect(x, y - 3, .65, 7)
    }
    ctx.fillRect(x, y, star.r, star.r)
  }

  ctx.strokeStyle = ctx.fillStyle = gradient
  const count = Math.min(340, Math.ceil(width / 4.6))
  const rows = width < 600 ? 23 : 35
  for (let row = 0; row < rows; row++) {
    const depth = 2 * row / (rows - 1) - 1
    const intensity = 1 - Math.abs(depth) * .78
    const size = .65 + intensity
    ctx.globalAlpha = intensity * .85
    ctx.beginPath()
    for (let i = -1; i <= count; i++) {
      const u = (i + (time * .65 + row * .23) % 1) / count
      const y = wave(u, depth)
      ctx.fillRect(u * width, y, size, size)
      if (row % 4 === 1) ctx.lineTo(u * width, y)
    }
    if (row % 4 === 1) {
      ctx.globalAlpha = intensity * .38
      ctx.lineWidth = .8
      ctx.stroke()
      if (row === 9 || row === 17) {
        ctx.globalAlpha = .035
        ctx.lineWidth = 12
        ctx.stroke()
      }
    }
  }

  for (const { u, spread, phase } of spray) {
    const x = u + .014 * sin(phase + time * .4)
    const y = wave(x, 0) + spread * height * .46 + 9 * sin(time * .7 + phase)
    const size = 1.1 + .8 * cos(phase + time * .8)
    ctx.globalAlpha = .46 + .38 * sin(phase + time)
    ctx.fillRect(x * width, y, size, size)
  }
}

function tick(now) {
  const elapsed = now - last
  if (width && height && elapsed >= (props.quiet ? 80 : 32)) {
    time += Math.min(elapsed, 100) / 1000
    last = now
    draw()
  }
  frame = requestAnimationFrame(tick)
}

function animate() {
  cancelAnimationFrame(frame)
  if (!document.hidden && !reduced.matches) frame = requestAnimationFrame(tick)
}

onMounted(() => {
  ctx = canvas.value.getContext('2d')
  if (!ctx) return
  resize = new ResizeObserver(fit)
  resize.observe(canvas.value)
  document.addEventListener('visibilitychange', animate)
  reduced.addEventListener('change', animate)
  animate()
})
onUnmounted(() => {
  resize?.disconnect()
  cancelAnimationFrame(frame)
  document.removeEventListener('visibilitychange', animate)
  reduced.removeEventListener('change', animate)
})
</script>

<template>
  <canvas ref="canvas" class="particle-sea" :class="{ quiet }" aria-hidden="true"></canvas>
</template>
