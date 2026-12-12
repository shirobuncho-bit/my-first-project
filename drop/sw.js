// 以前の サービスワーカーを とりのぞく ための もの（もう つかって いない）。
// スマホに のこって いる 古い サービスワーカーが これに いれかわると、
// キャッシュを ぜんぶ けして じぶんを 登録解除し、ひらいて いる 画面を よみなおす。
// （fetch は いっさい さわらない）
self.addEventListener('install',()=>self.skipWaiting());
self.addEventListener('activate',e=>e.waitUntil((async()=>{
  try{for(const k of await caches.keys())await caches.delete(k)}catch(err){}
  await self.registration.unregister();
  for(const c of await self.clients.matchAll({type:'window'}))try{c.navigate(c.url)}catch(err){}
})()));
