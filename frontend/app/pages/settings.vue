<script setup lang="ts">
const d=useDesk(),form=ref<any>({yen:100000,rate:null,cap:100,slip:1,fee:0,mode:'固定',notify:false})
watch(()=>d.a.run,()=>{if(d.a.settings)form.value={...d.a.settings}},{immediate:true})
</script>
<template><section style="max-width:660px"><h2>ペーパー口座</h2>
<v-text-field v-for="(label,k) in {yen:'初期資金（円）',rate:'1ドルあたりの円額',cap:'最大投入率（%）',slip:'片道スリッページ（bp）',fee:'手数料率（%）'}" v-model="form[k]" type="number" step="any" :label="label" variant="outlined"/>
<div class="row">判断間隔<div class="tabs"><button v-for="v in ['固定','可変']" :class="{active:v===form.mode}" @click="form.mode=v">{{v==='固定'?'毎分':'AIに任せる'}}</button></div></div>
<v-switch v-model="form.notify" color="primary" label="Discord 通知"/>
<div class="row"><v-btn color="primary" :disabled="!d.online||!form.rate||(d.a.run&&d.a.status!=='停止')" @click="d.control('新規運用',form)">新規運用</v-btn>
<v-btn :disabled="!d.online||!d.a.run||d.a.status==='稼働中'||form.yen!=d.a.settings?.yen||form.rate!=d.a.settings?.rate" @click="d.control('保存',form)">保存</v-btn></div></section></template>
