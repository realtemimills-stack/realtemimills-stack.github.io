fetch('/data/site.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){var L=d.links_page;if(!L||!L.links||!L.links.length)return;
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function ok(u){u=String(u||'').trim();return !/^\s*javascript:/i.test(u)&&u?u:''}
document.getElementById('olfLinks').innerHTML='<h2>'+e(L.title||'Temi Mills · Olificec')+'</h2><p>'+e(L.intro||'')+'</p>'+L.links.map(function(x){var u=ok(x.url);return u?'<a class="btn" style="display:block;text-align:center" href="'+e(u)+'">'+e(x.label)+'</a>':''}).join('')}).catch(function(){});
