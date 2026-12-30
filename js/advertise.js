/* Olificec ad request: $8 (about ₦12,500) per month; advertiser picks months (1-12), ad runs 30 days per month, saves the request as "awaiting payment".
   No payment is taken here yet. Payment gateway hook: define window.OLF_PAY = { start: function (req) { ... return Promise } }
   in a script loaded before this one (e.g. Paystack/Flutterwave inline checkout on Temi's own account); it receives
   { id, amount, currency, email_or_phone, title } after the request is saved, and the admin page still confirms "paid". */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var form = $("ad"), msg = $("aMsg"), img = "", cost = $("aCost");
  var price = +(cost.getAttribute("data-price") || 12500), days = +(cost.getAttribute("data-days") || 30), usd = +(cost.getAttribute("data-usd") || 8), cur = "NGN";
  var monthsSel = $("aMonths");
  function months() { return monthsSel ? Math.max(1, Math.min(12, +monthsSel.value || 1)) : 1; }
  function updateCost() {
    var m = months(), span = cost.querySelector("span");
    span.textContent = "$" + (usd * m) + " (about " + naira(price * m) + ") for " + m + " month" + (m > 1 ? "s" : "") + " — $" + usd + " per month, buy more months to run longer";
  }
  function say(t, ok) { msg.hidden = false; msg.className = "msg " + (ok ? "ok" : "err"); msg.textContent = t; }
  function naira(n) { return "₦" + String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ","); }
  fetch("/data/ad-prices.json", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (d) {
    if (d.price) price = +d.price; if (d.days) days = +d.days; if (d.currency) cur = d.currency; if (d.usd_price) usd = +d.usd_price;
    updateCost();
  })["catch"](function () {});
  if (monthsSel) monthsSel.addEventListener("change", updateCost);
  updateCost();
  $("aImg").addEventListener("change", function () {
    var f = this.files && this.files[0]; if (!f) return;
    var im = new Image(), url = URL.createObjectURL(f);
    im.onload = function () {
      var sc = Math.min(1, 1000 / Math.max(im.width, im.height)), c = document.createElement("canvas");
      c.width = Math.round(im.width * sc); c.height = Math.round(im.height * sc);
      c.getContext("2d").drawImage(im, 0, 0, c.width, c.height);
      var q = 0.85; img = c.toDataURL("image/jpeg", q);
      while (img.length > 240000 && q > 0.4) { q -= 0.1; img = c.toDataURL("image/jpeg", q); }
      URL.revokeObjectURL(url); $("aPrev").hidden = false; $("aPrevImg").src = img;
    };
    im.src = url;
  });
  form.addEventListener("submit", function (e) {
    e.preventDefault(); msg.hidden = true;
    if ($("aWeb").value) return;
    var title = $("aTitle").value.trim(), link = $("aLink").value.trim(), iu = $("aImgUrl").value.trim(), contact = $("aContact").value.trim();
    var image = img || (/^https:\/\//.test(iu) ? iu : "");
    if (!title) return say("Please add the ad title or brand name.");
    if (!image) return say("Please add an ad image (file or https link).");
    if (!/^https:\/\//.test(link)) return say("Please add the https link your ad should open.");
    if (!contact) return say("Please add your email or WhatsApp.");
    if (!$("aOk").checked) return say("Please confirm your ad is honest and legal.");
    var btn = $("aSend"); btn.disabled = true; btn.textContent = "Sending…";
    var m = months(), amount = price * m, req = {
      title: title.slice(0, 80), image: image.slice(0, 250000), link: link.slice(0, 500), placement: $("aPlace").value, days: Math.min(365, days * m),
      contact: contact.slice(0, 120), amount: amount, currency: cur, status: "awaiting_payment"
    };
    OLF.fsCreate("adRequests", req).then(function (doc) {
      form.reset(); img = ""; $("aPrev").hidden = true; updateCost();
      var id = doc && doc.name ? doc.name.split("/").pop() : "";
      if (window.OLF_PAY && OLF_PAY.start) {
        return OLF_PAY.start({ id: id, amount: amount, currency: cur, email_or_phone: req.contact, title: req.title }).then(function () {
          say("Payment received, thank you! Your ad goes live as soon as Olificec confirms it.", true);
        }, function () { say("Your request is saved, but payment did not finish. Olificec will contact you.", true); });
      }
      say("Thanks! Your ad request (" + m + " month" + (m > 1 ? "s" : "") + ", " + naira(amount) + ") is saved and marked \"awaiting payment\". Olificec will contact you with how to pay; your ad goes live once payment is confirmed.", true);
    })["catch"](function () { say("Sorry, that did not send. Try again, or email ogmakeway@gmail.com."); })
      .then(function () { btn.disabled = false; btn.textContent = "Send ad request"; });
  });
})();
