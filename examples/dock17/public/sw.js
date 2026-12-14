const scope = new URL(self.registration.scope);
const cacheName = "dock17-shell:" + scope.href;
const appFiles = ["./", "ru/", "app.webmanifest", "ru/app.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png"];
appFiles.push(
    "assets/bikes/vector.glb", "assets/bikes/manta.glb", "assets/bikes/modules.glb",
    "assets/garage/iskra.webp", "assets/garage/vector.webp", "assets/garage/manta.webp",
    "assets/courses/relay.glb", "assets/courses/eclipse.glb",
);
const appPaths = new Set(appFiles.map(file => new URL(file, scope).pathname));

self.addEventListener("install", event => {
    event.waitUntil((async () => {
        const cache = await caches.open(cacheName);
        await cache.addAll(appFiles.map(file => new Request(new URL(file, scope), { cache: "reload" })));
    })());
});
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", event => {
    if (event.request.method !== "GET") return;
    const url = new URL(event.request.url);
    if (url.origin !== scope.origin) return;
    const canonical = new URL(url.pathname.replace(/\/index\.html$/, "/"), scope.origin);
    const storyFile = canonical.pathname.startsWith(scope.pathname + "assets/story/");
    if (!appPaths.has(canonical.pathname) && (!storyFile || event.request.headers.has("range"))) return;
    event.respondWith(serveGameFile(event.request, canonical.href));
});

async function serveGameFile(request, canonical) {
    const cache = await caches.open(cacheName);
    let response;
    try {
        response = await fetch(request);
    } catch (networkError) {
        const cached = await cache.match(canonical);
        if (cached) return cached;
        throw networkError;
    }
    if (!response.ok) return await cache.match(canonical) ?? response;
    if (response.status !== 200) return response;
    try { await cache.put(canonical, response.clone()); }
    catch { /* Storage quotas do not stop the online game. */ }
    return response;
}
