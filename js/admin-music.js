/* Olificec admin: one-tap song approval, curator "Add a song", published songs, token ad requests. Owner accounts only (Firestore rules enforce it). */
import { initializeApp } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-app.js";
import { getAuth, GoogleAuthProvider, signInWithPopup, signInWithRedirect, onAuthStateChanged, signOut } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js";
import { getFirestore, collection, query, where, getDocs, doc, getDoc, setDoc, updateDoc, deleteDoc, serverTimestamp } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-firestore.js";

const app = initializeApp({
  apiKey: "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo", authDomain: "olificec-community.firebaseapp.com", projectId: "olificec-community",
  storageBucket: "olificec-community.firebasestorage.app", messagingSenderId: "600154836804", appId: "1:600154836804:web:dd7a8606e4a200b3765111"
}, "olf-admin");
const auth = getAuth(app), db = getFirestore(app);
const ADMINS = ["ogmakeway@gmail.com", "realtemimills@gmail.com"];
const $ = id => document.getElementById(id);
const E = s => window.OLF.esc(s);
const GENRES = ["Afrobeats", "Afropop", "Amapiano", "Street-hop", "Hip-Hop", "R&B", "Pop", "Gospel", "Highlife", "Fuji", "Alté", "Dancehall", "Drill", "Other"];

function flash(el, t, ok = true) { el.hidden = false; el.textContent = t; el.style.color = ok ? "#7dffb0" : "#ffb3b3"; }

async function freeSlug(base) {
  let s = window.OLF.slugify(base), n = 1;
  while ((await getDoc(doc(db, "songs", s))).exists()) s = window.OLF.slugify(base) + "-" + (++n);
  return s;
}

/* ---------- moderation queue ---------- */
async function loadQueue() {
  const box = $("mqList");
  box.innerHTML = "<p>Loading…</p>";
  const snap = await getDocs(query(collection(db, "submissions"), where("status", "==", "pending")));
  $("mqCount").textContent = snap.size;
  if (!snap.size) { box.innerHTML = "<p>No songs waiting. 🎉</p>"; return; }
  box.innerHTML = "";
  snap.forEach(d => {
    const s = d.data(), p = window.OLF.parseLink(s.link);
    if (s.genre === "domain-claim") return domainClaimRow(box, d, s);
    const row = document.createElement("div"); row.className = "mrow";
    row.innerHTML = `<img src="${E(s.cover)}" alt="" width="64" height="64"><div class="mtx"><b>${E(s.artist)} – ${E(s.title)}</b>
      <small>${E(s.genre)} · ${p ? window.OLF.NAMES[p.kind] : "link?"}${s.allowDownload ? " · download allowed" : ""} · rights ✓</small>
      <small>Contact: ${E(s.contact)}</small>${s.desc ? `<small>${E(s.desc)}</small>` : ""}
      <a href="${E(s.link)}" target="_blank" rel="noopener">▶ Listen first</a>
      <div class="mbtn"><button class="nb p ok">✅ Approve</button><button class="nb no">✖ Reject</button></div><small class="mres" hidden></small></div>`;
    row.querySelector(".ok").onclick = async e => {
      e.target.disabled = true;
      try {
        const slug = await freeSlug(s.artist + "-" + s.title);
        await setDoc(doc(db, "songs", slug), { artist: s.artist, title: s.title, genre: s.genre || "Other", link: s.link, cover: s.cover || "", desc: s.desc || "",
          allowDownload: !!s.allowDownload, origin: "artist", promote: false, status: "published", fromSubmission: d.id, approvedAt: serverTimestamp() });
        await updateDoc(doc(db, "submissions", d.id), { status: "approved", songId: slug });
        const r = row.querySelector(".mres"); r.hidden = false;
        r.innerHTML = `Live now: <a href="/play.html?s=${slug}" target="_blank">open</a>. Its own page /song/${slug}.html is built automatically within about 30 minutes.`;
        row.querySelector(".mbtn").remove(); loadSongs();
      } catch (err) { flash(row.querySelector(".mres"), "Could not approve: " + err.message, false); e.target.disabled = false; }
    };
    row.querySelector(".no").onclick = async () => {
      await updateDoc(doc(db, "submissions", d.id), { status: "rejected" }); row.remove();
      $("mqCount").textContent = Math.max(0, +$("mqCount").textContent - 1);
    };
    box.appendChild(row);
  });
}

