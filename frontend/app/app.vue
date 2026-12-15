<script setup lang="ts">
import {ChartCandlestick,LayoutDashboard,Activity,BrainCircuit,History,ChartNoAxesCombined,Settings,Menu,Play,Pause,Square} from 'lucide-vue-next'
const links=[['/','概要',LayoutDashboard],['/market','市場',Activity],['/decisions','AI判断',BrainCircuit],['/history','取引履歴',History],['/performance','成績',ChartNoAxesCombined],['/settings','設定',Settings]] as const
const d=useDesk(), show=ref(false),route=useRoute()
let stop:()=>void
onMounted(()=>stop=d.connect())
onUnmounted(()=>stop?.())
</script>
<template><v-app>
<header><strong><ChartCandlestick size="29"/>SOX Trader</strong><button class="mobile" aria-label="メニュー" @click="show=!show"><Menu/></button>
<span class="pill">ペーパー · {{d.online?d.a.status||'未設定':'未接続'}}</span><small>ET　{{et(d.now)}}　{{d.s.phase}}</small></header>
<div class="shell"><nav :class="{show}"><NuxtLink v-for="[path,label,icon] in links" :key="path" :to="path" @click="show=false"><component :is="icon" :size="20"/>{{label}}</NuxtLink></nav>
<main><div class="row title"><h1>{{links.find(l=>l[0]===route.path)?.[1]}}</h1>
<template v-if="route.path==='/'">
<v-btn color="primary" :disabled="!d.online||!d.a.run||!['停止','一時停止'].includes(d.a.status)" @click="d.control('開始')"><Play/>開始</v-btn>
<v-btn :disabled="!d.online||!['待機中','稼働中'].includes(d.a.status)" @click="d.control('一時停止')"><Pause/>一時停止</v-btn>
<v-btn variant="outlined" :disabled="!d.online||!d.a.run" @click="d.control('全決済停止')"><Square/>全決済停止</v-btn></template></div>
<p v-if="d.problem||d.s.message" class="down">{{d.problem||d.s.message}}</p>
<p v-if="d.s.error && d.now-d.s.error.time<300" class="down">{{et(d.s.error.time)}}　{{d.s.error.message}}</p>
<NuxtPage/></main></div>
</v-app></template>
<style>
body .v-application{font:14px/1.55 "Segoe UI","Yu Gothic UI",Meiryo,sans-serif;font-variant-numeric:tabular-nums;color:#f3f3f4}
header,strong,.row,nav a,.tabs{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
header{min-height:76px;padding:15px 28px;border-bottom:1px solid #ffffff18}
strong{font-size:21px;margin-right:auto}.pill,.tabs{background:#29292c;border-radius:30px;padding:7px 14px;font-size:13px}
.shell{display:grid;grid-template-columns:208px minmax(0,1fr);flex:1}
nav{border-right:1px solid #ffffff18;padding:24px 14px}
nav a{padding:13px 20px;border-radius:28px;margin-bottom:5px;gap:16px}
a{color:inherit;text-decoration:none}a:hover,button:hover{color:white;background:#ffffff09}
nav a,small,dt,th,p,.tabs{color:#b7b7bc;font-weight:400}small,th{font-size:13px}
.router-link-active,.tabs .active{background:#404043;color:#fff}
main{padding:24px 30px;max-width:1680px;width:100%;margin:auto;margin-top:0;min-width:0}
h1,h2,b{font-weight:600}h1{font-size:26px;margin-right:auto}h2{font-size:17px;margin-bottom:16px}
.title,p{margin-bottom:16px}.grid,.stats,.pair{display:grid;gap:16px;margin-bottom:16px;grid-template-columns:minmax(0,2fr) minmax(300px,1fr)}
.stats{grid-template-columns:repeat(4,1fr)}.pair{grid-template-columns:repeat(2,minmax(0,1fr))}
section{background:#1c1c1e;border-radius:20px;padding:20px;min-width:0;overflow:auto}
section+section:not(.grid>*,.stats>*,.pair>*){margin-top:16px}
.stats b,.big{display:block;font-size:clamp(20px,2vw,30px);margin:6px 0}
.up{color:#60dfb2}.down{color:#ff8592}
dl{display:grid;grid-template-columns:1fr auto;gap:13px}dd{text-align:right}
.tabs{width:fit-content;gap:2px;padding:4px}.tabs button{padding:6px 13px;border-radius:22px}
table{border-collapse:collapse;width:100%;white-space:nowrap}td,th{text-align:right;padding:12px 8px;border-bottom:1px solid #ffffff12}td:first-child,th:first-child{text-align:left}
article,details{padding:13px 0;border-top:1px solid #ffffff18}summary{cursor:pointer}
pre{white-space:pre-wrap;overflow-wrap:anywhere;color:#b7b7bc;font-size:12px}
.v-btn svg{width:16px;margin-right:6px}.mobile{display:none}
@media(max-width:1100px){.grid,.pair{grid-template-columns:100%}.stats{grid-template-columns:repeat(2,1fr)}}
@media(max-width:780px){.shell{display:block}.mobile{display:flex;order:-1}nav{display:none}nav.show{display:block}header,main{padding:14px}header small{width:100%}section{padding:15px}.stats,.grid,.pair{gap:10px}.title h1{width:100%}.title{gap:5px}.title .v-btn{padding:0 10px;font-size:12px}.stats b{font-size:18px}}
</style>
