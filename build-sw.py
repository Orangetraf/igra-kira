#!/usr/bin/env python3
"""Пересобирает sw.js: список всех файлов игры для предкэша + версия по их содержимому.
Запускать перед каждой публикацией: python3 build-sw.py"""
import hashlib, json, os, pathlib
root=pathlib.Path(__file__).parent
files=['index.html','manifest.webmanifest']
for sub in ['geroi','narody','kostyum']:
    for p in sorted((root/sub).rglob('*')):
        rel=p.relative_to(root).as_posix()
        if p.is_file() and not rel.startswith(('geroi/src/','narody/voices/')) and not p.name.startswith('.'):
            files.append(rel)
h=hashlib.sha1(b"sw2")
hashes={}
for f in files:
    b=(root/f).read_bytes(); h.update(f.encode()); h.update(b)
    hashes[f]=hashlib.sha1(b).hexdigest()[:8]
ver=h.hexdigest()[:10]
core=[f for f in files if '/' not in f or f.endswith('.js')]
media={f:hashes[f] for f in files if f not in core}
sw=f"""/* автогенерация: python3 build-sw.py — не править руками */
const VER='{ver}';
const CACHE='igra-'+VER;      // код игры: маленький, качается при обновлении сразу
const MEDIA='igra-media';     // картинки/звук: общий для всех версий, ключ = файл?h=хэш
const CORE={json.dumps(core, ensure_ascii=False)};
const FILES={json.dumps(media, ensure_ascii=False)};
const BASE=new URL(self.registration.scope).pathname;
const mkey=f=>BASE+f+'?h='+FILES[f];
self.addEventListener('install', e=>{{
  e.waitUntil(caches.open(CACHE).then(c=>c.addAll(CORE.map(f=>new Request(f, {{cache:'reload'}})))).then(()=>self.skipWaiting()));
}});
self.addEventListener('activate', e=>{{
  e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE && k!==MEDIA).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));
}});
// докачка медиа в фоне: только новых/изменённых; старые версии файлов удаляем
let filling=null;
function fill(){{
  if(filling) return filling;
  filling=(async()=>{{
    const c=await caches.open(MEDIA);
    const want=new Set(Object.keys(FILES).map(f=>new URL(mkey(f), location.origin).href));
    for(const r of await c.keys()) if(!want.has(r.url)) await c.delete(r);
    for(const f of Object.keys(FILES)){{
      const k=mkey(f);
      if(await c.match(k)) continue;
      try{{ const r=await fetch(BASE+f, {{cache:'reload'}}); if(r.ok) await c.put(k, r); }}catch(err){{ break; }}
    }}
  }})().finally(()=>{{ filling=null; }});
  return filling;
}}
self.addEventListener('fetch', e=>{{
  const u=new URL(e.request.url);
  if(e.request.method!=='GET' || u.origin!==location.origin || u.pathname.endsWith('message.txt')) return;
  const rel=decodeURIComponent(u.pathname).slice(BASE.length);
  if(FILES[rel]){{
    e.respondWith(caches.open(MEDIA).then(async c=>{{
      const hit=await c.match(mkey(rel));
      if(hit) return hit;
      const r=await fetch(e.request);
      if(r.ok) c.put(mkey(rel), r.clone());
      return r;
    }}));
    return;
  }}
  if(e.request.mode==='navigate') e.waitUntil(fill());
  e.respondWith(caches.open(CACHE).then(async c=>{{
    const hit=await c.match(rel===''?'index.html':e.request, {{ignoreSearch:true}});
    if(hit) return hit;
    return fetch(e.request);
  }}));
}});
"""
(root/'sw.js').write_text(sw, encoding='utf-8')
print(f'sw.js: {len(files)} файлов, версия {ver}')
