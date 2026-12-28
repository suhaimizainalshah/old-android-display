/* Lets the page open without internet. It only touches its own files and its own cache. */
var CACHE='old-android-display-v2';
var FILES=['./','manifest.webmanifest','icon.svg','icon-192.png','icon-512.png'];
self.addEventListener('install',function(e){
 e.waitUntil(caches.open(CACHE).then(function(c){return c.addAll(FILES);}).then(function(){return self.skipWaiting();}));
});
self.addEventListener('activate',function(e){
 e.waitUntil(caches.keys().then(function(keys){
  return Promise.all(keys.map(function(k){return k.indexOf('old-android-display-')===0&&k!==CACHE?caches['delete'](k):null;}));
 }).then(function(){return self.clients.claim();}));
});
/* Newest copy first, saved copy when offline. Photos and other services are left alone. */
self.addEventListener('fetch',function(e){
 var url=new URL(e.request.url),base=new URL('./',self.location.href),name;
 if(e.request.method!=='GET'||url.origin!==base.origin||url.pathname.indexOf(base.pathname)!==0)return;
 name=url.pathname.substring(base.pathname.length);
 if(name===''||name==='index.html')name='./';
 if(FILES.indexOf(name)<0)return;
 e.respondWith(fetch(e.request).then(function(r){
  if(r.ok&&!r.redirected){var copy=r.clone();e.waitUntil(caches.open(CACHE).then(function(c){return c.put(name,copy);}));}
  return r;
 })['catch'](function(){return caches.open(CACHE).then(function(c){return c.match(name);});}));
});
