// Doble del navegador: comprobar decisiones sin afirmar tráfico real interceptado.
const fs=require('fs'),vm=require('vm'),assert=require('assert');
let hook,fail=false,reply={decision:'allow'};
const context={URL,setTimeout,clearTimeout,browser:{runtime:{sendNativeMessage:async()=>{if(fail)throw Error('missing');return reply;},onMessage:{addListener:()=>{}}},webRequest:{onBeforeRequest:{addListener:f=>hook=f}}}};
vm.createContext(context);vm.runInContext(fs.readFileSync('extension34/background.js','utf8'),context);
(async()=>{
 for(const path of ['/blocked','/submit','/download'])assert.strictEqual((await hook({url:'http://127.0.0.1:8765'+path,method:'GET'})).cancel,true);
 assert.strictEqual((await hook({url:'http://127.0.0.1:8765/control',method:'GET'})).cancel,undefined);
 fail=true;assert.strictEqual((await hook({url:'http://127.0.0.1:8765/control',method:'GET'})).cancel,true);
 assert.strictEqual((await hook({url:'http://127.0.0.1:9999/control',method:'GET'})).cancel,undefined);
 fail=false;reply=null;assert.strictEqual((await hook({url:'http://127.0.0.1:8765/control',method:'GET'})).cancel,true);
 console.log('7 contrastes extension: OK (doble, no navegador real)');
})().catch(e=>{console.error(e);process.exitCode=1});
