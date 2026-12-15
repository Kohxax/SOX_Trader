<script setup lang="ts">
import {createChart,createSeriesMarkers,CandlestickSeries,HistogramSeries,LineSeries,type SeriesMarker,type UTCTimestamp} from 'lightweight-charts'
const props=defineProps<{rows:any[],curve?:boolean,trades?:{time:number,side:'買'|'売'}[]}>()
const el=ref<HTMLElement>()
let chart:any
function draw(){
  if(!el.value)return
  chart?.remove()
  chart=createChart(el.value,{autoSize:true,layout:{background:{color:'#1c1c1e'},textColor:'#b7b7bc'},grid:{vertLines:{color:'#ffffff08'},horzLines:{color:'#ffffff0e'}},timeScale:{timeVisible:true},localization:{timeFormatter:(t:number)=>et(t)}})
  const data=[...new Map(props.rows.map(p=>[p.time,p])).values()]
  if(!props.curve){
    const upColor='#60dfb2',downColor='#ff8592'
    const candles=chart.addSeries(CandlestickSeries,{upColor,downColor,wickUpColor:upColor,wickDownColor:downColor,borderVisible:false})
    candles.setData(data)
    if(props.trades?.length){
      createSeriesMarkers(candles,props.trades.map<SeriesMarker<UTCTimestamp>>(({time,side})=>({
        time:time as UTCTimestamp,
        ...(side==='買'
          ? {position:'belowBar',shape:'arrowUp',color:upColor,text:'BUY'}
          : {position:'aboveBar',shape:'arrowDown',color:downColor,text:'SELL'})
      })))
    }
    const volume=chart.addSeries(HistogramSeries,{priceScaleId:'vol',priceFormat:{type:'volume'}})
    volume.priceScale().applyOptions({scaleMargins:{top:.83,bottom:0}})
    volume.setData(data.map(p=>({time:p.time,value:p.volume,color:(p.close>=p.open?upColor:downColor)+'66'})))
    chart.priceScale('right').applyOptions({scaleMargins:{top:.08,bottom:.22}})
  }
  const keys=props.curve?['value','dd']:['ema9','ema21','ema50','ema200']
  keys.forEach((k,i)=>{
    const line=chart.addSeries(LineSeries,{color:['#eee',props.curve?'#ff8592':'#babaca','#96969c','#727277'][i],lineWidth:1,priceScaleId:k==='dd'?'left':'right',priceLineVisible:false,lastValueVisible:false})
    line.setData(data.filter(p=>p[k]!=null).map(p=>({time:p.time,value:+p[k]})))
  })
  if(props.curve){chart.priceScale('left').applyOptions({visible:true});chart.timeScale().fitContent()}
}
onMounted(draw)
watch(()=>props.rows,draw)
onBeforeUnmount(()=>chart?.remove())
</script>
<template><div v-show="rows.length" ref="el" style="height:340px"/><p v-if="!rows.length">データなし</p></template>
