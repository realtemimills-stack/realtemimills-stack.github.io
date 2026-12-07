/* olf-compat: tiny shims so old Android browsers (Chrome 37+, UC, KaiOS) run this file */
(function(){if(window.NodeList&&!NodeList.prototype.forEach)NodeList.prototype.forEach=Array.prototype.forEach;
var E=window.Element&&Element.prototype;if(E&&!E.matches)E.matches=E.msMatchesSelector||E.webkitMatchesSelector;
if(E&&!E.closest)E.closest=function(s){var n=this;while(n&&n.nodeType===1){if(n.matches(s))return n;n=n.parentNode}return null};
if(E&&!E.remove)E.remove=function(){if(this.parentNode)this.parentNode.removeChild(this)};
if(!window.fetch&&window.Promise&&window.XMLHttpRequest)window.fetch=function(u){return new Promise(function(ok,no){var x=new XMLHttpRequest();x.open("GET",u,true);
x.onload=function(){var t=x.responseText;ok({ok:x.status>=200&&x.status<300,status:x.status,json:function(){return Promise.resolve(JSON.parse(t))},text:function(){return Promise.resolve(t)}})};
x.onerror=function(){no(new TypeError("network"))};x.send()})};})();
(function () {
  var LAT = 6.6194, LNG = 3.5105, ADDR = "Ikorodu, Lagos, Nigeria";
  function css(h) { var l = document.createElement("link"); l.rel = "stylesheet"; l.href = h; document.head.appendChild(l); }
  function init() {
    document.querySelectorAll("[data-olificec-map]").forEach(function (el) {
      if (el._m) return;
      var m = L.map(el, { scrollWheelZoom: false }).setView([LAT, LNG], 12); el._m = m;
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' }).addTo(m);
      L.circleMarker([LAT, LNG], { radius: 11, color: "#ff2bd6", weight: 3, fillColor: "#22e6ff", fillOpacity: .9 }).addTo(m)
        .bindPopup("<b>Olificec Music Entertainment</b><br>Home of Temi Mills<br>" + ADDR).openPopup();
    });
    document.querySelectorAll("[data-gmaps]").forEach(function (a) { a.href = "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(ADDR); });
    document.querySelectorAll("[data-amaps]").forEach(function (a) { a.href = "https://maps.apple.com/?q=" + encodeURIComponent(ADDR) + "&ll=" + LAT + "," + LNG; });
  }
  var started = false;
  function load() {
    if (started) return; started = true;
    if (window.L) return init();
    css("/assets/leaflet/leaflet.css");
    var s = document.createElement("script"); s.src = "/assets/leaflet/leaflet.js"; s.onload = init; document.head.appendChild(s);
  }
  var boxes = document.querySelectorAll("[data-olificec-map]");
  if (!boxes.length) return;
  function watch() {
    if (!("IntersectionObserver" in window)) return setTimeout(load, 3000);
    var io = new IntersectionObserver(function (es) { if (es.some(function (e) { return e.isIntersecting; })) { io.disconnect(); load(); } }, { rootMargin: "200px" });
    boxes.forEach(function (b) { io.observe(b); });
  }
  if (document.readyState === "complete") watch(); else window.addEventListener("load", watch);
})();
