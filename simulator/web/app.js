"use strict";
const channel = $("channel"),
  scope = $("scope"),
  tabs = [...$("tabs").children];
const labels = { arm: "ARM", controls: "Control preview", menu: "Menu only", switch: "Switch only" };
const ctx = $("overlay").getContext("2d"),
  decoder = new TextDecoder();
let db, compiled, api, bytes, mods, worker, picker, noticeTimer, lockTimer, tab, topFocus, live, stats;
function notify(msg) {
  $("toast").textContent = msg;
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => ($("toast").textContent = ""), 3200);
}
function string(ptr) {
  return decoder.decode(bytes.subarray(ptr, bytes.indexOf(0, ptr)));
}
function element(tag, content) {
  const el = document.createElement(tag);
  el.textContent = content;
  return el;
}
function link(title, href) {
  const a = element("a", title);
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener";
  return a;
}
function describe(app) {
  if (app.guest?.keys)
    return "Original picker and on-screen display. The photograph does not change color.";
  if (app.id === "GRAIL")
    return "ON arms the controller. Choose Preview time-lapse below the camera to try a simulated sequence. Camera capture and metering are unavailable.";
  if (app.id === "HelloA7M3") return "Original on/off diagnostic in virtual memory.";
  if (app.id === "ModsTabLook") return "Switch between the Mods artwork and the star icon.";
  if (app.id === "MenuTouchFull")
    return "Adds page swipes. The web simulator always allows mouse and tap shortcuts.";
  return app.level === "menu"
    ? "Original settings and choices. Hardware effects unavailable."
    : "Loader switch only. Hardware effects unavailable.";
}
function report() {
  const v = db.versions;
  $("version").textContent =
    (channel.value === "stable"
      ? "Published test pack · " + v.release
      : "Development · prism-mods " + v.mods.slice(0, 8)) +
    " · " +
    mods.length +
    " installed";
  $("scopeNote").textContent =
    channel.value === "stable"
      ? "Stable selects the published test pack. It is still experimental. Choose Development to explore newer apps."
      : "Development uses upstream app builds. The package previews the recipe’s membership. All α7 III includes experimental builds. Hardware evidence applies to individual tests, not every build or setting.";
  const details = $("details");
  details.replaceChildren();
  for (const m of mods) {
    const entry = element("section", "");
    entry.append(
      element("i", stats[m.id]?.error ? "Run failed" : labels[m.level]),
      element("b", m.name),
      element("small", describe(m)),
    );
    const state = stats[m.id];
    if (state) entry.append(element("small", state.summary));
    entry.append(link("Source ↗", m.source));
    if (m.id === "GRAIL") entry.append(" · ", link("Standalone simulator ↗", "time-lapse.html"));
    if (m.evidence) entry.append(" · ", link("Camera test ↗", m.evidence));
    details.append(entry);
  }
  if (scope.value === "catalog") {
    details.append(
      element("h3", "Other builds and projects"),
      element(
        "p",
        "Outside this α7 III profile. These projects are listed for reference and never run on the simulated body.",
      ),
    );
    for (const [name, url] of Object.entries(db.other)) {
      const item = element("section", "");
      item.append(link(name + " ↗", url));
      details.append(item);
    }
  }
}
function status() {
  const errors = Object.values(stats).filter((s) => s.error).length;
  const current = mods[api.entry(api.row())];
  const timeSelected = !live && tab === 6 && !topFocus && current?.id === "GRAIL";
  document.querySelector("#panel .camera").hidden = timeSelected;
  $("timePreview").hidden = !timeSelected;
  if (timeSelected) {
    const state = stats.GRAIL?.state;
    $("timeState").textContent =
      active("GRAIL") && state?.phase === 1 ? "Armed · " + state.frames + " frames" : "Separate web app";
  }
  const info = errors
    ? errors + " runtime error"
    : picker
      ? "ARM · Static photo"
      : live
        ? "Static live view"
        : tab !== 6
          ? "Sony tab · Preview only"
          : current
            ? labels[current.level] + " · " + mods.length + " mods"
            : mods.length + " mods · " + mods.filter((m) => m.guest).length + " emulated";
  $("status").textContent = info;
}
function frame(pixels) {
  const data = ctx.createImageData(640, 480);
  const rgba = new Uint16Array(pixels.buffer);
  for (let i = 0; i < rgba.length; i++) {
    const v = rgba[i],
      a = v & 15;
    if (!a) continue;
    for (let j = 0; j < 3; j++) data.data[4 * i + j] = (((v >> (12 - j * 4)) & 15) * 255) / a;
    data.data[4 * i + 3] = a * 17;
  }
  ctx.putImageData(data, 0, 0);
}
function result({ data }) {
  const { id, log, state, pixels, error } = data;
  const app = mods.find((m) => m.id === id);
  if (!app) return;
  let summary = error || log;
  if (error) {
    notify(app.name + " could not run. See Compatibility.");
    if (picker === app) {
      picker = null;
      live = false;
      draw();
    }
  } else if (pixels) {
    summary = state.armed ? "Picker active" : "Picker closed";
    if (app.looks?.[state.index]) summary += " · " + app.looks[state.index];
    if (picker === app) {
      frame(pixels);
      $("overlay").ariaLabel = summary;
    }
  } else if (state) {
    summary =
      (state.phase === 1 ? "Armed" : state.phase === 0 ? "Off" : "Phase " + state.phase) +
      " · " +
      state.frames +
      " frames · " +
      state.limit / 1000000 +
      " s ceiling";
  }
  stats[id] = { summary, error, state };
  if ($("report").open) report();
  status();
}
function options(i) {
  return bytes.slice(api.options(i), api.options(i) + 8);
}

