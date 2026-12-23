<script setup lang="ts">
defineProps<{ noite: boolean }>()
</script>

<template>
  <svg role="img" aria-label="toqqi" viewBox="-2 -765 2473.7 1343.4" class="block h-[34px] w-[62.6px]">
    <g :fill="noite ? 'var(--luz)' : 'var(--tinta)'">
      <path d="M318 6Q219 6 164.5 -47.5Q110 -101 110 -197V-416H18V-546H23Q110 -546 110 -630V-670H260V-546H388V-416H260V-207Q260 -124 353 -124Q367 -124 388 -127V0Q373 2 354 4Q335 6 318 6Z" />
      <path d="M707 12Q626 12 559.5 -25Q493 -62 453.5 -126.5Q414 -191 414 -273Q414 -356 453.5 -420Q493 -484 559.5 -521Q626 -558 707 -558Q788 -558 854 -521Q920 -484 959.5 -420Q999 -356 999 -273Q999 -191 959.5 -126.5Q920 -62 854 -25Q788 12 707 12ZM707 -123Q768 -123 806 -165Q844 -207 844 -273Q844 -338 806 -380.5Q768 -423 707 -423Q646 -423 607.5 -380.5Q569 -338 569 -273Q569 -207 607.5 -165Q646 -123 707 -123Z" />
      <path d="M2301.7 -595V-745H2451.7V-595ZM2301.7 0V-546H2451.7V0Z" />
    </g>
    <g transform="translate(1042 -546) scale(8.2727)" fill="none" :stroke="noite ? '#ff7c5c' : 'var(--coral)'">
      <circle cx="33" cy="33" r="24.5" stroke-width="18.1" />
      <path d="M57.5 33 V92" stroke-width="18.1" />
      <circle cx="109" cy="33" r="24.5" stroke-width="18.1" />
      <path d="M133.5 33 V92" stroke-width="18.1" />
      <path d="M18 112 Q70 140 122 112" stroke-width="14.9" stroke-linecap="round" />
    </g>
  </svg>
</template>
