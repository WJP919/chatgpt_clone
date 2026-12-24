<script setup>
defineProps({ name: String, size: { type: Number, default: 19 } })
const paths = {
  bolt: 'M13.5 2 4 14h7l-.5 8L20 10h-7Z',
  history: 'M3 5v5h5M3 10a9 9 0 1 1 2 8M12 7v5l3 2',
  plus: 'M12 5v14M5 12h14',
  search: 'M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0ZM15.5 15.5 21 21',
  chat: 'M20.5 11.5c0 4.6-3.9 8-8.6 8a9 9 0 0 1-4-.9L3 20l1.4-4.6a7.7 7.7 0 0 1-1-3.9c0-4.6 3.7-8 8.5-8s8.6 3.4 8.6 8Z',
  trash: 'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15m-8 4v7m4-7v7',
  panel: 'M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM9 4v16',
  down: 'm6 9 6 6 6-6',
  send: 'M12 20V4m-7 7 7-7 7 7',
  stop: 'M6 6h12v12H6Z',
  brain: 'M12 6a3 3 0 0 0-6-.2 3.6 3.6 0 0 0-2.7 5.6A4 4 0 0 0 5 18a3.5 3.5 0 0 0 7-.5Zm0 0a3 3 0 0 1 6-.2 3.6 3.6 0 0 1 2.7 5.6A4 4 0 0 1 19 18a3.5 3.5 0 0 1-7-.5ZM6 6q0 2 2 2m10-2q0 2-2 2M5 18q0-3 3-3m11 3q0-3-3-3m-4-5q0 2-2 2m2-2q0 2 2 2',
  pen: 'm16 4 4 4-12 12-5 1 1-5ZM14 6l4 4',
  code: 'm7 7-5 5 5 5M17 7l5 5-5 5M14 4l-4 16',
  bulb: 'M9 17c0-3-4-4-4-8a7 7 0 0 1 14 0c0 4-4 5-4 8Zm1 4h4',
  book: 'M12 6q-5-3-10-1v14q5-2 10 1 5-3 10-1V5q-5-2-10 1Zm0 0v14',
  check: 'm4 12 5 5L20 6',
  close: 'M5 5l14 14M19 5 5 19',
  tune: 'M3 7h10m4 0h4M3 17h4m4 0h10M17 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM11 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
  retry: 'M4 11a8 8 0 1 1 2 7M4 5v6h6',
  pulse: 'M2 12h5l3-8 4 16 3-8h5',
  account: 'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21a8 7 0 0 1 16 0',
  exit: 'M11 4H4v16h7m-1-8h11m-5-5 5 5-5 5',
  sun: 'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
  moon: 'M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z',
}
</script>
<template>
  <svg :width="size" :height="size" viewBox="0 0 24 24" :fill="name === 'stop' ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path :d="paths[name]" />
  </svg>
</template>
