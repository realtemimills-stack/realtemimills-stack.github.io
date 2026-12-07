/* olf-compat: tiny shims so old Android browsers (Chrome 37+, UC, KaiOS) run this file */
(function(){if(window.NodeList&&!NodeList.prototype.forEach)NodeList.prototype.forEach=Array.prototype.forEach;
var E=window.Element&&Element.prototype;if(E&&!E.matches)E.matches=E.msMatchesSelector||E.webkitMatchesSelector;
if(E&&!E.closest)E.closest=function(s){var n=this;while(n&&n.nodeType===1){if(n.matches(s))return n;n=n.parentNode}return null};
if(E&&!E.remove)E.remove=function(){if(this.parentNode)this.parentNode.removeChild(this)};
if(!window.fetch&&window.Promise&&window.XMLHttpRequest)window.fetch=function(u){return new Promise(function(ok,no){var x=new XMLHttpRequest();x.open("GET",u,true);
x.onload=function(){var t=x.responseText;ok({ok:x.status>=200&&x.status<300,status:x.status,json:function(){return Promise.resolve(JSON.parse(t))},text:function(){return Promise.resolve(t)}})};
x.onerror=function(){no(new TypeError("network"))};x.send()})};})();
fetch('/data/site.json',{cache:'no-cache'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){var L=d.links_page;if(!L||!L.links||!L.links.length)return;
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function ok(u){u=String(u||'').trim();return !/^\s*javascript:/i.test(u)&&u?u:''}
if(L.intro)document.getElementById('olfLI').textContent=L.intro;
var hub=L.links.some(function(x){return /music-hub/.test(x.url||'')});
document.getElementById('olfLinks').innerHTML=(hub?'':'<a class="lk" href="/music-hub.html">Olificec Music Hub</a>')+L.links.map(function(x){var u=ok(x.url);return u?'<a class="lk" href="'+e(u)+'">'+e(x.label)+'</a>':''}).join('')}).catch(function(){});