/* ---------- Olificec Domains: free artist address claims (domains.html) ----------
   Approve writes songs/domain-<name> with status "domain" (never shown as a song);
   scripts/sync_domains.py adds it to data/domains.json within about 30 minutes. */
function domainClaimRow(box, d, s) {
  const name = String(s.title || "").split(".")[0].toLowerCase();
  const row = document.createElement("div"); row.className = "mrow";
  row.innerHTML = `<div class="mtx"><b>🌐 Address claim: ${E(name)}.olificec.dpdns.org</b>
    <small>Artist: ${E(s.artist)} · Contact: ${E(s.contact)}</small><small>Opens: <a href="${E(s.link)}" target="_blank" rel="noopener">${E(s.link)}</a></small>
    <div class="mbtn"><button class="nb p ok">✅ Approve address</button><button class="nb no">✖ Reject</button></div><small class="mres" hidden></small></div>`;
  row.querySelector(".ok").onclick = async e => {
    e.target.disabled = true;
    try {
      if (!/^[a-z0-9][a-z0-9-]{1,28}[a-z0-9]$/.test(name)) throw new Error("bad name");
      if ((await getDoc(doc(db, "songs", "domain-" + name))).exists()) throw new Error("already approved for someone");
      await setDoc(doc(db, "songs", "domain-" + name), { status: "domain", genre: "domain", domain: name, artist: s.artist, title: name + ".olificec.dpdns.org",
        link: s.link, fromSubmission: d.id, approvedAt: serverTimestamp() });
      await updateDoc(doc(db, "submissions", d.id), { status: "approved", songId: "domain-" + name });
      const r = row.querySelector(".mres"); r.hidden = false;
      r.innerHTML = `Approved. olificec.dpdns.org/@${E(name)} goes live within about 30 minutes. Email ${E(s.contact)} to tell them.`;
      row.querySelector(".mbtn").remove();
    } catch (err) { flash(row.querySelector(".mres"), "Could not approve: " + err.message, false); e.target.disabled = false; }
  };
  row.querySelector(".no").onclick = async () => {
    await updateDoc(doc(db, "submissions", d.id), { status: "rejected" }); row.remove();
    $("mqCount").textContent = Math.max(0, +$("mqCount").textContent - 1);
  };
  box.appendChild(row);
}

/* ---------- curator: Add a song ---------- */
let thumb = "";
async function fill() {
  const link = $("cLink").value.trim(), p = window.OLF.parseLink(link), st = $("cStat");
  if (!link) return;
  if (!p || !["youtube", "spotify", "soundcloud", "audiomack"].includes(p.kind)) { flash(st, "Paste an official YouTube, Spotify, SoundCloud or Audiomack link.", false); return; }
  flash(st, "Reading " + window.OLF.NAMES[p.kind] + "…");
  try {
    const o = await window.OLF.oembed(link);
    if (o.title && !$("cTitle").value) $("cTitle").value = o.title;
    if (o.artist && !$("cArtist").value) $("cArtist").value = o.artist;
    thumb = o.thumb || ""; $("cImg").hidden = !thumb; if (thumb) $("cImg").src = thumb;
    flash(st, "Filled in from " + window.OLF.NAMES[p.kind] + ". Check artist and title, pick a genre, then Add.");
  } catch (e) { flash(st, "Could not read the details. Type artist and title yourself.", false); }
}
async function addSong(e) {
  e.preventDefault();
  const link = $("cLink").value.trim(), p = window.OLF.parseLink(link), st = $("cStat");
  const artist = $("cArtist").value.trim(), title = $("cTitle").value.trim(), genre = $("cGenre").value;
  if (!p || !["youtube", "spotify", "soundcloud", "audiomack"].includes(p.kind)) return flash(st, "Official YouTube, Spotify, SoundCloud or Audiomack link only.", false);
  if (!artist || !title || !genre) return flash(st, "Artist, title and genre are needed.", false);
  $("cAdd").disabled = true;
  try {
    const slug = await freeSlug(artist + "-" + title);
    await setDoc(doc(db, "songs", slug), { artist, title, genre, region: $("cRegion").value, link, cover: thumb, desc: $("cDesc").value.trim().slice(0, 600),
      allowDownload: false, origin: "curated", promote: $("cPromo").checked, status: "published", addedAt: serverTimestamp() });
    st.hidden = false; st.style.color = "#7dffb0";
    st.innerHTML = `Added ✓ <a href="/play.html?s=${slug}" target="_blank">Open now</a>. Its page /song/${slug}.html, the cards, Trending/New lists and sitemap update automatically within about 30 minutes.`;
    $("cForm").reset(); $("cPromo").checked = true; thumb = ""; $("cImg").hidden = true; loadSongs();
  } catch (err) { flash(st, "Could not add: " + err.message, false); }
  $("cAdd").disabled = false;
}

