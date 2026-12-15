<script setup lang="ts">defineProps<{items:any[]}>()</script>
<template><table v-if="items?.length"><thead><tr><th v-for="k in ['時刻 ET','銘柄','売買','株数','約定価格','手数料','実現損益 ($)','理由']">{{k}}</th></tr></thead>
<tbody><tr v-for="f in items"><td>{{et(f.time)}}</td><td>{{f.symbol}}</td><td>{{f.side}}</td><td>{{f.qty}}</td><td>{{usd(f.price)}}</td><td>{{usd(f.fee)}}</td><td :class="tone(f.profit)">{{signed(f.profit)}}</td><td>{{f.reason}}</td></tr></tbody></table><p v-else>約定なし</p></template>
