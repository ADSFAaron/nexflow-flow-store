const controls = document.querySelector("[data-catalog-controls]");
const query = document.querySelector("#flow-search");
const filters = [...controls.querySelectorAll("[data-filter]")];
const flows = [...document.querySelectorAll("[data-category]")];
const count = document.querySelector("[data-count-template]");
const empty = document.querySelector("[data-no-results]");
const filtersByName = new Map(filters.map((button) => [button.dataset.filter, button]));
const entries = flows.map((flow) => {
  const link = flow.querySelector("a");
  return {
    flow,
    link,
    slug: new URL(link.href).pathname.split("/").at(-1).replace(/\.html$/, ""),
    searchText: normalize(flow.textContent + " " + flow.dataset.search),
  };
});
let activeCategory = "all";

function normalize(value) {
  return value.normalize("NFKC").toLocaleLowerCase(document.documentElement.lang);
}

function updateResults() {
  const search = query.value.trim();
  const terms = normalize(search).split(/\s+/).filter(Boolean);
  const state = new URLSearchParams();
  if (search) state.set("q", search);
  if (activeCategory !== "all") state.set("category", activeCategory);

  filters.forEach((filter) => filter.setAttribute("aria-pressed", filter.dataset.filter === activeCategory));
  let visibleCount = 0;
  entries.forEach(({ flow, link, slug, searchText }) => {
    const inCategory = activeCategory === "all" || flow.dataset.category === activeCategory;
    const matches = inCategory && terms.every((term) => searchText.includes(term));
    flow.hidden = !matches;
    visibleCount += Number(matches);

    const destination = new URLSearchParams(state);
    destination.set("flow", slug);
    link.hash = destination.toString();
  });

  const template = visibleCount === 1 ? count.dataset.countOne : count.dataset.countTemplate;
  count.textContent = template.replace("{count}", visibleCount);
  empty.hidden = visibleCount !== 0;
  return state;
}

function restoreResults() {
  const state = new URLSearchParams(location.hash.slice(1));
  query.value = state.get("q") || "";
  const category = state.get("category");
  activeCategory = filtersByName.has(category) ? category : "all";
  updateResults();

  const slug = state.get("flow");
  const entry = entries.find((entry) => entry.slug === slug && !entry.flow.hidden);
  if (entry) entry.link.scrollIntoView({ block: "nearest" });
}

function storeResults() {
  const state = updateResults();
  const url = new URL(location.href);
  url.hash = state.toString();
  history.replaceState(null, "", url);
}

query.addEventListener("input", storeResults);
filters.forEach((button) => {
  button.addEventListener("click", () => {
    activeCategory = button.dataset.filter;
    storeResults();
  });
});
controls.hidden = flows.length === 0;
if (flows.length) restoreResults();
window.addEventListener("hashchange", restoreResults);
