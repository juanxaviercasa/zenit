// Dataset names and formats verified in the owner's Kaggle account.
export const profiles = {
  chat: {id:'chat',name:'Conversación y código',model:'Hermes · Qwen Coder',kind:'chat',datasets:['juanxaviercasa/qwen2-5-coder-abliterated-suite-gguf','juanxaviercasa/hermes-agent-suite-gguf'],note:'Texto, código, documentos y dictado.'},
  image: {id:'image',name:'Crear imagen',model:'FLUX.1 Schnell GGUF',kind:'image',datasets:['juanxaviercasa/flux1-schnell-pack'],note:'Imagen desde texto. Cuatro pasos, hasta 768 × 768.'},
  video: {id:'video',name:'Crear video · experimental',model:'Wan 2.2 TI2V 5B',kind:'video',datasets:['juanxaviercasa/wan22-ti2v-5b-video'],note:'Video corto desde texto. Experimental en T4; puede agotar la memoria.'},
};
export const publicCatalog = () => Object.values(profiles).map(({datasets,...p})=>p);
