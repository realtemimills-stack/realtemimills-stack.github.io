// Olificec Community shared module (Firebase Spark plan, no Storage: photos are compressed base64 in Firestore)
import { initializeApp } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-app.js";
import { getAuth, onAuthStateChanged, signOut } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js";
import { getFirestore, doc, getDoc, setDoc, serverTimestamp, addDoc, collection } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-firestore.js";

export const firebaseConfig = {
  apiKey: "AIzaSyBbOa0azEWkfviJc8RvGFq9V3EVLh-g1Qo",
  authDomain: "olificec-community.firebaseapp.com",
  projectId: "olificec-community",
  storageBucket: "olificec-community.firebasestorage.app",
  messagingSenderId: "600154836804",
  appId: "1:600154836804:web:dd7a8606e4a200b3765111"
};
export const app = initializeApp(firebaseConfig);
export const auth = getAuth(app);
export const db = getFirestore(app);

export const $ = (s, r = document) => r.querySelector(s);
export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const pairId = (a, b) => [a, b].sort().join("_");
export const DEFAULT_AV = "data:image/svg+xml;utf8," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><rect width="40" height="40" fill="#d71920"/><circle cx="20" cy="15" r="7" fill="#fff"/><path d="M6 36c2-8 8-11 14-11s12 3 14 11" fill="#fff"/></svg>');
export const avatar = u => (u && u.photo) ? u.photo : DEFAULT_AV;
export const when = ts => { try { const d = ts?.toDate ? ts.toDate() : new Date(ts); return d.toLocaleString(); } catch { return ""; } };

// Renders the shared header + red nav, marks the current page.
export function chrome(active) {
  const links = [["/", "Home"], ["/community.html", "Community"], ["/profile.html", "My Profile"], ["/friends.html", "Friends"], ["/chat.html", "Chat"], ["/links.html", "Listen"], ["/privacy-community.html", "Privacy"]];
  const top = document.createElement("div");
  top.innerHTML = `<div class="top"><span>${new Date().toDateString()}</span><span id="who"></span></div>
  <header class="h"><a class="logo" href="/">OLIFICEC<span>MUSIC</span></a><span class="mut">Fan Community</span></header>
  <nav><ul>${links.map(([h, t]) => `<li><a href="${h}"${t === active ? ' class="on"' : ""}>${t}</a></li>`).join("")}</ul></nav>`;
  document.body.prepend(top);
  const f = document.createElement("footer");
  f.innerHTML = `<div><a href="/">Home</a><a href="/community.html">Community</a><a href="/privacy-community.html">Privacy & delete account</a><a href="/links.html">Listen</a><a href="/map.html">Find Us</a><a href="/security.html">Safety Check</a></div><p>© Olificec Music Entertainment. Be kind. Report abuse with the Report button.</p>`;
  document.body.append(f);
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
}

// Makes sure the signed-in user has a profile doc; returns it.
export async function ensureProfile(user) {
  const ref = doc(db, "users", user.uid);
  const snap = await getDoc(ref);
  if (snap.exists()) return { id: user.uid, ...snap.data() };
  const name = (user.displayName || (user.email || "Fan").split("@")[0]).slice(0, 60);
  const data = { displayName: name, displayNameLower: name.toLowerCase(), bio: "", photo: "", createdAt: serverTimestamp() };
  await setDoc(ref, data);
  return { id: user.uid, ...data };
}

// Calls cb(user, profile) when auth state is known. If requireLogin, sends signed-out users to community.html.
export function onUser(cb, requireLogin = false) {
  onAuthStateChanged(auth, async user => {
    const who = $("#who");
    if (!user) {
      if (who) who.innerHTML = `<a href="/community.html" style="color:#fff">Sign in / Join</a>`;
      if (requireLogin) { location.href = "/community.html?next=" + encodeURIComponent(location.pathname + location.search); return; }
      return cb(null, null);
    }
    let prof = null;
    try { prof = await ensureProfile(user); } catch (e) { console.error(e); }
    if (who) { who.innerHTML = `Hi, ${esc(prof?.displayName || "fan")} · <a href="#" id="so" style="color:#fff">Sign out</a>`; $("#so").onclick = e => { e.preventDefault(); signOut(auth).then(() => location.href = "/community.html"); }; }
    cb(user, prof);
  });
}

// Compress an image File to a JPEG data URL under maxBytes (default ~200 KB).
export function compressImage(file, maxSide = 1080, maxBytes = 200 * 1024) {
  return new Promise((resolve, reject) => {
    if (!file || !/^image\//.test(file.type)) return reject(new Error("Please choose an image file."));
    const img = new Image(), url = URL.createObjectURL(file);
    img.onload = () => {
      let side = maxSide, q = 0.82, out = "";
      for (let i = 0; i < 12; i++) {
        const s = Math.min(1, side / Math.max(img.width, img.height));
        const c = document.createElement("canvas");
        c.width = Math.round(img.width * s); c.height = Math.round(img.height * s);
        const x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(img, 0, 0, c.width, c.height);
        out = c.toDataURL("image/jpeg", q);
        if (out.length * 0.75 <= maxBytes && out.length <= 270000) break;
        if (q > 0.5) q -= 0.1; else side = Math.round(side * 0.8);
      }
      URL.revokeObjectURL(url); resolve(out);
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("Could not read that image.")); };
    img.src = url;
  });
}

