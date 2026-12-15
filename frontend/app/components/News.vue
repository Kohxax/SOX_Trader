<script setup lang="ts">
defineProps<{limit:number}>()
const d=useDesk()
</script>
<template><section><h2>関連ニュース　<small>{{et(d.s.newsTime)}}</small></h2><p v-if="!d.s.news?.length">データなし</p>
<article v-for="e in d.s.news?.slice(0,limit)"><small>{{et(e.published)}} ET</small><br><a :href="e.url" target="_blank" rel="noopener noreferrer">{{e.title}}</a></article></section></template>
