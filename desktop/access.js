// The small card beside System Settings. It can do two things: hand Luma's own app to a drag, and close.
"use strict";
document.getElementById("tile").addEventListener("dragstart", (e) => { e.preventDefault(); window.lumaAccess.drag(); });
document.getElementById("close").addEventListener("click", () => window.lumaAccess.close());
