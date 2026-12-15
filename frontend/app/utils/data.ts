import {defineStore} from 'pinia'
export const useDesk=defineStore('desk',()=>{
  const s=ref<any>({}), now=ref(Date.now()/1000), problem=ref('')
  const a=computed(()=>s.value.account||{})
  const online=computed(()=>now.value-s.value.time<6)
  async function control(action:string,settings?:any){
    problem.value=''
    try{await $fetch('/api/control',{method:'POST',body:{action,settings}})}
    catch{problem.value='操作を送信できませんでした。設定と接続を確認してください。'}
  }
  function connect(){
    let ws:WebSocket, timer:any, stopped=false
    const clock=setInterval(()=>now.value=Date.now()/1000,1000)
    function open(){
      ws=new WebSocket(location.origin.replace(/^http/,'ws')+'/ws')
      ws.onopen=async()=>{const data:any=await $fetch('/api/state');if(!s.value.time||data.time>=s.value.time)s.value=data}
      ws.onmessage=e=>s.value=JSON.parse(e.data)
      ws.onclose=()=>{if(!stopped)timer=setTimeout(open,2500)}
    }
    open()
    return ()=>{stopped=true;clearInterval(clock);clearTimeout(timer);ws.close()}
  }
  return {s,a,now,online,control,connect,problem}
})
export const fmt=(x:any,d=2)=>x==null||!Number.isFinite(+x)?'—':Number(x).toLocaleString('en-US',{minimumFractionDigits:d,maximumFractionDigits:d})
export const usd=(x:any)=>fmt(x)=='—'?'—':'$'+fmt(x)
export const signed=(x:any)=>fmt(x)=='—'?'—':(+x>0?'+':'')+fmt(x)
export const tone=(v:any)=>v>0?'up':v<0?'down':''
export const et=(t:any,day=true)=>!t?'—':new Date(t*1000).toLocaleString('ja-JP',{timeZone:'America/New_York',...(day?{month:'2-digit',day:'2-digit'}:{}),hour:'2-digit',minute:'2-digit',second:'2-digit'})
