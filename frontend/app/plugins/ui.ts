import 'vuetify/styles'
import {createVuetify} from 'vuetify'
import {VBtn,VApp,VTextField,VSwitch} from 'vuetify/components'
import {md3} from 'vuetify/blueprints'
export default defineNuxtPlugin(app=>{
  app.vueApp.use(createVuetify({blueprint:md3,components:{VBtn,VApp,VTextField,VSwitch},
    theme:{defaultTheme:'mono',themes:{mono:{dark:true,colors:{background:'#101011',surface:'#1c1c1e',primary:'#dedede','on-background':'#f3f3f4'}}}}}))
})
