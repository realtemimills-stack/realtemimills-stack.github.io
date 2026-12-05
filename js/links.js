fetch('/data/site.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){var L=d.links_page;if(!L||!L.links||!L.links.length)return;
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function ok(u){u=String(u||'').trim();return !/^\s*javascript:/i.test(u)&&u?u:''}
if(L.intro)document.getElementById('olfLI').textContent=L.intro;
var hub=L.links.some(function(x){return /music-hub/.test(x.url||'')});
document.getElementById('olfLinks').innerHTML=(hub?'':'<a class="lk" href="/music-hub.html">Olificec Music Hub</a>')+L.links.map(function(x){var u=ok(x.url);return u?'<a class="lk" href="'+e(u)+'">'+e(x.label)+'</a>':''}).join('')}).catch(function(){});
