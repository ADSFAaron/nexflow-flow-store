function catalogCard(slug) {
  if (!slug || !/^[a-z0-9-]+$/.test(slug)) return null;
  return document.querySelector(`.flow-list [data-flow-slug="${slug}"]`);
}

function sharedFlowCard(activation, leaving) {
  if (!activation?.entry?.url) return null;

  const to = new URL(activation.entry.url);
  if (!activation.from?.url) {
    // The in-page return link carries the result even when the navigation entry omits its source.
    if (leaving || !to.pathname.endsWith("/catalog.html")) return null;
    return catalogCard(new URLSearchParams(to.hash.slice(1)).get("flow"));
  }

  const from = new URL(activation.from.url);
  const fromCatalog = from.pathname.endsWith("/catalog.html");
  const catalog = fromCatalog ? from : to;
  const detail = fromCatalog ? to : from;
  if (!catalog.pathname.endsWith("/catalog.html") || catalog.origin !== detail.origin) return null;

  const flowDirectory = new URL("flows/", catalog).pathname;
  if (!detail.pathname.startsWith(flowDirectory)) return null;
  const match = detail.pathname.slice(flowDirectory.length).match(/^([a-z0-9-]+)\.html$/);
  if (!match) return null;

  if (fromCatalog === leaving) {
    return catalogCard(match[1]);
  }
  return document.querySelector(".detail-heading");
}

function captureFlowCard(activation, transition, leaving) {
  if (!transition) return;

  const card = sharedFlowCard(activation, leaving);
  if (!card) return;

  const bounds = card.getBoundingClientRect();
  if (bounds.height === 0 || bounds.bottom <= 0 || bounds.top >= window.innerHeight) return;

  transition.types?.add("flow-detail");
  card.classList.add("flow-transition-target");
  const cleanup = () => card.classList.remove("flow-transition-target");
  const captured = leaving ? transition.finished : transition.ready;
  captured.then(cleanup, cleanup);
}

window.addEventListener("pageswap", (event) => {
  captureFlowCard(event.activation, event.viewTransition, true);
});

window.addEventListener("pagereveal", (event) => {
  captureFlowCard(window.navigation?.activation, event.viewTransition, false);
});
