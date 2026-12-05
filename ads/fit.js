(function () {
  var last = 0;
  function send() {
    var h = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
    if (h && h !== last) { last = h; parent.postMessage({ olfAdHeight: h }, "*"); }
  }
  setInterval(send, 1000); window.addEventListener("load", send);
})();