/* ---------- published songs ---------- */
async function loadSongs() {
  const box = $("psList"); box.innerHTML = "<p>Loading…</p>";
  const snap = await getDocs(collection(db, "songs"));
  $("psCount").textContent = snap.size;
  if (!snap.size) { box.innerHTML = "<p>No songs added from here yet. The 22 starter songs are built into the site.</p>"; return; }
  box.innerHTML = "";
  snap.forEach(d => {
    const s = d.data(); if (s.status === "domain") return;
    const row = document.createElement("div"); row.className = "mrow";
    row.innerHTML = `${s.cover ? `<img src="${E(s.cover)}" alt="" width="48" height="48">` : ""}<div class="mtx"><b>${E(s.artist)} – ${E(s.title)}</b>
      <small>${s.origin === "artist" ? "Artist upload" : "Curated pick"} · ${E(s.status)}${s.promote ? " · Promoted" : ""}</small>
      <div class="mbtn"><a class="nb" href="/play.html?s=${d.id}" target="_blank">Open</a><button class="nb pr">${s.promote ? "★ Unpromote" : "☆ Promote"}</button>
      <button class="nb hd">${s.status === "hidden" ? "Show" : "Hide"}</button><button class="nb dl">🗑</button></div></div>`;
    row.querySelector(".pr").onclick = async () => { await updateDoc(doc(db, "songs", d.id), { promote: !s.promote }); loadSongs(); };
    row.querySelector(".hd").onclick = async () => { await updateDoc(doc(db, "songs", d.id), { status: s.status === "hidden" ? "published" : "hidden" }); loadSongs(); };
    row.querySelector(".dl").onclick = async () => { if (confirm("Delete " + s.title + " from Olificec?")) { await deleteDoc(doc(db, "songs", d.id)); loadSongs(); } };
    box.appendChild(row);
  });
}

