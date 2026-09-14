"use strict";

document.querySelectorAll("textarea[data-note-counter]").forEach((field) => {
  const counter = document.getElementById(field.dataset.noteCounter);
  if (!counter) return;
  const update = () => {
    counter.textContent = `${field.value.length.toLocaleString("en-US")} / 4,000`;
  };
  field.addEventListener("input", update);
  update();
});

document.querySelectorAll('a[href="#new-note"]').forEach((link) => {
  link.addEventListener("click", () => {
    const author = document.querySelector("#author");
    const note = document.querySelector("#note");
    const target = author && !author.value ? author : note;
    if (target) target.focus({ preventScroll: true });
  });
});
