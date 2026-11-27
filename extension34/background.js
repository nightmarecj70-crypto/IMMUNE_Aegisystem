// Alcance fijo del laboratorio: no inspeccionar navegación externa.
const origin = 'http://127.0.0.1:8765';
let state = {blocked: 0, allowed: 0, hostErrors: 0};
async function intercept(details) {
  const url = new URL(details.url);
  if (url.origin !== origin) return {};
  // Estas rutas se deniegan incluso si el host falta o devuelve algo inesperado.
  const sensitive = ['/blocked','/submit','/download'].includes(url.pathname);
  try {
    let timer;
    const reply = await Promise.race([
      browser.runtime.sendNativeMessage('immune_lab34', {path:url.pathname, method:details.method}),
      new Promise((_, reject) => {timer=setTimeout(() => reject(new Error('timeout')),1500);})
    ]).finally(() => clearTimeout(timer));
    if (sensitive || !reply || reply.decision !== 'allow') {state.blocked++;return {cancel:true};}
    state.allowed++; return {};
  } catch (_) {state.hostErrors++;state.blocked++;return {cancel:true};}
}
browser.webRequest.onBeforeRequest.addListener(intercept,{urls:['http://127.0.0.1/*']},['blocking']);
browser.runtime.onMessage.addListener(() => Promise.resolve({...state,scope:origin,trustAutoAdded:false}));
