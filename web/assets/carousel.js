const carousel = document.querySelector("[data-carousel]");
const controls = carousel.querySelector(".carousel-controls");
const status = carousel.querySelector("[data-carousel-status]");
const buttons = [...controls.querySelectorAll("button")];
const slides = buttons.map((button) => document.getElementById(button.getAttribute("aria-controls")));
let activeIndex = 0;

buttons.forEach((button, index) => {
  slides[index].hidden = false;
  button.addEventListener("click", () => {
    if (index === activeIndex) return;

    const direction = index > activeIndex ? "forward" : "backward";
    slides[activeIndex].dataset.motion = direction;
    slides[index].dataset.motion = direction;

    buttons[activeIndex].setAttribute("aria-pressed", "false");
    slides[activeIndex].setAttribute("aria-hidden", "true");
    button.setAttribute("aria-pressed", "true");
    slides[index].setAttribute("aria-hidden", "false");
    status.textContent = slides[index].querySelector("img").alt;
    activeIndex = index;
  });
});

controls.hidden = false;
