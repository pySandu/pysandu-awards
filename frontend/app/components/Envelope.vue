<script setup lang="ts">
// O envelope lacrado da noite: papel creme, filete de ouro e lacre de cera com o monograma.
// ids únicos: o SVG pode aparecer mais de uma vez na página.
const id = useId()
</script>

<template>
  <svg viewBox="0 0 320 220" class="envelope" aria-hidden="true">
    <defs>
      <linearGradient :id="`${id}-papel`" x1="0" y1="0" x2="0.4" y2="1">
        <stop offset="0" stop-color="#f6eedb" />
        <stop offset="1" stop-color="#e4d5b4" />
      </linearGradient>
      <linearGradient :id="`${id}-aba`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#efe4cb" />
        <stop offset="1" stop-color="#ddcba6" />
      </linearGradient>
      <!-- Folha de ouro: o brilho corre na diagonal, como luz de palco. -->
      <linearGradient :id="`${id}-ouro`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#7f5925" />
        <stop offset="0.35" stop-color="#dfc26e" />
        <stop offset="0.55" stop-color="#a0752b" />
        <stop offset="0.8" stop-color="#ebd9a1" />
        <stop offset="1" stop-color="#7f5925" />
      </linearGradient>
      <radialGradient :id="`${id}-cera`" cx="0.38" cy="0.32" r="0.75">
        <stop offset="0" stop-color="#9a2e26" />
        <stop offset="0.6" stop-color="#6e1a16" />
        <stop offset="1" stop-color="#4a100d" />
      </radialGradient>
      <filter :id="`${id}-sombra`" x="-20%" y="-20%" width="140%" height="150%">
        <feDropShadow dx="0" dy="10" stdDeviation="10" flood-color="#000" flood-opacity="0.55" />
      </filter>
      <filter :id="`${id}-aba-sombra`" x="-10%" y="-10%" width="120%" height="140%">
        <feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#5a3e22" flood-opacity="0.25" />
      </filter>
    </defs>

    <g :filter="`url(#${id}-sombra)`">
      <!-- Corpo e dobras de baixo -->
      <rect x="8" y="8" width="304" height="204" rx="6" :fill="`url(#${id}-papel)`" />
      <path d="M8 212 L160 120 L312 212" fill="none" stroke="#cdb88d" stroke-width="1" opacity="0.7" />
      <!-- Filete de ouro -->
      <rect x="16" y="16" width="288" height="188" rx="3" fill="none" :stroke="`url(#${id}-ouro)`" stroke-width="1.6" />
      <!-- Aba fechada -->
      <path
        d="M8 14 Q8 8 14 8 L306 8 Q312 8 312 14 L166 120 Q160 124 154 120 Z"
        :fill="`url(#${id}-aba)`"
        :filter="`url(#${id}-aba-sombra)`"
      />
      <path d="M16 16 L160 112 L304 16" fill="none" :stroke="`url(#${id}-ouro)`" stroke-width="1.2" opacity="0.9" />
    </g>

    <!-- Lacre de cera, de borda irregular, com o monograma em relevo -->
    <g>
      <path
        d="M190.8,118.0 L191.4,122.1 L190.1,126.1 L188.6,129.8 L187.1,133.7 L184.3,136.6 L180.2,138.2 L176.6,139.7 L174.2,142.6 L171.6,145.9 L168.0,147.7 L164.0,148.4 L160.0,149.3 L155.8,149.8 L151.9,148.1 L149.0,144.6 L146.2,141.9 L142.6,140.6 L139.1,138.9 L136.4,136.1 L134.0,133.0 L130.9,130.1 L128.5,126.4 L128.8,122.1 L130.8,118.0 L131.9,114.3 L132.1,110.5 L133.1,106.9 L135.2,103.7 L136.7,100.1 L137.8,95.8 L140.1,92.1 L144.2,90.6 L148.6,90.5 L152.4,89.7 L156.2,88.9 L160.0,89.3 L163.6,90.4 L167.5,90.1 L171.9,89.2 L176.2,90.0 L179.2,93.0 L181.5,96.5 L184.0,99.5 L186.0,103.0 L186.3,107.1 L186.5,110.9 L188.3,114.3Z"
        :fill="`url(#${id}-cera)`"
        stroke="#3a0c0a"
        stroke-width="0.6"
        stroke-linejoin="round"
      />
      <circle cx="160" cy="119" r="20" fill="none" stroke="#3a0c0a" stroke-width="1.4" opacity="0.6" />
      <circle cx="160" cy="119" r="20" fill="none" stroke="#c0544a" stroke-width="0.6" opacity="0.5" transform="translate(-0.6 -0.8)" />
      <text
        x="160"
        y="127"
        text-anchor="middle"
        font-family="'Bodoni Moda', Didot, serif"
        font-style="italic"
        font-weight="700"
        font-size="24"
        fill="#3a0c0a"
      >pS</text>
      <text
        x="159.4"
        y="126.2"
        text-anchor="middle"
        font-family="'Bodoni Moda', Didot, serif"
        font-style="italic"
        font-weight="700"
        font-size="24"
        fill="#c4564a"
        opacity="0.85"
      >pS</text>
      <!-- Brilho da cera -->
      <ellipse cx="148" cy="101" rx="7" ry="3.5" fill="#fff" opacity="0.18" transform="rotate(-30 148 101)" />
    </g>
  </svg>
</template>

<style scoped>
/* Uma entrada só: o envelope pousa sobre o telão. */
.envelope {
  animation: pousa 0.9s cubic-bezier(0.2, 0.7, 0.1, 1) both 0.3s;
}

@keyframes pousa {
  from { opacity: 0; transform: translateY(-12px); }
}

@media (prefers-reduced-motion: reduce) {
  .envelope { animation: none; }
}
</style>
