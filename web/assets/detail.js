const backLink = document.querySelector(".back-link");
const params = new URLSearchParams(location.hash.slice(1));

if (params.has("flow")) {
  backLink.hash = params.toString();
}
