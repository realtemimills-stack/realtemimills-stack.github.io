
fetch('/data/status.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){
 function ago(t){var m=Math.round((Date.now()-Date.parse(t))/6e4);if(isNaN(m))return'';return m<60?m+' min ago':m<2880?Math.round(m/60)+' hours ago':Math.round(m/1440)+' days ago'}
 var t=d.last_update||d.last_check;document.getElementById('apLast').textContent=t?new Date(t).toLocaleString()+' ('+ago(t)+')':'not yet';
 var m=[];if(d.last_check)m.push('Last check: '+ago(d.last_check));if(d.changed&&d.changed.length)m.push('Updated: '+d.changed.join(', '));if(d.errors&&d.errors.length)m.push('⚠ '+d.errors.length+' source(s) had a problem; it retries next run.');
 document.getElementById('apMore').textContent=m.join(' · ');
}).catch(function(){document.getElementById('apLast').textContent='first run pending'});


(function(){
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
function money(n,c){var v=Math.round(n*100)/100;return (c==='USD'?'$':c==='NGN'?'₦':'')+v.toLocaleString(undefined,{minimumFractionDigits:0,maximumFractionDigits:2})+(c==='USD'||c==='NGN'?'':' '+e(c))}
function sum(map){var cs=Object.keys(map);return cs.length?cs.sort().map(function(c){return money(map[c],c)}).join(' + '):'—'}
function J(u){return fetch(u,{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json()})}
J('/data/earnings.json').then(function(d){
 var L=(d.entries||[]).filter(function(x){return x&&x.amount!=null&&x.amount!==''&&!isNaN(+x.amount)}),B=document.getElementById('earnBox');
 if(!L.length){B.innerHTML='<p><b>No earnings logged yet.</b> Your first payment will show here.</p>';return}
 var bySrc={},byMon={},tot={};
 L.forEach(function(x){var c=x.currency||'NGN',s=x.source||'Other',m=String(x.date||'').slice(0,7)||'Undated',a=+x.amount;
  (bySrc[s]=bySrc[s]||{})[c]=((bySrc[s]||{})[c]||0)+a;(byMon[m]=byMon[m]||{})[c]=((byMon[m]||{})[c]||0)+a;tot[c]=(tot[c]||0)+a});
 function mname(m){var p=/^(\d{4})-(\d\d)$/.exec(m);return p?new Date(+p[1],p[2]-1,1).toLocaleDateString('en-GB',{month:'long',year:'numeric'}):m}
 var h='<p style="font-size:16px;margin:4px 0 10px">All-time total: <b style="color:#5dff9e">'+sum(tot)+'</b> <small>('+L.length+' payment'+(L.length>1?'s':'')+')</small></p>';
 h+='<table class="etab"><tr><th>Source</th><th style="text-align:right">Total</th></tr>'+Object.keys(bySrc).sort(function(a,b){return a.localeCompare(b)}).map(function(s){return '<tr><td>'+e(s)+'</td><td class="n">'+sum(bySrc[s])+'</td></tr>'}).join('')+'</table>';
 h+='<table class="etab"><tr><th>Month</th><th style="text-align:right">Total</th></tr>'+Object.keys(byMon).sort().reverse().map(function(m){return '<tr><td>'+e(mname(m))+'</td><td class="n">'+sum(byMon[m])+'</td></tr>'}).join('')+'</table>';
 var rec=L.slice().sort(function(a,b){return String(b.date||'').localeCompare(String(a.date||''))}).slice(0,5);
 h+='<p style="margin:4px 0;font-size:12px;color:#cdbbe8;text-transform:uppercase">Latest</p><table class="etab">'+rec.map(function(x){return '<tr><td>'+e(x.date||'')+'<br><small>'+e(x.source||'Other')+(x.note?' · '+e(x.note):'')+'</small></td><td class="n">'+money(+x.amount,x.currency||'NGN')+'</td></tr>'}).join('')+'</table>';
 B.innerHTML=h;
}).catch(function(){document.getElementById('earnBox').innerHTML='<p><b>No earnings logged yet.</b></p>'});
J('/data/site.json').then(function(d){var G=d.goals||[],B=document.getElementById('goalBox');
 if(!G.length){B.innerHTML='<p style="margin:0">No goals set yet.</p>';return}
 B.innerHTML=G.map(function(g){var u=/^https:\/\//.test(g.link||'')?g.link:'';return '<div class="goal"><b>'+e(g.title)+'</b>'+(g.target?'<p>🎯 '+e(g.target)+'</p>':'')+(g.status?'<p>📍 '+e(g.status)+'</p>':'')+(u?'<p><a href="'+e(u)+'" target="_blank" rel="noopener" style="color:#22e6ff">Open dashboard »</a></p>':'')+'</div>'}).join('')}).catch(function(){document.getElementById('goalBox').innerHTML='<p style="margin:0">Goals unavailable right now.</p>'});
J('/data/blog.json').then(function(d){var n=(d.posts||[]).length;document.getElementById('postCount').textContent=n+' post'+(n==1?'':'s')+' so far'+(n>=20?' ✅ ready':'')}).catch(function(){document.getElementById('postCount').textContent='check blog'});
})();


(function(){var B=document.getElementById('vidBox');if(!B)return;
function e(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
fetch('/data/videos.json',{cache:'no-store'}).then(function(r){if(!r.ok)throw 0;return r.json()}).then(function(d){
 var V=(d.videos||[]).filter(function(v){return v&&v.title});
 if(!V.length){B.innerHTML='<p style="margin:0">No videos yet. Tap Add or edit videos.</p>';return}
 V.sort(function(a,b){return String(b.date||'').localeCompare(String(a.date||''))});
 B.innerHTML='<table class="etab"><tr><th>Video</th><th>Date</th><th>Status</th></tr>'+V.map(function(v){var u=/^https:\/\/(www\.|m\.)?(youtube\.com|youtu\.be)\//.test(v.url||'')?v.url:'';
  return '<tr><td>'+(u?'<a href="'+e(u)+'" target="_blank" rel="noopener" style="color:#fff;text-decoration:underline">'+e(v.title)+'</a>':e(v.title))+'</td><td>'+e(v.date||'')+'</td><td>'+(v.show===false?'Hidden':'Showing')+'</td></tr>'}).join('')+'</table>';
}).catch(function(){B.innerHTML='<p style="margin:0">Video list not found yet.</p>'});})();
