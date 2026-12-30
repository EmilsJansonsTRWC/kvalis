// Painting free time on the week grid.
// Click or drag over cells to mark free time. A click on a day heading toggles
// the whole day, a click on a time label toggles that time on every day.
(function () {
  const grid = document.getElementById("paint-grid");
  if (!grid) return;
  const form = document.getElementById("paint-form");
  const input = document.getElementById("cells-input");
  let painting = false;
  let paintOn = true;

  // Only cells that are "on" or "off" can be changed (not past or locked ones).
  const editable = (cell) => cell.classList.contains("on") || cell.classList.contains("off");
  const setCell = (cell, on) => {
    if (!editable(cell)) return;
    cell.classList.toggle("on", on);
    cell.classList.toggle("off", !on);
  };

  grid.addEventListener("pointerdown", (event) => {
    const cell = event.target.closest("td.cell");
    if (!cell || !editable(cell)) return;
    painting = true;
    paintOn = !cell.classList.contains("on"); // the first cell decides what is painted
    setCell(cell, paintOn);
    event.preventDefault();
  });

  // elementFromPoint also works for touch screens, where pointer events do not
  // move from one cell to the next on their own.
  grid.addEventListener("pointermove", (event) => {
    if (!painting) return;
    const element = document.elementFromPoint(event.clientX, event.clientY);
    const cell = element && element.closest ? element.closest("td.cell") : null;
    if (cell) setCell(cell, paintOn);
  });
  window.addEventListener("pointerup", () => { painting = false; });

  // Toggle all editable cells matching the selector: all on -> off, otherwise on.
  const toggleGroup = (selector) => {
    const cells = Array.from(grid.querySelectorAll(selector)).filter(editable);
    const allOn = cells.every((cell) => cell.classList.contains("on"));
    cells.forEach((cell) => setCell(cell, !allOn));
  };
  grid.addEventListener("click", (event) => {
    const head = event.target.closest("th.day-head");
    if (head) toggleGroup('td.cell[data-day="' + head.dataset.day + '"]');
    const label = event.target.closest("th.time-label");
    if (label) toggleGroup('td.cell[data-row="' + label.dataset.row + '"]');
  });

  const clear = document.getElementById("clear-button");
  if (clear) {
    clear.addEventListener("click", () => {
      grid.querySelectorAll("td.cell.on").forEach((cell) => setCell(cell, false));
    });
  }

  // Send the painted cells as "day:row,day:row,..." with the form.
  form.addEventListener("submit", () => {
    const cells = Array.from(grid.querySelectorAll("td.cell.on"));
    input.value = cells.map((cell) => cell.dataset.day + ":" + cell.dataset.row).join(",");
  });
})();