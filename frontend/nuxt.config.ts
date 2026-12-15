export default defineNuxtConfig({
  ssr:false, modules:['@pinia/nuxt'], build:{transpile:['vuetify']},
  app:{head:{title:'SOX Trader',htmlAttrs:{lang:'ja'}}}
})
