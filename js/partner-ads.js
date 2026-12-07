/* olf-compat: tiny shims so old Android browsers (Chrome 37+, UC, KaiOS) run this file */
(function(){if(window.NodeList&&!NodeList.prototype.forEach)NodeList.prototype.forEach=Array.prototype.forEach;
var E=window.Element&&Element.prototype;if(E&&!E.matches)E.matches=E.msMatchesSelector||E.webkitMatchesSelector;
if(E&&!E.closest)E.closest=function(s){var n=this;while(n&&n.nodeType===1){if(n.matches(s))return n;n=n.parentNode}return null};
if(E&&!E.remove)E.remove=function(){if(this.parentNode)this.parentNode.removeChild(this)};
if(!window.fetch&&window.Promise&&window.XMLHttpRequest)window.fetch=function(u){return new Promise(function(ok,no){var x=new XMLHttpRequest();x.open("GET",u,true);
x.onload=function(){var t=x.responseText;ok({ok:x.status>=200&&x.status<300,status:x.status,json:function(){return Promise.resolve(JSON.parse(t))},text:function(){return Promise.resolve(t)}})};
x.onerror=function(){no(new TypeError("network"))};x.send()})};})();
(function () {
  var slots = document.querySelectorAll("[data-partner-ads]");
  if (!slots.length || !window.fetch) return;
  function day(s) { var m = /^(\d{4})-(\d\d)-(\d\d)/.exec(String(s || "")); return m ? new Date(+m[1], m[2] - 1, +m[3]) : null; }
  function httpsUrl(u) { try { var x = new URL(String(u || "").trim()); return x.protocol === "https:" ? x.href : ""; } catch (e) { return ""; } }
  function imgUrl(u) { u = String(u || "").trim(); if (/^\/(?!\/)[\w\-./%]+$/.test(u)) return u; return httpsUrl(u); }
  function pic(a) { return httpsUrl(a.image_url) || imgUrl(a.image); }
  function grab(u) { return fetch(u, { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : { ads: [] }; })["catch"](function () { return { ads: [] }; }); }
  /* partner-ads.json = ads Temi adds in the dashboard; token-ads.json = ads published after tokens were confirmed */
  Promise.all([grab("/data/partner-ads.json"), grab("/data/token-ads.json")]).then(function (r) {
    var d = { ads: (r[0].ads || []).concat(r[1].ads || []) };
    var today = new Date(); today.setHours(0, 0, 0, 0);
    var ads = (d.ads || []).filter(function (a) {
      if (!a || a.active !== true) return false;
      var s = day(a.start), e = day(a.end);
      if (s && today < s) return false;
      if (e && today > e) return false;
      return pic(a) && httpsUrl(a.link);
    });
    if (!ads.length) return;
    var here = location.pathname === "/" || location.pathname === "/index.html" ? "home" : "";
    slots.forEach(function (slot, i) {
      var place = slot.getAttribute("data-placement") || here;
      var fit = ads.filter(function (a) { var p = a.placement || "site"; return p === "site" || p === place; });
      if (!fit.length) return;
      var a = fit[(Math.floor(Math.random() * fit.length) + i) % fit.length];
      var label = document.createElement("div");
      label.className = "pa-label"; label.textContent = "Sponsored";
      var link = document.createElement("a");
      link.href = httpsUrl(a.link); link.target = "_blank"; link.rel = "sponsored noopener noreferrer";
      link.title = (a.partner || "Partner") + " (sponsored)";
      var img = document.createElement("img");
      img.src = pic(a); img.alt = a.alt || a.partner || "Sponsored"; img.loading = "lazy"; img.decoding = "async";
      img.referrerPolicy = "no-referrer";
      img.style.cssText = "display:block;width:100%;height:auto;border:0";
      img.addEventListener("error", function () { slot.hidden = true; });
      link.appendChild(img);
      var by = document.createElement("div");
      by.className = "pa-by"; by.textContent = a.partner ? "Ad · " + a.partner : "Ad";
      slot.textContent = "";
      slot.appendChild(label); slot.appendChild(link); slot.appendChild(by);
      slot.hidden = false;
    });
  }).catch(function () {});
})();
