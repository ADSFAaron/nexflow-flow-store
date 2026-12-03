const example = document.querySelector("[data-copy-example]");
const text = example.querySelector("blockquote");
const button = example.querySelector(".copy-button");
const status = document.querySelector("[data-copy-status]");

button.addEventListener("click", async () => {
  status.textContent = "";
  try {
    await navigator.clipboard.writeText(text.textContent.trim());
    status.textContent = status.dataset.success;
  } catch {
    const range = document.createRange();
    range.selectNodeContents(text);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
    status.textContent = status.dataset.fallback;
  }
});

button.hidden = false;
