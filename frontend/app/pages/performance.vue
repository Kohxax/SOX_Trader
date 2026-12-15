<script setup lang="ts">
const d=useDesk(),records=ref<any[]>([])
watch(()=>JSON.stringify(d.a.marker),async()=>records.value=await $fetch('/api/performance'),{immediate:true})
</script>
<template><p v-if="!records.length">運用履歴なし</p>
<section v-for="r in records" :key="r.start.run"><h2>{{et(r.start.time)}} 〜 {{et(r.series.at(-1)?.time)}}　<small>純資産 ($) / ドローダウン (%)</small></h2>
<Plot :rows="r.series" curve/>
<div class="pair"><dl><dt>元本</dt><dd>{{usd(r.start.initial)}}</dd><dt>純資産</dt><dd>{{usd(r.series.at(-1)?.value)}}</dd>
<dt>API費用</dt><dd>{{r.series.at(-1)?.cost==null?'未集計':usd(r.series.at(-1).cost)}}</dd><dt>控除後資産</dt><dd>{{r.series.at(-1)?.cost==null?'—':usd(r.series.at(-1).value-r.series.at(-1).cost)}}</dd>
<dt>実現損益 ($)</dt><dd>{{signed(r.realized)}}</dd><dt>含み損益 ($)</dt><dd>{{signed(r.unrealized)}}</dd></dl>
<dl><dt>最大ドローダウン</dt><dd>{{fmt(r.dd)}}%</dd><dt>シャープレシオ</dt><dd>{{fmt(r.sharpe)}}</dd><dt>取引数</dt><dd>{{r.count}}</dd><dt>勝率</dt><dd>{{fmt(r.win)}}%</dd><dt>プロフィットファクター</dt><dd>{{fmt(r.factor)}}</dd><dt>平均保有時間</dt><dd>{{fmt(r.seconds,0)}} 秒</dd></dl></div>
<h2>損益 ($)</h2><div class="row"><span v-for="(v,k) in {...r.modes,...r.groups}">{{k}}　<b :class="tone(v)">{{signed(v)}}</b></span></div></section></template>
