"use strict";

const noteField = document.querySelector("#note");
const noteCount = document.querySelector("#note-count");

if (noteField && noteCount) {
  const updateCount = () => {
    noteCount.textContent = `${noteField.value.length.toLocaleString("en-US")} / 4,000`;
  };
  noteField.addEventListener("input", updateCount);
  updateCount();
  document.querySelectorAll('a[href="#new-note"]').forEach((link) => {
    link.addEventListener("click", () => {
      const authorField = document.querySelector("#author");
      const target = authorField && !authorField.value ? authorField : noteField;
      target.focus({ preventScroll: true });
    });
  });
}
