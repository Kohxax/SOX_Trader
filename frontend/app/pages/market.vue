<script setup lang="ts">const d=useDesk()</script>
<template><div class="grid"><Price market/><section><h2>監視銘柄</h2><table><tr v-for="(x,k) in d.s.market"><td>{{k}}</td><td>{{usd(x.last['1']?.close)}}</td><td :class="tone(x.change)">{{signed(x.change)}}%</td><td>{{x.delayed?'遅延・欠損':et(x.last['1']?.time,false)}}</td></tr></table></section></div>
<div class="pair"><News :limit="10"/><section><h2>米国経済予定　<small>{{et(d.s.eventsTime)}}</small></h2><p v-if="!d.s.events?.length">データなし</p><article v-for="e in d.s.events">{{e.scheduled}} UTC　{{e.title}}</article></section></div></template>
