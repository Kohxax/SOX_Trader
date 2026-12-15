<script setup lang="ts">
const props=defineProps<{kind:string}>()
const d=useDesk(),rows=ref<any[]>([]),page=ref<number[]>([])
watch([()=>props.kind,()=>page.value.at(-1),()=>d.s.fills?.[0]?.time,()=>d.s.decisions?.[0]?.time,()=>d.a.order?.created,()=>d.s.error?.time],async()=>{
 rows.value=await $fetch('/api/history/'+props.kind,{query:{before:page.value.at(-1),limit:50}})
},{immediate:true})
</script>
<template><section>
<Fills v-if="kind==='fill'" :items="rows"/>
<p v-else-if="!rows.length">履歴なし</p>
<details v-else v-for="r in rows" :key="r.id">
<summary>{{et(r.time)}}　{{r.answer?.target||r.target||r.message||'—'}}　{{r.reason}} {{r.status}}　{{r.input?.settings.mode}}</summary>
<template v-if="kind==='decision'"><p>判断後の騰落率　5分 {{signed(r.after5)}}%　15分 {{signed(r.after15)}}%</p>
<Fills :items="r.fills"/><p v-for="o in r.orders">{{et(o.time)}}　{{o.target}}　{{o.status}}　目標 {{o.goal??'—'}}株</p></template>
<template v-if="r.input">
<div class="pair">
<dl><dt>目標銘柄</dt><dd>{{r.answer?.target||'—'}}</dd>
<dt>上限に対する割合</dt><dd>{{r.answer?.allocation==='維持'?'維持':fmt(r.answer?.allocation,0)+'%'}}</dd>
<dt>利確 / 固定損切り</dt><dd>{{fmt(r.answer?.take_profit_pct)}}% / {{fmt(r.answer?.stop_loss_pct)}}%</dd>
<dt>トレーリング</dt><dd>{{fmt(r.answer?.trailing_pct)}}%</dd>
<dt>次回まで</dt><dd>{{r.answer?.next_check_seconds||60}} 秒</dd></dl>
<dl><dt>純資産 / 現金</dt><dd>{{usd(r.input.value)}} / {{usd(r.input.cash)}}</dd>
<dt>保有</dt><dd>{{r.input.symbol||'現金'}}　{{r.input.qty}}株</dd>
<dt>最大投入率</dt><dd>{{r.input.settings.cap}}%</dd>
<dt>手数料 / 滑り</dt><dd>{{r.input.settings.fee}}% / {{r.input.settings.slip}} bp</dd>
<dt>処理時間</dt><dd>{{fmt(r.seconds)}} 秒</dd></dl></div>
<p>{{r.model}}　v{{r.prompt}}　入力 {{fmt(r.usage?.input_tokens,0)}} / 出力 {{fmt(r.usage?.output_tokens,0)}} トークン</p>
<details v-for="(x,symbol) in r.input.market"><summary>{{symbol}}　{{signed(x.change)}}%　{{x.delayed?'遅延・欠損':''}}</summary>
<p v-if="r.input.quotes[symbol]">Bid {{usd(r.input.quotes[symbol].bid)}} / Ask {{usd(r.input.quotes[symbol].ask)}}</p>
<p>前日高安 {{usd(x.previous.high)}} / {{usd(x.previous.low)}}　ギャップ {{signed(x.gap)}}%　プレ高安 {{usd(x.preHigh)}} / {{usd(x.preLow)}}　出来高 {{fmt(x.preVolume,0)}}</p>
<div v-for="(bar,k) in x.last"><b>{{k==='D'?'日足':k+'分足'}}　{{et(bar?.time)}}</b>
<div class="row"><template v-for="(v,name) in bar"><small v-if="name!=='time'">{{name.toUpperCase()}} {{fmt(v)}}</small></template></div></div></details>
<article v-for="e in r.input.news"><small>公開 {{et(e.published)}}　取得 {{et(e.seen)}}</small><br>{{e.title}}</article>
<article v-for="e in r.input.events">{{e.scheduled}} UTC　{{e.title}}</article>
</template>
<p v-else-if="kind==='order'">目標 {{r.goal??'—'}}株　上限比 {{r.allocation}}%　受付 {{et(r.created/1e9)}}</p>
</details>
<div class="row" style="margin-top:16px"><v-btn v-if="page.length" @click="page.pop()">前へ</v-btn><v-btn v-if="rows.length===50" @click="page.push(rows[49].id)">次へ</v-btn></div>
</section></template>
