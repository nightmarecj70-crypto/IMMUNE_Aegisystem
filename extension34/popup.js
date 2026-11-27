browser.runtime.sendMessage({status:true}).then(s=>document.getElementById('state').textContent=JSON.stringify(s,null,2));