/* ---------- paid ad requests + Temi's own free ads ---------- */
const naira = n => "₦" + String(n || 0).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
const endOf = (start, days) => new Date(new Date(start).getTime() + (days || 7) * 864e5).toISOString().slice(0, 10);
async function loadAds() {
  const box = $("adList"); box.innerHTML = "<p>Loading…</p>";
  const snap = await getDocs(query(collection(db, "adRequests"), where("status", "in", ["awaiting_payment", "live"])));
  $("adCount").textContent = snap.docs.filter(d => d.data().status === "awaiting_payment").length;
  const own = await getDocs(query(collection(db, "liveAds"), where("own", "==", true)));
  if (!snap.size && !own.size) { box.innerHTML = "<p>No ad requests.</p>"; return; }
  box.innerHTML = "";
  snap.forEach(d => {
    const a = d.data(), row = document.createElement("div"); row.className = "mrow";
    const live = a.status === "live";
    row.innerHTML = `<img src="${E(a.image)}" alt="" width="64" height="64" style="object-fit:contain"><div class="mtx"><b>${E(a.title)}</b>
      <small>${live ? "🟢 LIVE until " + E(a.end || "?") : "🟡 AWAITING PAYMENT"} · ${naira(a.amount)} · ${E(a.placement)} · runs ${E(a.days)} days after you mark it paid</small>
      <small>Contact: ${E(a.contact)} · <a href="${E(a.link)}" target="_blank" rel="noopener">ad link</a></small>
      <div class="mbtn">${live ? `<button class="nb st">⏹ Stop ad</button>` : `<button class="nb p ok">✅ Mark paid &amp; publish</button><button class="nb no">✖ Reject</button>`}</div></div>`;
    const ok = row.querySelector(".ok"), no = row.querySelector(".no"), stp = row.querySelector(".st");
    if (ok) ok.onclick = async () => {
      ok.disabled = true;
      const start = new Date().toISOString().slice(0, 10), end = endOf(start, a.days || 60);
      await setDoc(doc(db, "liveAds", d.id), { title: a.title, image: a.image, link: a.link, placement: a.placement || "site", start, end, active: true, own: false });
      await updateDoc(doc(db, "adRequests", d.id), { status: "live", start, end, paidConfirmedAt: serverTimestamp() });
      loadAds();
    };
    if (no) no.onclick = async () => { await updateDoc(doc(db, "adRequests", d.id), { status: "rejected" }); loadAds(); };
    if (stp) stp.onclick = async () => { await deleteDoc(doc(db, "liveAds", d.id)); await updateDoc(doc(db, "adRequests", d.id), { status: "ended" }); loadAds(); };
    box.appendChild(row);
  });
  own.forEach(d => {
    const a = d.data(), row = document.createElement("div"); row.className = "mrow";
    row.innerHTML = `<img src="${E(a.image)}" alt="" width="64" height="64" style="object-fit:contain"><div class="mtx"><b>${E(a.title)}</b>
      <small>🟢 YOUR AD (free) · ${E(a.placement)} · ${E(a.start)} to ${E(a.end)}</small><div class="mbtn"><button class="nb st">⏹ Remove</button></div></div>`;
    row.querySelector(".st").onclick = async () => { await deleteDoc(doc(db, "liveAds", d.id)); loadAds(); };
    box.appendChild(row);
  });
}
let ownImg = "";
$("oImg").addEventListener("change", function () {
  const f = this.files && this.files[0]; if (!f) return;
  const im = new Image(), url = URL.createObjectURL(f);
  im.onload = () => {
    const sc = Math.min(1, 1000 / Math.max(im.width, im.height)), c = document.createElement("canvas");
    c.width = Math.round(im.width * sc); c.height = Math.round(im.height * sc); c.getContext("2d").drawImage(im, 0, 0, c.width, c.height);
    let q = 0.85; ownImg = c.toDataURL("image/jpeg", q); while (ownImg.length > 240000 && q > 0.4) { q -= 0.1; ownImg = c.toDataURL("image/jpeg", q); }
    URL.revokeObjectURL(url);
  };
  im.src = url;
});
$("oForm").addEventListener("submit", async e => {
  e.preventDefault();
  const st = $("oStat"), title = $("oTitle").value.trim(), link = $("oLink").value.trim(), iu = $("oImgUrl").value.trim();
  const image = ownImg || (/^https:\/\//.test(iu) ? iu : "");
  if (!title || !image || !/^https:\/\//.test(link)) return flash(st, "Title, image and an https link are needed.", false);
  const start = new Date().toISOString().slice(0, 10), days = +$("oDays").value;
  await setDoc(doc(collection(db, "liveAds")), { title, image, link, placement: $("oPlace").value, start, end: endOf(start, days), active: true, own: true, postedAt: serverTimestamp() });
  flash(st, "Published free ✓ It shows on the site after the next automatic rebuild (within about 30 minutes).");
  $("oForm").reset(); ownImg = ""; loadAds();
});

/* ---------- sign in ---------- */
$("cGenre").innerHTML = '<option value="">Genre</option>' + GENRES.map(g => `<option>${g}</option>`).join("");
$("cLink").addEventListener("change", fill); $("cLink").addEventListener("paste", () => setTimeout(fill, 50));
$("cForm").addEventListener("submit", addSong);
$("mpIn").onclick = async () => {
  const p = new GoogleAuthProvider(); p.setCustomParameters({ prompt: "select_account" });
  try { await signInWithPopup(auth, p); } catch (e) { if (/popup/i.test(e.code || "")) await signInWithRedirect(auth, p); else flash($("mpWho"), e.message, false); }
};
$("mpOut").onclick = () => signOut(auth);
onAuthStateChanged(auth, async u => {
  const ok = u && ADMINS.includes((u.email || "").toLowerCase());
  $("mpIn").hidden = !!u; $("mpOut").hidden = !u; $("mpBody").hidden = !ok;
  $("mpWho").hidden = false;
  $("mpWho").textContent = !u ? "Sign in with your Olificec Google account to approve songs and ads." : ok ? "Signed in as " + u.email : u.email + " is not an Olificec owner account.";
  if (ok) {
    for (const f of [loadQueue, loadAds, loadSongs]) { try { await f(); } catch (e) { console.warn(e); } }
  }
});
