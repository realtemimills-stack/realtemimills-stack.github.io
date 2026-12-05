document.getElementById('today').textContent=new Date().toDateString();
function img(e){var m=e.media$thumbnail?e.media$thumbnail.url.replace(/\/s72(-c)?\//,'/w600/'):'';if(!m){var c=(e.content||e.summary||{}).$t||'';var r=c.match(/<img[^>]+src="([^"]+)"/);m=r?r[1]:''}return m}
function link(e){for(var i=0;i<e.link.length;i++)if(e.link[i].rel=='alternate')return e.link[i].href;return '#'}
function labs(e){return (e.category||[]).map(function(c){return c.term.toLowerCase()}).join(' ')}
function q(s){return encodeURIComponent(s)}
function share(p){var u=p.u.replace(/^http:/,'https:'),t=p.t.replace(/<[^>]*>/g,'');return '<div class="share">'+
 '<a class="s-wa" target="_blank" rel="noopener" href="https://wa.me/?text='+q(t+' '+u)+'">WhatsApp</a>'+
 '<a class="s-x" target="_blank" rel="noopener" href="https://twitter.com/intent/tweet?text='+q(t)+'&url='+q(u)+'">X</a>'+
 '<a class="s-fb" target="_blank" rel="noopener" href="https://www.facebook.com/sharer/sharer.php?u='+q(u)+'">Facebook</a>'+
 '<a class="s-tg" target="_blank" rel="noopener" href="https://t.me/share/url?url='+q(u)+'&text='+q(t)+'">Telegram</a>'+
 '<button class="s-cp" type="button" data-u="'+u.replace(/"/g,'&quot;')+'">Copy link</button></div>'}
document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('.s-cp');if(!b)return;e.preventDefault();var u=b.dataset.u;
 (navigator.clipboard?navigator.clipboard.writeText(u):Promise.reject()).then(function(){b.textContent='Copied!'},function(){prompt('Copy this link:',u)});setTimeout(function(){b.textContent='Copy link'},1500)});
function render(d){
  var E=(d.feed.entry||[]).map(function(e){return{t:e.title.$t,u:link(e),i:img(e),l:labs(e)+' '+e.title.$t.toLowerCase(),d:new Date(e.published.$t).toDateString(),c:(e.category&&e.category[0])?e.category[0].term:'Music'}});
  if(!E.length)return;
  window.olfTickB=E.slice(0,8).map(function(p){return '<a href="'+p.u+'">🔥 '+p.t+'</a>'}).join('');if(window.olfPaintTick)olfPaintTick();else document.getElementById('tick').innerHTML=olfTickB;
  function card(p){return '<div class="card fwrap"><a href="'+p.u+'">'+(p.i?'<img src="'+p.i+'" alt="">':'')+'<div class="cap"><span class="tag">'+p.c+'</span><br>'+p.t+'</div></a>'+share(p)+'</div>'}
  document.getElementById('feat').innerHTML=card(E[0])+'<div class="side">'+E.slice(1,3).map(card).join('')+'</div>';
  document.getElementById('recent').innerHTML=E.slice(0,10).map(function(p){return '<li><a href="'+p.u+'">'+p.t+'</a></li>'}).join('');
  var used={},off=3;
  document.querySelectorAll('.list').forEach(function(L){
    var re=new RegExp(L.dataset.k),pick=E.filter(function(p){return re.test(p.l)}).slice(0,6);
    if(pick.length<4){var rest=E.slice(off,off+6);off+=6;if(!rest.length)rest=E.slice(0,6);pick=pick.concat(rest).slice(0,6)}
    L.innerHTML=pick.map(function(p){return '<div class="item"><a href="'+p.u+'">'+(p.i?'<img src="'+p.i+'" alt="">':'<img alt="">')+'</a><div class="tx"><a href="'+p.u+'"><h3>'+p.t+'</h3></a><small>'+p.d+'</small>'+share(p)+'</div></div>'}).join('');
  });
}

(function(){
var FEEDS=[["NotjustOk","https://notjustok.com/feed/"],["Tooxclusive","https://tooxclusive.com/feed/"],["BellaNaija","https://www.bellanaija.com/feed/"],["JustNaija","https://justnaija.com/feed/"],["NaijaVibes","https://www.naijavibes.com/feed"],["TheNET.ng","https://www.thenet.ng/feed/"]];
var KEY="olf_naija_v1",box=document.getElementById('naijaList');
function txt(h){var d=document.createElement('div');d.innerHTML=h||'';return (d.textContent||'').replace(/\s+/g,' ').trim()}
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function thumb(it){if(it.thumbnail)return it.thumbnail;if(it.enclosure&&it.enclosure.link&&/image/.test(it.enclosure.type||'image'))return it.enclosure.link;var m=((it.content||'')+(it.description||'')).match(/<img[^>]+src=["']([^"']+)["']/i);return m?m[1]:''}
function draw(items){
 if(!items.length){document.getElementById('around').style.display='none';return}
 box.innerHTML=items.slice(0,12).map(function(p){var t=esc(p.t),u=esc(p.u);
  return '<div class="item"><a href="'+u+'" target="_blank" rel="noopener nofollow">'+(p.i?'<img src="'+esc(p.i)+'" alt="" loading="lazy" referrerpolicy="no-referrer">':'<img alt="">')+'</a><div class="tx"><a href="'+u+'" target="_blank" rel="noopener nofollow"><h3>'+t+'</h3></a><p>'+esc(p.x)+'</p><small><span class="src">'+esc(p.s)+'</span>'+esc(p.d)+' · <a href="'+u+'" target="_blank" rel="noopener nofollow" style="color:#d71920">Read on '+esc(p.s)+' »</a></small></div></div>'}).join('');
 box.querySelectorAll('img[src]').forEach(function(im){im.addEventListener('error',function(){im.removeAttribute('src')})});
}
try{var c=JSON.parse(localStorage.getItem(KEY)||'null');if(c&&Date.now()-c.at<18e5&&c.items.length){draw(c.items);return}}catch(e){}
fetch('/data/naija-news.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(j){if(!j.items||!j.items.length)throw 0;var t=Date.parse(j.generated_at||'')||0;if(Date.now()-t>3*864e5)throw 0;draw(j.items)}).catch(live);
function live(){Promise.all(FEEDS.map(function(f){return fetch('https://api.rss2json.com/v1/api.json?rss_url='+encodeURIComponent(f[1])).then(function(r){return r.json()}).then(function(j){
  if(j.status!=='ok')return[];return (j.items||[]).slice(0,4).map(function(it){var x=txt(it.description);x=x.replace(/The post .*appeared first on.*$/i,'');
   return{s:f[0],t:txt(it.title),u:it.link,i:thumb(it),x:x.length>140?x.slice(0,137).replace(/\s\S*$/,'')+'…':x,ts:Date.parse((it.pubDate||'').replace(' ','T')+'Z')||0,d:it.pubDate?new Date((it.pubDate||'').replace(' ','T')+'Z').toDateString():''}})}).catch(function(){return[]})}))
.then(function(all){var items=[],seen={};
 all.forEach(function(a){a.sort(function(x,y){return y.ts-x.ts})});
 for(var i=0;i<4;i++)all.forEach(function(a){if(a[i]&&!seen[a[i].u]&&/^https?:/.test(a[i].u)){seen[a[i].u]=1;items.push(a[i])}});
 try{localStorage.setItem(KEY,JSON.stringify({at:Date.now(),items:items}))}catch(e){}
 draw(items)});}
})();

(function(){
function $(i){return document.getElementById(i)}
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function md(s){return esc(s).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>').replace(/\n/g,'<br>')}
function url(u){u=String(u||'').trim();return /^(https?:|mailto:|tel:|\/|#|[\w.\-]+(\/|\.html|$))/i.test(u)&&!/^javascript:/i.test(u)?u:''}
function txt(i,v){var e=$(i);if(e&&v!=null&&v!=='')e.textContent=v}
function a(l,u,cls){u=url(u);return u?'<a class="'+(cls||'btn')+'" href="'+esc(u)+'"'+(/^https?:/i.test(u)?' target="_blank" rel="noopener"':'')+'>'+esc(l)+'</a>':''}
function pd(d){var m=/^(\d{4})-(\d\d)-(\d\d)$/.exec(String(d||''));return m?new Date(+m[1],m[2]-1,+m[3]):new Date(d)}
function day(d){var t=pd(d);return isNaN(t)?esc(d):t.toDateString()}
window.olfPaintTick=function(){var e=$('tick');if(!e)return;var A=window.olfTickA||'';var B=window.olfTickB;if(B==null&&!A)return;e.innerHTML=A+(B||'')};
fetch('/data/site.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){
 txt('olfTop',d.top_bar_text);
 var an=d.announcement||{};txt('olfTickLabel',an.label);
 if(an.text){var u=url(an.link);window.olfTickA=u?'<a href="'+esc(u)+'">📣 '+esc(an.text)+'</a>':'<a>📣 '+esc(an.text)+'</a>';olfPaintTick()}
 var h=d.hero||{},H=$('olfHero');
 if(H&&h.show&&h.headline){H.className='olf-hero';H.innerHTML=(url(h.image)?'<img src="'+esc(h.image)+'" alt="">':'')+'<div class="in"><h1>'+esc(h.headline)+'</h1>'+(h.subtitle?'<p>'+md(h.subtitle)+'</p>':'')+(h.button_text?a(h.button_text,h.button_link):'')+'</div>';H.hidden=false}
 var f=d.featured_artist||{};
 if(f.heading)txt('olfArtH',f.heading);
 if(f.image!=null){var im=$('olfArtImg');if(im){if(f.image){im.style.display='';im.src=f.image;im.alt=f.name||''}else im.style.display='none'}}
 if(f.name||f.text)$('olfArtP').innerHTML=(f.name?'<b>'+esc(f.name)+'</b>'+(f.text?' - ':''):'')+md(f.text||'');
 if(f.buttons&&f.buttons.length)$('olfArtBtns').innerHTML=f.buttons.map(function(b){return a(b.label,b.link)}).join('\n');
 var sb=d.sidebar||{},c=sb.community||{},sh=sb.share||{},ad=sb.advertise||{};
 txt('olfComH',c.title);txt('olfComP',c.text);if(c.button_text){var b=$('olfComB');b.textContent=c.button_text;if(url(c.button_link))b.href=c.button_link}
 txt('olfShH',sh.title);txt('olfShP',sh.text);
 txt('olfAdH',ad.title);txt('olfAdP',ad.text);if(ad.button_text){var b2=$('olfAdB');b2.textContent=ad.button_text;if(url(ad.button_link))b2.href=ad.button_link}
 var n=d.news||{},N=$('olfNews');
 if(N&&n.show&&n.items&&n.items.length){N.className='board olf-news';N.innerHTML='<h2><span>'+esc(n.heading||'Olificec News')+'</span></h2><div class="list">'+n.items.map(function(p){var u=url(p.link)||'#';
  return '<div class="item"><a href="'+esc(u)+'">'+(url(p.image)?'<img src="'+esc(p.image)+'" alt="" loading="lazy">':'<img alt="">')+'</a><div class="tx"><a href="'+esc(u)+'"><h3>'+esc(p.title)+'</h3></a>'+(p.text?'<p>'+md(p.text)+'</p>':'')+'<small>'+(p.date?day(p.date):'')+'</small></div></div>'}).join('')+'</div>';N.hidden=false}
 var s=d.featured_songs||{},S=$('olfSongs');
 if(S&&s.show&&s.songs&&s.songs.length){S.innerHTML='<h2><span>'+esc(s.heading||'Featured Songs')+'</span></h2><div class="list">'+s.songs.map(function(x){
  return '<div class="olf-song">'+(url(x.cover)?'<img src="'+esc(x.cover)+'" alt="" loading="lazy">':'')+'<div class="tx"><h3>'+esc(x.title)+(x.artist?' <small style="color:#777">· '+esc(x.artist)+'</small>':'')+'</h3>'+(url(x.audio)?'<audio controls preload="none" src="'+esc(x.audio)+'"></audio>':'')+(x.link?a('Listen / Buy',x.link):'')+'</div></div>'}).join('')+'</div>';S.hidden=false}
 var ev=d.events||{},V=$('olfEvents'),t0=new Date();t0.setHours(0,0,0,0);
 if(ev.items)ev.items=ev.items.filter(function(x){var t=pd(x.date);return !x.date||isNaN(t)||t>=t0});
 if(V&&ev.show&&ev.items&&ev.items.length){V.innerHTML='<h2><span>'+esc(ev.heading||'Upcoming Shows')+'</span></h2><div class="list">'+ev.items.map(function(x){var t=pd(x.date);
  var dt=isNaN(t)?esc(x.date||''):t.toLocaleDateString('en-GB',{day:'numeric'})+'<br><small>'+t.toLocaleDateString('en-GB',{month:'short'}).toUpperCase()+'</small>';
  return '<div class="olf-ev"><div class="dt">'+dt+'</div><div><h3>'+esc(x.title)+'</h3>'+(x.venue?'<p>📍 '+esc(x.venue)+'</p>':'')+(x.time?'<p>🕒 '+esc(x.time)+'</p>':'')+(x.details?'<p>'+md(x.details)+'</p>':'')+(x.link?a(x.link_text||'Details',x.link):'')+'</div></div>'}).join('')+'</div>';V.hidden=false}
 var fx='',ct=d.contact||{};
 if(d.show_social_in_footer&&d.social_links)fx+='<div style="margin-bottom:8px">'+d.social_links.map(function(x){var u=url(x.url);return u?'<a href="'+esc(u)+'" target="_blank" rel="noopener">'+esc(x.name)+'</a>':''}).join('')+'</div>';
 if(ct.show_in_footer)fx+='<p>'+[ct.location?esc(ct.location):'',ct.email?'<a href="mailto:'+esc(ct.email)+'">'+esc(ct.email)+'</a>':'',ct.phone?'<a href="tel:'+esc(ct.phone.replace(/\s/g,''))+'">'+esc(ct.phone)+'</a>':''].filter(Boolean).join(' · ')+'</p>';
 if(fx)$('olfFootExtra').innerHTML=fx;
 txt('olfFoot',d.footer_text);
}).catch(function(){});
})();

fetch('/data/youtube.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(j){var V=(j.videos||[]).slice(0,4),S=document.getElementById('olfYT');if(!V.length||!S)return;
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
S.innerHTML='<h2><span>Latest on YouTube</span><a href="'+e(j.channel||'https://www.youtube.com/@temimillsmusic')+'" target="_blank" rel="noopener">Subscribe »</a></h2><div class="list">'+V.map(function(v){var u=/^https:\/\/(www\.)?youtube\.com\//.test(v.url)?v.url:'https://www.youtube.com/watch?v='+encodeURIComponent(v.id);var d=new Date(v.published);
 return '<div class="item"><a href="'+e(u)+'" target="_blank" rel="noopener"><img src="https://i.ytimg.com/vi/'+encodeURIComponent(v.id)+'/hqdefault.jpg" alt="" loading="lazy"></a><div class="tx"><a href="'+e(u)+'" target="_blank" rel="noopener"><h3>▶ '+e(v.title)+'</h3></a><small>'+(isNaN(d)?'':d.toDateString())+'</small>'+(window.share?share({u:u,t:v.title}):'')+'</div></div>'}).join('')+'</div>';S.hidden=false}).catch(function(){});

(function(){var im=document.getElementById('olfArtImg');if(!im)return;function h(){if(!im.getAttribute('src')||(im.complete&&!im.naturalWidth))im.style.display='none'}im.addEventListener('error',function(){im.style.display='none'});im.addEventListener('load',function(){im.style.display=''});h()})();

function olfIso(v){var m=/(\d{4})-(\d\d)-(\d\d)(?:[ T](\d{1,2}):(\d\d)(?:\s*(AM|PM))?)?/i.exec(String(v||''));if(!m)return String(v||'');var h=+(m[4]||0);if(m[6]){h=h%12+(/pm/i.test(m[6])?12:0)}return m[1]+'-'+m[2]+'-'+m[3]+'T'+(h<10?'0':'')+h+':'+(m[5]||'00')+':00-05:00'}
/* Blog posts: same-origin JSON first (fast), Blogger feed only as a late fallback */
(function(){
 function blogger(){var s=document.createElement('script');s.async=true;s.src='https://www.blogger.com/feeds/8442382260057193117/posts/default?alt=json-in-script&max-results=15&callback=render';document.body.appendChild(s)}
 function later(){(window.requestIdleCallback||function(f){setTimeout(f,1500)})(blogger)}
 fetch('/data/blog.json').then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(j){var P=j.posts||[];if(!P.length)throw 0;
  render({feed:{entry:P.map(function(p){return{title:{$t:p.title},link:[{rel:'alternate',href:p.url}],media$thumbnail:p.image?{url:p.image}:null,published:{$t:olfIso(p.published)},category:(p.labels||[]).map(function(t){return{term:t}})}})}});
 }).catch(function(){if(document.readyState==='complete')later();else window.addEventListener('load',later)});
})();
if ("serviceWorker" in navigator) window.addEventListener("load", function () { navigator.serviceWorker.register("/sw.js").catch(function () {}); });
