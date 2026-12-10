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
h=hashlib.sha1()
for f in files: h.update(f.encode()); h.update((root/f).read_bytes())
ver=h.hexdigest()[:10]
sw=f"""/* автогенерация: python3 build-sw.py — не править руками */
const VER='{ver}';
const CACHE='igra-'+VER;
const FILES={json.dumps(files, ensure_ascii=False)};
self.addEventListener('install', e=>{{
  e.waitUntil(caches.open(CACHE).then(async c=>{{
    // по одному: один битый файл не ломает установку
    for(const f of FILES){{ try{{ await c.add(new Request(f, {{cache:'reload'}})); }}catch(err){{}} }}
  }}).then(()=>self.skipWaiting()));
}});
self.addEventListener('activate', e=>{{
  e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));
}});
self.addEventListener('fetch', e=>{{
  const u=new URL(e.request.url);
  if(e.request.method!=='GET' || u.origin!==location.origin || u.pathname.endsWith('message.txt')) return;
  e.respondWith(caches.open(CACHE).then(async c=>{{
    const hit=await c.match(e.request, {{ignoreSearch:true}});
    if(hit) return hit;
    const r=await fetch(e.request);
    if(r.ok) c.put(e.request, r.clone());
    return r;
  }}));
}});
"""
(root/'sw.js').write_text(sw, encoding='utf-8')
print(f'sw.js: {len(files)} файлов, версия {ver}')
