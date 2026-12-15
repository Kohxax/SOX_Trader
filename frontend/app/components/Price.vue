<script setup lang="ts">
const props=defineProps<{market?:boolean}>()
type ChartData={rows:any[],trades:{time:number,side:'買'|'売'}[]}
const d=useDesk(),sym=ref('SOXL'),tf=ref('1')
const plot=ref<ChartData & {symbol:string,period:string}>()
const currentPlot=computed(()=>plot.value?.symbol===sym.value&&plot.value.period===tf.value?plot.value:undefined)
const info=computed(()=>d.s.market?.[sym.value])
const quote=computed(()=>d.s.quotes?.[sym.value])
const bar=computed(()=>info.value?.last[tf.value])
watch([sym,tf,()=>bar.value?.time],async([symbol,period],__,cleanup)=>{
  let valid=true
  cleanup(()=>valid=false)
  const data=await $fetch<ChartData>('/api/bars/'+symbol+'/'+period,{query:{include_trades:true}})
  if(valid)plot.value={symbol,period,...data}
},{immediate:true})
</script>
<template><section><div class="row"><div class="tabs"><button v-for="k in ['SOXL','SOXS']" :class="{active:k===sym}" @click="sym=k">{{k}}</button></div>
<div class="tabs" v-if="market"><button v-for="(label,k) in {'1':'1分','5':'5分','15':'15分','60':'1時間','D':'日足'}" :class="{active:tf===String(k)}" @click="tf=String(k)">{{label}}</button></div><small v-else>1分足</small></div>
<div class="row"><b class="big">{{usd(quote?.bid??bar?.close)}}</b><span :class="tone(info?.change)">{{signed(info?.change)}}%</span><small>{{et(quote?.time??bar?.time)}} ET {{!quote||d.now-quote.time>5?'気配遅延・欠損':''}}</small></div>
<p>出来高 {{fmt(bar?.volume,0)}}　 EMA 9 / 21 / 50 / 200</p>
<Plot :rows="currentPlot?.rows??[]" :trades="currentPlot?.trades"/>
<template v-if="market"><p>Bid {{usd(quote?.bid)}} × {{quote?.bn??'—'}}　 Ask {{usd(quote?.ask)}} × {{quote?.an??'—'}}</p>
<div class="row"><small v-for="k in ['ema9','ema21','ema50','ema200','rsi','atr','adx','macd','signal','upper','lower','vwap','relative']">{{k.toUpperCase()}}　{{fmt(bar?.[k])}}</small></div></template></section></template>
