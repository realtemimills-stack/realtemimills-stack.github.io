(function () {
function olfAds() {
  var p = location.pathname.replace(/\/index\.html$/, "/");
  if (/^\/(admin|chat|profile|privacy-community)\.html$/.test(p)) return;
  var frames = [];
  function frame(src, w, h) {
    var f = document.createElement("iframe");
    f.src = src; f.width = w; f.height = h; f.title = "Advertisement"; f.loading = "lazy";
    f.setAttribute("scrolling", "no"); f.setAttribute("frameborder", "0");
    f.setAttribute("sandbox", "allow-scripts allow-popups allow-popups-to-escape-sandbox");
    f.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
    f.style.cssText = "border:0;display:block;margin:0 auto;max-width:100%;overflow:hidden";
    frames.push(f); return f;
  }
  function label() { var d = document.createElement("div"); d.textContent = "Advertisement"; d.style.cssText = "font:10px Arial,sans-serif;letter-spacing:2px;text-transform:uppercase;color:#606368;text-align:center;margin:0 0 4px"; return d; }
  var slot = document.getElementById("adsterra-slot");
  if (slot) {
    var wide = window.matchMedia("(min-width: 768px)").matches;
    slot.textContent = "";
    slot.appendChild(label());
    slot.appendChild(wide ? frame("/ads/b728.html", 728, 90) : frame("/ads/b300.html", 300, 250));
    slot.style.cssText = "margin:14px auto;text-align:center;max-width:100%;overflow:hidden";
    slot.hidden = false;
  }
  var foot = document.querySelector("footer");
  if (foot && !document.getElementById("adsterra-native")) {
    var box = document.createElement("div");
    box.id = "adsterra-native";
    box.style.cssText = "max-width:1200px;margin:16px auto;padding:0 14px";
    box.appendChild(label());
    var nf = frame("/ads/native.html", "100%", 300); nf.style.width = "100%";
    box.appendChild(nf);
    foot.parentNode.insertBefore(box, foot);
  }
  window.addEventListener("message", function (e) {
    if (!e.data || typeof e.data.olfAdHeight !== "number") return;
    frames.forEach(function (f) { if (f.contentWindow === e.source && f.src.indexOf("native") > -1) f.height = Math.min(Math.max(e.data.olfAdHeight, 50), 900); });
  });
}
function go() { (window.requestIdleCallback || function (f) { setTimeout(f, 2000); })(olfAds, { timeout: 4000 }); }
if (document.readyState === "complete") go(); else window.addEventListener("load", go);
})();
