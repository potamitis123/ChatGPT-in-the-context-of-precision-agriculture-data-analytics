// Draws a Plotly figure and, if its layout asks for one, plays an animation with controls.
const TOUCH = matchMedia("(pointer: coarse)").matches;
const CALM = matchMedia("(prefers-reduced-motion: reduce)").matches;

function kindOf({ layout }) {
  return layout.scene ? "3d" : layout.meta?.kind ?? "chart";
}

// What the reader can do with a figure, for the line below its title.
function hintFor(figure) {
  const hover = TOUCH ? "tap" : "hover over";
  const zoom = TOUCH ? "pinch" : "scroll";
  return {
    "3d": `Drag to turn, ${zoom} to zoom, ${hover} a bar for its value`,
    map: `Drag to move, ${zoom} to zoom, ${hover} a mark for details`,
    fixed: TOUCH ? "Tap for values" : "Hover for values",
    chart: TOUCH ? "Tap for values, use + and − to zoom"
      : "Hover for values, drag across to zoom in, double-click to zoom out",
  }[kindOf(figure)];
}

// Move a chart down if its legend or first header reaches into the toolbar.
async function clearToolbar(chart) {
  const bar = chart.querySelector(".modebar").getBoundingClientRect();
  const tops = [...chart.querySelectorAll(".legend, .annotation")]
    .map((part) => part.getBoundingClientRect())
    .filter((box) => box.right > bar.left && box.left < bar.right)
    .map((box) => box.top);
  const overlap = Math.ceil(bar.bottom + 2 - Math.min(...tops));
  if (!Number.isFinite(overlap) || overlap <= 0) return;
  // The margin in use can be larger than the one asked for, because a legend widens it.
  const margin = chart._fullLayout._size.t + overlap;
  chart.style.height = `${chart.clientHeight + overlap}px`;
  await Plotly.relayout(chart, { autosize: true, "margin.t": margin });
}

async function drawFigure(chart, { data, layout }) {
  const kind = kindOf({ layout });
  const narrow = chart.clientWidth < 500;
  if (layout.height) {
    // The element gets the height, so that the figure can still follow its width.
    chart.style.height = `${layout.height}px`;
    delete layout.height;
  }
  if (layout.scene) {
    // The camera distance suits a wide chart; a narrower one needs more to show all of it.
    const shape = (chart.clientWidth - (narrow ? 0 : 70)) / chart.clientHeight;
    const { eye } = layout.scene.camera;
    for (const axis of ["x", "y", "z"]) eye[axis] *= Math.max(1, 1.45 / shape) * (narrow ? 0.9 : 1);
    if (narrow) {
      Object.assign(data[0].colorbar,
        { orientation: "h", x: 0.5, xanchor: "center", y: 0.05, yanchor: "bottom", len: 0.95 });
      layout.scene.domain = { y: [0.16, 1] };
    }
  }
  // On a touch screen a finger on a chart must still be able to scroll the page.
  if (kind === "chart" || kind === "fixed") layout.dragmode = TOUCH || kind === "fixed" ? false : "zoom";
  await Plotly.newPlot(chart, data, layout, {
    responsive: true, scrollZoom: kind === "map" || kind === "3d", displaylogo: false,
    // Two rows of buttons on a narrow map leave no room for the toolbar.
    displayModeBar: !(narrow && layout.updatemenus?.length > 1), showTips: false,
    toImageButtonOptions: { format: "png", scale: 3, filename: document.title },
    // Named one by one, because Plotly's own set includes a button that uploads the chart.
    modeBarButtons: [{
      "3d": ["toImage", "resetCameraDefault3d"],
      fixed: ["toImage"],
    }[kind] ?? ["toImage", "zoomIn2d", "zoomOut2d", "resetScale2d"]],
  });
  if (kind === "chart" || kind === "fixed") await clearToolbar(chart);
  const plan = layout.meta;
  if (!plan?.animation || !chart.isConnected) return;

  const button = Object.assign(document.createElement("button"), { type: "button" });
  const controls = document.createElement("div");
  controls.className = "controls";
  controls.append(button);
  chart.after(controls);

  let playing = false;
  let advance;
  function play(on) {
    playing = on;
    button.textContent = on ? "Pause" : "Play";
    if (on) requestAnimationFrame((start) => run(start));
  }
  // One loop for both animations; it ends when the chart leaves the page.
  async function run(last) {
    while (playing && chart.isConnected) {
      const now = await new Promise(requestAnimationFrame);
      if (playing && chart.isConnected) await advance((now - last) / 1000);
      last = now;
    }
  }

  if (plan.animation === "rotate") {
    advance = (seconds) => {
      const { x, y, z } = chart._fullLayout.scene.camera.eye;
      const turn = (Math.min(seconds, 0.1) * plan.degreesPerSecond * Math.PI) / 180;
      return Plotly.relayout(chart, {
        "scene.camera.eye": {
          x: x * Math.cos(turn) - y * Math.sin(turn), y: x * Math.sin(turn) + y * Math.cos(turn), z,
        },
      });
    };
    // Someone who takes hold of the chart wants to look at it from there.
    chart.addEventListener("pointerdown", () => play(false), true);
  } else {
    const { i, j, k } = data[0];
    const end = plan.triangles.length - 1;
    const slider = Object.assign(document.createElement("input"),
      { type: "range", min: 0, max: end, value: end });
    slider.setAttribute("aria-label", "Date");
    controls.append(slider);
    let waited = 0;
    const show = (step) => {
      slider.value = step;
      const n = Math.max(plan.triangles[step], 1);
      return Plotly.update(chart,
        { i: [i.slice(0, n)], j: [j.slice(0, n)], k: [k.slice(0, n)] },
        { "annotations[0].text": plan.labels[step] }, [0]);
    };
    advance = async (seconds) => {
      waited += seconds;
      if (waited < 1 / plan.stepsPerSecond) return;
      waited = 0;
      if (Number(slider.value) < end) await show(Number(slider.value) + 1);
      else play(false);
    };
    slider.addEventListener("input", () => { play(false); show(Number(slider.value)); });
    button.addEventListener("click", () => {
      if (!playing && Number(slider.value) === end) show(0);
    });
    if (!CALM) await show(0);
  }
  button.addEventListener("click", () => play(!playing));
  play(!CALM);
}
