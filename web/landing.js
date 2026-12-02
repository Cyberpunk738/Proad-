"use strict";
const get = id => document.getElementById(id);
for (const [id, fixed] of [["first-layout",false],["fixed-layout",true]]) {
  get(id).addEventListener("click", () => {
    get("first-layout").setAttribute("aria-pressed", String(!fixed));
    get("fixed-layout").setAttribute("aria-pressed", String(fixed));
    get("repair-image").src = fixed ? "/example-board.svg" : "/example-before.svg";
    get("repair-image").alt = fixed ? "Corrected layout with resistor R1 moved away from H1" : "First layout with R1 beside H1";
    get("repair-note").textContent = fixed ? "The built-in rule moved R1 by 1.52 mm. The screw hole stayed in place. KiCad passed attempt two." :
      "The space reserved for resistor R1 overlaps the space around screw hole H1.";
  });
}
