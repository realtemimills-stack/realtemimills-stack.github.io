/* /app.html: show the one-tap Install button when the browser offers it, and put the visitor's own device steps first. ES5 only. */
(function (w, d) {
  if (!d.getElementById) return;
  var ua = w.navigator.userAgent || "", id = "desktop";
  if (/iP(hone|ad|od)/.test(ua) || (/Macintosh/.test(ua) && "ontouchend" in d)) id = "ios";
  else if (/Android/.test(ua)) id = "android";
  else if (/CrOS/.test(ua)) id = "chromeos";
  var box = d.getElementById(id), first = d.querySelector ? d.querySelector(".ap .dv") : null;
  if (box && first && box !== first) first.parentNode.insertBefore(box, first);
  if (box) box.style.borderColor = "#f5c542";
  var standalone = (w.matchMedia && w.matchMedia("(display-mode: standalone)").matches) || w.navigator.standalone === true;
  if (standalone) { var ok = d.getElementById("apdone"); if (ok) ok.style.display = "inline"; }
  var b = d.getElementById("apinst");
  if (b) b.onclick = function () { if (w.olfInstall) w.olfInstall(); };
  if (w.addEventListener) w.addEventListener("appinstalled", function () { var ok = d.getElementById("apdone"); if (ok) ok.style.display = "inline"; }, false);
})(window, document);
