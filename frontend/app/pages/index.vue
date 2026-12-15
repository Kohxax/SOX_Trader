<script setup lang="ts">
const d=useDesk(),a=computed(()=>d.a),latest=computed(()=>d.s.decisions?.[0])
</script>
<template>
<div class="stats"><section v-for="([title,base]) in [['総資産',null],['本日損益',a.base],['累計損益',a.initial],['買付余力',null]]">
<small>{{title}}</small>
<template v-if="base"><b :class="tone(a.value-base)">{{signed(a.value-base)}} USD</b><span :class="tone(a.value-base)">{{signed(100*(a.value/base-1))}}%</span></template>
<template v-else-if="!a.run"><b>—</b></template>
<template v-else><b>{{usd(title==='総資産'?a.value:a.cash)}}</b><small>¥{{fmt((title==='総資産'?a.value:a.cash)*a.settings?.rate,0)}}</small></template></section></div>
<div class="grid"><Price/><section><h2>AI判断　<small>{{et(latest?.time,false)}}</small></h2>
<div class="row"><b class="big">{{latest?.answer?.target||'—'}}</b>{{latest?.reason}}</div>
<p>次回判断　{{a.inflight?'判断中':a.status==='稼働中'&&d.s.ready?et(a.next,false):'—'}}</p>
<h2>保有状況　{{a.symbol||''}}</h2>
<dl><dt>投入率 / 上限</dt><dd>{{fmt(100*a.qty*a.bid/a.value)}} / {{a.settings?.cap??'—'}}%</dd>
<dt>株数</dt><dd>{{a.qty??'—'}}</dd><dt>平均単価</dt><dd>{{usd(a.qty?a.avg:null)}}</dd>
<dt>含み損益 ($)</dt><dd :class="tone(a.unrealized)">{{signed(a.unrealized)}}</dd><dt>利確価格</dt><dd>{{usd(a.take)}}</dd><dt>損切り価格</dt><dd>{{usd(a.stop)}}</dd></dl>
<p v-if="a.order">{{a.order.reason}} · 約定待ち</p></section></div>
<div class="grid"><section><h2>直近の取引</h2><Fills :items="d.s.fills"/></section><News :limit="4"/></div>
</template>
