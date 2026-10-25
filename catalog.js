// Only these adapters can start compute. Other datasets are inventory, not runnable profiles.
export const profiles = {
 chat:{id:'chat',name:'Conversación y copy',model:'Qwen 2.5 7B Instruct · Q4',kind:'chat',datasets:['juanxaviercasa/qwen2-5-7b-instruct-gguf'],note:'Conversar, redactar y explorar. GGUF verificado: 4.68 GB. Motor nuevo pendiente de prueba en GPU.'},
 coding:{id:'coding',name:'Programación',model:'Qwen Coder',kind:'chat',datasets:['juanxaviercasa/qwen2-5-coder-abliterated-suite-gguf'],note:'Crear, depurar y ejecutar pruebas en el espacio de programación. Solo carga el dataset de código.'},
 browser:{id:'browser',name:'Navegador y agentes',model:'Hermes Agent',kind:'chat',datasets:['juanxaviercasa/hermes-agent-suite-gguf'],note:'Objetivos en Chromium remoto. El agente requiere revisión; las capturas muestran el avance.'},
 research:{id:'research',name:'Investigación · experimental',model:'Qwen 3 8B · Q4',kind:'chat',datasets:['juanxaviercasa/qwen3-8b-research'],note:'Análisis y planificación. GGUF verificado: 5.03 GB. No incluye todavía búsqueda web ni RAG con citas.'},
 image:{id:'image',name:'Imágenes y diseño',model:'FLUX.1 Schnell GGUF',kind:'image',datasets:['juanxaviercasa/flux1-schnell-pack'],note:'Generación de imágenes; el lienzo de dibujo funciona por separado.'},
 video:{id:'video',name:'Video · experimental',model:'Wan 2.2 TI2V 5B',kind:'video',datasets:['juanxaviercasa/wan22-ti2v-5b-video'],note:'Video sin audio: 1280 × 704, unos 2 segundos. Flujo de referencia validado.'},
 video_ltx:{id:'video_ltx',name:'Video con audio',model:'LTX-2.5 Distilled · Q4',kind:'video',datasets:['juanxaviercasa/ltx25-video-audio-core','juanxaviercasa/ltx25-gemma4-int8'],note:'640 × 384, 97 cuadros a 24 fps (unos 4 s), con audio. Validado en T4; el arranque copia y verifica unos 34 GB de modelos propios.'}
};
export const publicCatalog=()=>Object.values(profiles).map(({datasets,...p})=>({...p,datasets}));
