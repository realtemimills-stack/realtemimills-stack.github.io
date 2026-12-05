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
  if (window.L) return init();
  css("/assets/leaflet/leaflet.css");
  var s = document.createElement("script"); s.src = "/assets/leaflet/leaflet.js"; s.onload = init; document.head.appendChild(s);
})();