export async function report(targetType, targetId, extra = "") {
  const u = auth.currentUser; if (!u) { alert("Please sign in to report."); return; }
  const reason = prompt("Why are you reporting this? (e.g. spam, abuse, nudity, copyright)");
  if (!reason) return;
  await addDoc(collection(db, "reports"), { reporter: u.uid, targetType, targetId, extra: String(extra).slice(0, 200), reason: reason.slice(0, 500), createdAt: serverTimestamp() });
  alert("Thanks. Your report was sent to the Olificec team.");
}

import { deleteDoc, getDocs, query, where, writeBatch } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-firestore.js";
import { deleteUser, reauthenticateWithPopup, reauthenticateWithCredential, EmailAuthProvider, GoogleAuthProvider } from "https://www.gstatic.com/firebasejs/10.14.1/firebase-auth.js";

const quiet = p => p.catch(() => {});

// Block: hides them, stops requests and chats both ways, removes friendship.
export async function blockUser(other) {
  const me = auth.currentUser?.uid; if (!me || other === me) return;
  await setDoc(doc(db, "users", me, "blocks", other), { at: serverTimestamp() });
  await Promise.all([
    quiet(deleteDoc(doc(db, "friendships", pairId(me, other)))),
    quiet(deleteDoc(doc(db, "friendRequests", me + "_" + other))),
    quiet(deleteDoc(doc(db, "friendRequests", other + "_" + me)))
  ]);
}
export async function unblockUser(other) {
  const me = auth.currentUser?.uid; if (!me) return;
  await deleteDoc(doc(db, "users", me, "blocks", other));
}
export async function myBlocks() {
  const me = auth.currentUser?.uid; if (!me) return new Set();
  const s = await getDocs(collection(db, "users", me, "blocks"));
  return new Set(s.docs.map(d => d.id));
}

async function deleteQuery(q) {
  const s = await getDocs(q);
  for (let i = 0; i < s.docs.length; i += 400) {
    const b = writeBatch(db);
    s.docs.slice(i, i + 400).forEach(d => b.delete(d.ref));
    await b.commit();
  }
  return s.size;
}

// Deletes everything this member created, then the login itself.
export async function deleteMyAccount(log = () => {}) {
  const u = auth.currentUser; if (!u) throw new Error("Not signed in");
  const me = u.uid;
  // Re-check identity first so the final step can't fail halfway.
  try {
    if (u.providerData.some(p => p.providerId === "password")) {
      const pw = prompt("To delete your account, enter your password:");
      if (!pw) throw new Error("Cancelled");
      await reauthenticateWithCredential(u, EmailAuthProvider.credential(u.email, pw));
    } else {
      await reauthenticateWithPopup(u, new GoogleAuthProvider());
    }
  } catch (e) { if (e.message === "Cancelled") throw e; throw new Error("Could not confirm it's you: " + (e.code || e.message)); }
  log("Removing your likes and comments…");
  await deleteQuery(query(collection(db, "likes"), where("uid", "==", me)));
  await deleteQuery(query(collection(db, "comments"), where("uid", "==", me)));
  log("Removing your posts…");
  const posts = await getDocs(query(collection(db, "posts"), where("uid", "==", me)));
  for (const p of posts.docs) {
    await deleteQuery(query(collection(db, "comments"), where("postId", "==", p.id)));
    await deleteQuery(query(collection(db, "likes"), where("postId", "==", p.id)));
    await deleteDoc(p.ref);
  }
  log("Removing friends, requests and messages…");
  await quiet(deleteQuery(query(collection(db, "friendRequests"), where("from", "==", me))));
  await quiet(deleteQuery(query(collection(db, "friendRequests"), where("to", "==", me))));
  const fr = await myFriendships();
  for (const f of fr) {
    await quiet(deleteQuery(query(collection(db, "chats", f.id, "messages"), where("from", "==", me))));
    await deleteDoc(f.ref);
  }
  await quiet(deleteQuery(collection(db, "users", me, "blocks")));
  log("Removing your profile…");
  await deleteDoc(doc(db, "users", me));
  log("Removing your login…");
  await deleteUser(u);
  log("Done. Your account and data are deleted.");
}

// Friendship doc body; u1/u2 let rules secure the "my friends" queries.
export function friendDoc(a, b) {
  const [u1, u2] = [a, b].sort();
  return { users: [u1, u2], u1, u2, createdAt: serverTimestamp() };
}
// All friendship docs for the signed-in member.
export async function myFriendships() {
  const me = auth.currentUser?.uid; if (!me) return [];
  const [a, b] = await Promise.all([
    getDocs(query(collection(db, "friendships"), where("u1", "==", me))),
    getDocs(query(collection(db, "friendships"), where("u2", "==", me)))]);
  return [...a.docs, ...b.docs];
}
