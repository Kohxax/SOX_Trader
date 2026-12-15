<script setup lang="ts">const tab=ref('fill')</script>
<template><div class="tabs" style="margin-bottom:16px"><button v-for="(v,k) in {fill:'約定',order:'注文',error:'障害'}" :class="{active:tab===k}" @click="tab=k">{{v}}</button></div><Journal :key="tab" :kind="tab"/></template>