// Use the upstream page's own controls. No writes back to the camera or custom capture UI.
const timeLab = $("timeLab");
const timeFrame = timeLab.querySelector("iframe");
$("timePreview").onclick = () => {
  const settings = options(mods.findIndex((m) => m.id === "GRAIL"));
  $("timeNote").textContent = "Loading sequence…";
  timeFrame.onload = () => {
    if (!timeLab.open) return;
    const doc = timeFrame.contentDocument;
    // SMOD omits the web-only write reserve (#7). The shutter ceiling follows it at #8.
    const fields = [1, 2, 3, 4, 5, 6, 8].map((n) => doc.getElementById("option" + n));
    const mode = doc.querySelectorAll("#modes button")[settings[0]];
    if (!mode || fields.some((field, i) => !field?.options[settings[i + 1]])) {
      $("timeNote").textContent = "Could not transfer settings. Check the sequence below.";
      return;
    }
    fields.forEach((field, i) => {
      if (field.selectedIndex === settings[i + 1]) return;
      field.selectedIndex = settings[i + 1];
      field.dispatchEvent(new Event("change"));
    });
    mode.click();
    $("timeNote").textContent = fields.some((field, i) => field.selectedIndex !== settings[i + 1])
      ? "The simulator adjusted incompatible settings. Camera settings are unchanged."
      : "Separate simulator. Changes here stay in the preview.";
  };
  timeLab.showModal();
  timeFrame.src = "time-lapse.html";
};
timeLab.onclose = () => {
  timeFrame.onload = null;
  timeFrame.removeAttribute("src");
  $("timePreview").blur();
};
function send(app, reason, key) {
  if (!worker) {
    worker = new Worker("arm.js");
    worker.onmessage = result;
    worker.onerror = () => {
      notify("ARM worker failed. Reset to retry.");
      $("status").textContent = "ARM unavailable";
    };
  }
  worker.postMessage({
    id: app.id,
    mod: reason === 1 ? app.guest : null,
    options: options(mods.indexOf(app)),
    reason,
    key,
  });
}
function keyToPicker(key) {
  clearTimeout(lockTimer);
  send(picker, null, key);
  if (key === "menu" || key === "ok") {
    picker = null;
    ctx.clearRect(0, 0, 640, 480);
    if (key === "menu") live = false;
  } else
    lockTimer = setTimeout(() => {
      if (picker) {
        keyToPicker("ok");
        draw();
      }
    }, 10000);
}
function enter() {
  const before = mods.map((m, i) => ({ on: api.enabled(i), opts: options(i) }));
  const close = api.enter();
  for (const [i, m] of mods.entries()) {
    if (!m.guest) continue;
    const on = api.enabled(i);
    if (before[i].on !== on) {
      send(m, on);
      if (on && m.guest.keys) {
        picker = m;
        keyToPicker("post");
      }
    } else if (on && options(i).some((v, j) => v !== before[i].opts[j])) send(m, 2);
  }
  if (close) live = true;
}
function changeTab(i) {
  tab = (i + tabs.length) % tabs.length;
  topFocus = true;
  api.root();
}
function navigate(key) {
  if (!api) return;
  if (live) {
    if (picker) keyToPicker(key === "speed" ? "ok" : key);
    else if (key === "menu") live = false;
    else notify("Press MENU to return to the camera menu.");
  } else if (key === "menu") {
    if (tab === 6 && (api.sub() >= 0 || api.folder())) {
      api.focus(0, 0);
      enter();
      topFocus = false;
    } else live = true;
  } else if (key === "speed") changeTab(tab + 1);
  else if (topFocus || tab !== 6) {
    if (key === "right" || key === "left") changeTab(tab + (key === "right" ? 1 : -1));
    else if (tab === 6) {
      topFocus = false;
      api.focus(0, 0);
    } else notify("Stock Sony tabs are navigation only. Select Mods to explore.");
  } else if (key === "ok") enter();
  else if (key === "left" || key === "right") {
    const p = api.page() + (key === "left" ? -1 : 1);
    if (p >= 0 && p < api.pages()) api.focus(p, 0);
    else changeTab(tab + (p < 0 ? -1 : 1));
  } else if (key === "up" || key === "down") {
    const next = api.row() + (key === "up" ? -1 : 1);
    if (next === api.count() && api.page() + 1 < api.pages()) api.focus(api.page() + 1, 0);
    else if (next < 0 && api.page() > 0) {
      api.focus(api.page() - 1, 0);
      api.focus(api.page(), api.count() - 1);
    } else if (next < 0 || next >= api.count()) topFocus = true;
    else api.focus(api.page(), next);
  }
  draw();
}
function press(key, cap = key) {
  flash(cap);
  navigate(key);
}
function active(id) {
  const i = mods.findIndex((m) => m.id === id);
  return i >= 0 && api.enabled(i);
}
function draw() {
  $("lcd").hidden = live;
  $("live").hidden = !live;
  if (!live) ctx.clearRect(0, 0, 640, 480);
  status();
  if (live) return;
  api.draw();
  const icon = active("ModsTabLook");
  $("icon").hidden = !icon;
  $("icon").nextElementSibling.hidden = icon;
  tabs.forEach((t, i) => {
    t.setAttribute("aria-selected", String(i === tab));
    t.classList.toggle("top", i === tab && topFocus);
  });
  $("rows").replaceChildren();
  $("pages").replaceChildren();
  $("lcdTitle").textContent = tab === 6 ? string(api.title()) : tabs[tab].ariaLabel;
  $("pg").textContent = tab === 6 ? api.page() + 1 + "/" + api.pages() : "";
  if (tab !== 6) return;
  for (let p = 0; p < api.pages(); p++) {
    const dot = element("button", "");
    dot.ariaLabel = "Page " + (p + 1);
    dot.classList.toggle("current", p === api.page());
    dot.onclick = () => {
      api.focus(p, 0);
      topFocus = false;
      draw();
    };
    $("pages").append(dot);
  }
  for (let r = 0; r < api.count(); r++) {
    const item = mods[api.entry(r)],
      button = element("button", "");
    const name = string(api.cell(r, 0));
    // α7 III pack_v4/patch_core_onoff.py changes action labels from "" / Active to OFF / ON.
    const value =
      item?.action && api.sub() < 0 && channel.value === "dev"
        ? api.enabled(api.entry(r))
          ? "ON"
          : "OFF"
        : string(api.cell(r, 1));
    button.append(element("span", name), element("span", value));
    button.classList.toggle("selected", !topFocus && api.row() === r);
    button.onclick = () => {
      if (!topFocus && api.row() === r) press("ok");
      else {
        api.focus(api.page(), r);
        topFocus = false;
        draw();
      }
    };
    $("rows").append(button);
    if (button.scrollWidth > button.clientWidth) button.style.fontSize = "19px";
  }
}
function resetCamera() {
  clearTimeout(lockTimer);
  clearTimeout(noticeTimer);
  $("toast").textContent = "";
  worker?.terminate();
  worker = null;
  picker = null;
  stats = {};
  tab = 6;
  topFocus = false;
  live = false;
  const stable = channel.value === "stable";
  for (const option of scope.options)
    option.disabled = stable && ["all", "catalog"].includes(option.value);
  if (stable && scope.selectedOptions[0].disabled) scope.value = "package";
  mods = stable ? db.stable : scope.value === "package" ? db.package : db.all;
  if (scope.value === "verified") mods = mods.filter((m) => m.evidence);
  api = new WebAssembly.Instance(compiled).exports;
  bytes = new Uint8Array(api.memory.buffer);
  for (const m of mods) {
    const input = Uint8Array.from(atob(m.menu), (c) => c.charCodeAt(0));
    bytes.set(input, api.buffer());
    if (!api.add(input.length)) throw Error("Invalid menu for " + m.name);
  }
  api.root();
  draw();
  $("status").dataset.ready = "true";
}
window.addEventListener("keydown", (e) => {
  if (
    e.metaKey ||
    e.altKey ||
    e.ctrlKey ||
    document.querySelector("dialog[open]") ||
    e.target.tagName === "SELECT"
  )
    return;
  if (e.key === "Enter" && e.target.matches("button")) return;
  if (e.target.matches("button") && e.key.startsWith("Arrow")) e.target.blur();
  const key = {
    ArrowUp: "up",
    ArrowDown: "down",
    ArrowLeft: "left",
    ArrowRight: "right",
    Enter: "ok",
    Escape: "menu",
    m: "menu",
    f: "speed",
    "[": "up",
    "]": "down",
  }[e.key];
  if (!key) return;
  e.preventDefault();
  press(key);
});
for (const id of ["guide", "credits", "report"]) {
  const dialog = $(id);
  dialog.onclick = (e) => {
    const r = dialog.getBoundingClientRect();
    if (
      e.target === dialog &&
      (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
    )
      dialog.close();
  };
  dialog.onclose = () => document.activeElement?.blur();
}
$("help").onclick = () => $("guide").showModal();
$("about").onclick = () => $("credits").showModal();
$("compat").onclick = () => {
  if (api) {
    report();
    $("report").showModal();
  }
};
$("restart").onclick = (e) => {
  if (db && compiled) resetCamera();
  e.currentTarget.blur();
};
for (const el of [channel, scope])
  el.onchange = () => {
    el.blur();
    if (!db || !compiled) return;
    resetCamera();
    if (scope.value === "catalog") $("compat").click();
  };
tabs.forEach(
  (t, i) =>
    (t.onclick = () => {
      if (api) {
        changeTab(i);
        topFocus = false;
        draw();
        t.blur();
      }
    }),
);
for (const b of document.querySelectorAll("[data-key]"))
  b.onclick = () => {
    press(b.dataset.key);
    b.blur();
  };
$("live").onclick = (e) => {
  const r = $("live").getBoundingClientRect();
  const x = (e.clientX - r.left) / r.width;
  press(picker ? (x < 0.3 ? "left" : x > 0.7 ? "right" : "ok") : "menu");
};
let touch, swiped = false;
screenFrame.addEventListener("pointerdown", (e) => {
  swiped = false;
  touch = e.clientX;
});
screenFrame.addEventListener("click", (e) => {
  if (swiped && e.detail) e.stopPropagation();
  swiped = false;
}, true);
screenFrame.addEventListener("pointerup", (e) => {
  const d = e.clientX - touch;
  if (!api || live || Math.abs(d) < 45) return;
  swiped = true;
  if (active("MenuTouchFull")) navigate(d < 0 ? "right" : "left");
  else notify("Switch on Menu Touch Full to swipe pages.");
});
screenFrame.addEventListener("wheel", handleScroll, { passive: false });
async function start() {
  const [data, wasm] = await Promise.all([fetch("catalog.json"), fetch("menu.wasm")]);
  if (!data.ok || !wasm.ok) throw Error("Missing build files");
  db = await data.json();
  compiled = await WebAssembly.compile(await wasm.arrayBuffer());
  const v = db.versions;
  $("refs").append(
    link(
      "prism-mods " + v.mods.slice(0, 8),
      "https://github.com/AlphaPrism-dev/prism-mods/tree/" + v.mods,
    ),
    " · ",
    link(
      "prism-loader " + v.loader.slice(0, 8),
      "https://github.com/AlphaPrism-dev/prism-loader/tree/" + v.loader,
    ),
    " · ",
    link("Published test pack", v.releaseUrl),
  );
  resetCamera();
}
start().catch((error) => {
  $("status").textContent = "Build unavailable";
  notify("Unable to load the camera. Reload to retry.");
  console.error(error);
});
