(function () {
  var slots = document.querySelectorAll("[data-partner-ads]");
  if (!slots.length || !window.fetch) return;
  function day(s) { var m = /^(\d{4})-(\d\d)-(\d\d)/.exec(String(s || "")); return m ? new Date(+m[1], m[2] - 1, +m[3]) : null; }
  function httpsUrl(u) { try { var x = new URL(String(u || "").trim()); return x.protocol === "https:" ? x.href : ""; } catch (e) { return ""; } }
  function imgUrl(u) { u = String(u || "").trim(); if (/^\/(?!\/)[\w\-./%]+$/.test(u)) return u; return httpsUrl(u); }
  function pic(a) { return httpsUrl(a.image_url) || imgUrl(a.image); }
  fetch("/data/partner-ads.json", { cache: "no-store" }).then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) {
    var today = new Date(); today.setHours(0, 0, 0, 0);
    var ads = (d.ads || []).filter(function (a) {
      if (!a || a.active !== true) return false;
      var s = day(a.start), e = day(a.end);
      if (s && today < s) return false;
      if (e && today > e) return false;
      return pic(a) && httpsUrl(a.link);
    });
    if (!ads.length) return;
    slots.forEach(function (slot, i) {
      var a = ads[(Math.floor(Math.random() * ads.length) + i) % ads.length];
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
