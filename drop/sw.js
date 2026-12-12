// ホーム画面に追加（インストール）できるように するための サービスワーカー。
// ページ本体（HTML）は さわらず、ブラウザが ふつうに よみこむ（大きな HTML を とちゅうで きらさないため）。
// アイコンなどは いつも ネットの さいしんばんを つかい、つながらない ときだけ まえに よんだ ものを だす。
const C='teru-v3';
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil(
  caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==C).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{
  const r=e.request;
  if(r.method!=='GET'||r.mode==='navigate'||new URL(r.url).origin!==location.origin)return;
  e.respondWith(fetch(r).then(res=>{if(res.ok&&!res.redirected){const k=res.clone();caches.open(C).then(c=>c.put(r,k))}return res})
    .catch(()=>caches.match(r).then(m=>m||Response.error())));
});
