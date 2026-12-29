const CACHE='yuin-shell-v44';
const ASSETS=['./index.html','./manifest.webmanifest','./icon-192.png','./icon-512.png','./fonts/Yomogi-Regular.ttf','./header-logo.png'];
const INDEX='./index.html';
const shellUrls=new Set(['./',INDEX].map(a=>new URL(a,self.location.href).href));
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS.map(a=>new Request(new URL(a,self.location.href),{cache:'reload'}))))));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('yuin-shell-')&&k!==CACHE).map(k=>caches.delete(k))))));
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET'||new URL(e.request.url).origin!==self.location.origin)return;
  const u=new URL(e.request.url);
  if(e.request.mode==='navigate'){
    // Only refresh the offline app shell from the actual app entry points.
    if(!shellUrls.has(u.origin+u.pathname))return;
    e.respondWith((async()=>{
      try{
        const response=await fetch(e.request);
        if(response.ok&&!response.redirected&&(response.headers.get('Content-Type')||'').toLowerCase().includes('text/html')){
          // A cache quota error must not prevent the online app from loading.
          try{await (await caches.open(CACHE)).put(INDEX,response.clone())}catch{}
        }
        return response;
      }catch(error){
        const cached=await (await caches.open(CACHE)).match(INDEX);
        if(cached)return cached;
        throw error;
      }
    })());
    return;
  }
  // In particular, never serve catalog updates from this cache.
  if(!ASSETS.some(a=>new URL(a,self.location.href).href===u.href))return;
  e.respondWith((async()=>await (await caches.open(CACHE)).match(e.request)||fetch(e.request))());
});

