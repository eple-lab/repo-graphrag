/* 그래프 화면. 사이트(/graph)에서는 /api/viz에서 받고, 저장한 HTML에서는 안에 담긴 데이터를 쓴다. vis-network의 전역 vis를 쓴다.
 *
 * 하는 일
 * 1. 처음 보이는 노드로 자리를 잡은 뒤 물리 계산을 끄고, 감춘 노드는 빈자리에 미리 놓는다. 켜고 꺼도 자리가 그대로다.
 * 2. 종류별 켜고 끄기, 한 곳에서만 쓰는 노드 보기.
 * 3. 노드를 누르면 이웃만 또렷하게 하고 안내 칸을 띄운다. 키보드로는 프로젝트 고르기 칸을 쓴다.
 * 4. 자리를 잡은 뒤 화면 비율에 맞춰 벌리고, 겹친 이름을 밀어낸다.
 * 5. 누른 노드의 이름을 Ctrl+C나 단추로 복사한다. 글자를 끌어 고른 것이 있으면 원래대로 그것을 복사한다.
 * 6. '움직이기'를 누른 동안만 물리 계산을 켠다. 다시 누르면 전후를 비교할 수 있게 원래 자리로 돌린다.
 * 7. 선을 누르면 그 관계를 어느 파일에서 알았는지 보여 주고, 고정한 커밋의 GitHub 파일로 잇는다.
 * 8. 글자는 textContent로만 넣는다.
 *
 * 근거: docs/decisions/0012-language-as-toggle.md, 0013-all-public-repos.md
 *
 * 이력
 * 2026-12-28  eple  처음 작성 — 켜고 끄기와 안내 칸
 * 2026-12-28  eple  저장소 23개에 맞게 다시 씀 — 종류별 거르기, 이웃 강조, 사이트 화면
 * 2026-12-28  eple  전체 선택·해제, 이름 복사, 모든 노드에 안내 칸, 상세 보기를 단추 모양으로
 * 2026-12-28  eple  이어진 프로젝트를 누를 수 있는 태그로, 단추 간격 정리
 * 2026-12-29  eple  움직이기 단추 추가
 * 2026-12-29  eple  선을 누르면 근거 파일 보기, 모델명 태그 추가, 움직이기를 천천히
 */
(async () => {
  const root = document.getElementById("graph");

  /** 요소를 만든다. 글자는 항상 textContent로 넣는다. */
  const make = (tag, props = {}, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children.filter((c) => c != null));
    return node;
  };

  // 사이트 주소에 따라 받을 데이터를 고른다
  const source = () => {
    const name = location.pathname.replace(/\/+$/, "").split("/")[2];
    if (!name) return "/api/viz/v1";
    return name === "v0" ? "/api/viz/v0" : `/api/viz/repo/${name}`;
  };

  let data;
  try {
    const inline = document.getElementById("graph-data");
    if (inline) data = JSON.parse(inline.textContent);
    else {
      const res = await fetch(source());
      if (res.status === 404) {
        root.replaceChildren(make("p", { textContent: "그런 프로젝트가 없어요. 위의 '바꾼 후 (v1)'에서 골라 주세요." }));
        return;
      }
      if (!res.ok) throw new Error("graph");
      data = await res.json();
    }
  } catch {
    root.replaceChildren(make("p", { textContent: "그래프를 불러오지 못했어요. 새로고침해 주세요." }));
    return;
  }
  document.dispatchEvent(new CustomEvent("graph-data", { detail: data }));

  const byId = new Map(data.nodes.map((n) => [n.id, n]));
  const on = { ...data.toggles };
  let single = false; // 한 곳에서만 쓰는 것도 보기
  const shown = (n) => on[n.kind] !== false && (!data.single || single || n.shared);
  const visible = (e) => shown(byId.get(e.from)) && shown(byId.get(e.to));

  const dot = (kind) => {
    const mark = make("i", { className: kind === "Helper" ? "dot diamond" : "dot" });
    mark.style.backgroundColor = data.kinds[kind].color;
    return mark;
  };
  const check = (text, checked, change, mark) => {
    const box = make("input", { type: "checkbox", checked, disabled: true, autocomplete: "off" });
    box.addEventListener("change", () => change(box.checked));
    return make("label", {}, box, mark, ` ${text}`);
  };

  const nodeCount = make("span");
  const edgeCount = make("span");
  const bar = make("div", { className: "bar" }, make("span", {}, "노드 ", nodeCount, "개 · 관계 ", edgeCount, "개"));
  const projects = data.nodes.filter((n) => n.kind === "Repo" && data.cards[n.id]);
  const chooser = projects.length ? make("select", {}, make("option", { value: "", textContent: "프로젝트 고르기" }),
    ...projects.map((n) => make("option", { value: n.id, textContent: n.label }))) : null;
  if (chooser) {
    chooser.setAttribute("aria-label", "프로젝트 안내 보기");
    bar.append(chooser);
  }
  const zoomIn = make("button", { type: "button", textContent: "확대" });
  const zoomOut = make("button", { type: "button", textContent: "축소" });
  const whole = make("button", { type: "button", textContent: "전체 보기" });
  const mover = make("button", { type: "button", textContent: "움직이기", disabled: true, title: "노드를 끌면 이어진 것이 따라 움직입니다" });
  bar.append(zoomIn, zoomOut, whole, mover);

  const switches = Object.keys(data.toggles).map((kind) => check(data.kinds[kind].label, on[kind],
    (value) => { on[kind] = value; redraw(); }, dot(kind)));
  const boxes = [...switches];
  if (data.single) {
    const label = check("한 곳에서만 쓰는 것도 보기", false, (value) => { single = value; redraw(); });
    label.className = "single";
    switches.push(label);
  }
  if (switches.length) {
    // 종류만 한꺼번에 바꾼다. '한 곳에서만 쓰는 것'은 뜻이 달라 따로 둔다
    const setAll = (value) => make("button", { type: "button", textContent: value ? "전체 선택" : "전체 해제", onclick: () => {
      if (!ready) return;
      Object.keys(data.toggles).forEach((kind, i) => { on[kind] = value; boxes[i].querySelector("input").checked = value; });
      redraw();
    } });
    if (Object.keys(data.toggles).length > 2) switches.unshift(make("span", { className: "all" }, setAll(true), setAll(false)));
    bar.append(make("details", { className: "picks", open: !matchMedia("(max-width: 600px)").matches },
      make("summary", { textContent: "표시할 항목" }), make("div", {}, ...switches)));
  }

  const legend = make("ul", { className: "legend" },
    ...Object.keys(data.kinds).filter((k) => !(k in data.toggles)).map((k) => make("li", {}, dot(k), data.kinds[k].label)),
    data.edges.some((e) => e.new) ? make("li", {}, make("b", { className: "new" }), "새로 더한 관계") : null);
  const canvas = make("div", { id: "mynetwork" });
  const title = make("h2");
  const body = make("div");
  const more = make("a", { href: "#", className: "go" });
  const copier = make("button", { type: "button", textContent: "이름 복사" });
  const copied = make("p", { className: "copied" });
  copied.setAttribute("role", "status");
  const closer = make("button", { type: "button", textContent: "닫기" });
  const card = make("aside", { id: "card", hidden: true }, title, body, more, make("div", { className: "acts" }, copier, closer), copied);
  card.setAttribute("aria-live", "polite");
  root.replaceChildren(bar, legend, make("p", { className: "note", textContent: data.note, hidden: !data.note }),
    make("div", { className: "stage" }, canvas, card));

  const edgeById = new Map(data.edges.map((e) => [e.id, e]));
  let focus = "";
  let chosen = ""; // 누른 선
  let copyText = "";
  let ready = false;
  let near = new Set();

  const labelColor = () => getComputedStyle(root).getPropertyValue("--label").trim() || "#1c2733";
  const nodeStyle = (n) => {
    const big = n.kind === "Repo" || n.kind === "Implementation";
    const dim = (focus || chosen) && !near.has(n.id);
    const color = data.kinds[n.kind].color;
    const border = n.kind === "Repo" ? "#7fa7cf" : color;
    return {
      id: n.id,
      color: { background: color, border, highlight: { background: color, border: "#14b8a6" }, hover: { background: color, border: "#14b8a6" } },
      opacity: dim ? 0.12 : 1,
      font: { color: dim ? "rgba(128,140,160,0.2)" : big ? "#ffffff" : labelColor(), size: n.kind === "Repo" ? 21 : 18 },
    };
  };
  const edgeStyle = (e) => {
    const lit = chosen ? e.id === chosen : !focus || e.from === focus || e.to === focus;
    const color = e.new ? "#e07b39" : e.weak ? "#9aa5b1" : "#8c9cb0";
    return { id: e.id, width: e.id === chosen ? 4 : e.new ? 2.5 : e.weak ? 0.7 : 1, color: { color, highlight: color, hover: color, opacity: !lit ? 0.06 : e.id === chosen ? 1 : e.weak ? 0.5 : 0.8 } };
  };
  const visNode = (n) => ({
    ...nodeStyle(n), label: n.label, title: `${data.kinds[n.kind].label}: ${n.name}`,
    shape: n.kind === "Repo" || n.kind === "Implementation" ? "box" : n.kind === "Helper" ? "diamond" : "dot", size: 12,
  });
  const visEdge = (e) => ({ ...edgeStyle(e), from: e.from, to: e.to, title: e.title, arrows: "to" });

  const nodes = new vis.DataSet(data.nodes.filter(shown).map(visNode));
  const edges = new vis.DataSet(data.edges.filter(visible).map(visEdge));
  const count = () => {
    nodeCount.textContent = data.nodes.filter(shown).length;
    edgeCount.textContent = data.edges.filter(visible).length;
  };
  count();

  const wide = data.spring > 90;
  const network = new vis.Network(canvas, { nodes, edges }, {
    layout: { randomSeed: 7, improvedLayout: true },
    physics: {
      solver: "forceAtlas2Based",
      forceAtlas2Based: { springLength: data.spring, avoidOverlap: wide ? 1 : 0.6, gravitationalConstant: -70 },
      stabilization: { iterations: 400, fit: true },
    },
    interaction: { hover: true, keyboard: false },
    edges: { smooth: false, arrows: { to: { scaleFactor: 0.5 } } },
  });
  const fit = () => network.fit({ nodes: nodes.getIds({ filter: (n) => !n.hidden }) });

  // 화면의 가로세로 비율에 맞춰 긴 쪽으로 벌린다. 정사각형으로 모이면 넓은 화면에서 글자가 작아진다
  const stretch = () => {
    const at = Object.entries(network.getPositions());
    if (at.length < 3) return;
    const size = (axis) => Math.max(...at.map(([, p]) => p[axis])) - Math.min(...at.map(([, p]) => p[axis]));
    const ratio = (canvas.clientWidth / canvas.clientHeight) / (size("x") / size("y"));
    const grow = (value) => Math.min(Math.max(value, 1), 1.8);
    for (const [id, p] of at) network.moveNode(id, p.x * grow(ratio), p.y * grow(1 / ratio));
  };

  // 이미 놓인 점과 겹치지 않는 가장 가까운 자리를 찾는다. 난수를 쓰지 않아 늘 같다
  const freeSpot = (from, taken) => {
    for (let r = 0; r <= 2000; r += 15) {
      for (let i = 0; i < 24; i++) {
        const angle = (i * Math.PI) / 12;
        const p = { x: from.x + r * Math.cos(angle), y: from.y + r * Math.sin(angle) };
        if (taken.every((q) => ((p.x - q.x) / q.w) ** 2 + ((p.y - q.y) / 62) ** 2 >= 1)) return p;
      }
    }
    return from;
  };

  // 감춘 노드의 자리를 한 번에 정한다. 켜는 순서와 상관없이 늘 같은 자리에 나온다
  const placeHidden = () => {
    const at = network.getPositions();
    // 이름이 긴 네모 옆은 그만큼 더 비운다
    const taken = Object.entries(at).map(([id, p]) => {
      const box = network.getBoundingBox(id);
      return { ...p, w: Math.max(125, (box.right - box.left) / 2 + 65) };
    });
    if (!taken.length) return;
    const mean = (list) => ({ x: list.reduce((s, p) => s + p.x, 0) / list.length, y: list.reduce((s, p) => s + p.y, 0) / list.length });
    const center = mean(taken);
    const rest = data.nodes.filter((n) => !shown(n)).sort((a, b) => Number(b.shared) - Number(a.shared));
    const added = rest.map((n) => {
      const around = data.edges.filter((e) => e.to === n.id || e.from === n.id)
        .map((e) => at[e.to === n.id ? e.from : e.to]).filter(Boolean);
      const from = around.length ? mean(around) : { ...center };
      if (around.length === 1) {
        const length = Math.hypot(from.x - center.x, from.y - center.y) || 1;
        from.x += ((from.x - center.x) / length) * 90;
        from.y += ((from.y - center.y) / length) * 90;
      }
      const spot = freeSpot(from, taken);
      taken.push({ ...spot, w: 125 });
      at[n.id] = spot;
      return { ...visNode(n), x: spot.x, y: spot.y, hidden: true };
    });
    nodes.add(added);
    edges.add(data.edges.filter((e) => !visible(e)).map((e) => ({ ...visEdge(e), hidden: true })));
  };

  // 파일 경로처럼 긴 이름이 겹치면 읽을 수 없어, 이름까지 포함한 네모가 겹친 만큼 서로 밀어낸다
  const spread = () => {
    const items = nodes.getIds().map((id) => {
      const box = network.getBoundingBox(id);
      const at = network.getPositions([id])[id];
      return { id, ...at, w: box.right - box.left + 8, h: box.bottom - box.top + 6 };
    });
    for (let round = 0, moved = true; moved && round < 200; round++) {
      moved = false;
      items.forEach((a, i) => items.slice(i + 1).forEach((b) => {
        const x = (a.w + b.w) / 2 - Math.abs(a.x - b.x);
        const y = (a.h + b.h) / 2 - Math.abs(a.y - b.y);
        if (x <= 0 || y <= 0) return;
        moved = true;
        const axis = x < y ? "x" : "y";
        const push = ((a[axis] <= b[axis] ? -1 : 1) * (Math.min(x, y) + 1)) / 2;
        a[axis] += push;
        b[axis] -= push;
      }));
    }
    items.forEach((n) => network.moveNode(n.id, n.x, n.y));
  };

  let moving = false;
  let home = {}; // 움직이기 전의 자리
  const redraw = () => {
    if (focus && !shown(byId.get(focus))) close();
    if (chosen && !visible(edgeById.get(chosen))) close();
    const line = edgeById.get(chosen);
    near = new Set(line ? [line.from, line.to] : focus ? [focus] : []);
    if (focus) {
      for (const e of data.edges.filter(visible)) {
        if (e.from === focus) near.add(e.to);
        if (e.to === focus) near.add(e.from);
      }
    }
    nodes.update(data.nodes.map((n) => ({ ...nodeStyle(n), hidden: !shown(n), physics: shown(n) })));
    edges.update(data.edges.map((e) => ({ ...edgeStyle(e), hidden: !visible(e), physics: visible(e) })));
    count();
  };

  // 서버가 준 안내가 없는 노드(도메인, 언어, 파일 등)는 종류와 이어진 프로젝트만 보여 준다
  const plainCard = (n) => {
    const users = [...new Set(data.edges.filter((e) => e.to === n.id).map((e) => e.from))].sort();
    return { title: n.name, chips: users, chips_title: `이어진 곳 ${users.length}곳`, lines: [data.kinds[n.kind].label] };
  };

  // 이어진 노드를 태그로 보여 준다. 이 화면에 있으면 눌러서 옮겨 가고, 잘려서 없으면 글자만 둔다
  const chip = (id) => {
    const node = byId.get(id);
    if (!node) return make("span", { className: "chip", textContent: id.slice(id.indexOf(":") + 1) });
    return make("button", { type: "button", className: "chip", textContent: node.label, onclick: () => {
      select(id);
      closer.focus({ preventScroll: true }); // 누른 태그가 사라지므로 초점을 안내 칸 안에 남긴다
    } });
  };

  // 앞의 내용과 한 줄 띄운 작은 제목
  const section = (text) => make("p", { className: "section", textContent: text });
  const nameTags = (names) => (names?.length ? [make("p", { textContent: "모델명" }),
    make("div", { className: "chips" }, ...names.map((name) => make("span", { className: "chip name", textContent: name })))] : []);

  const select = (id) => {
    focus = byId.has(id) ? id : "";
    chosen = "";
    const info = data.cards[id] ?? (focus ? plainCard(byId.get(id)) : null);
    copied.textContent = "";
    card.hidden = !info;
    if (chooser) chooser.value = projects.some((n) => n.id === focus) ? focus : "";
    if (info) {
      copier.textContent = "이름 복사";
      copyText = byId.get(id).name;
      title.textContent = info.title;
      body.replaceChildren(...info.lines.map((text) => make("p", { textContent: text })),
        ...nameTags(info.names),
        ...(info.chips?.length ? [section(info.chips_title), make("div", { className: "chips" }, ...info.chips.map(chip))] : []));
      card.scrollTop = 0;
      more.hidden = !info.href;
      if (info.href) more.setAttribute("href", info.href);
      more.textContent = info.go ?? "자세히 보기 →";
    }
    redraw();
  };

  /** 누른 선의 관계와 근거 파일. 주소는 github.com만 연다. */
  const selectLine = (id) => {
    const e = edgeById.get(id);
    if (!e) return;
    focus = "";
    chosen = id;
    if (chooser) chooser.value = "";
    title.textContent = `${byId.get(e.from).label} → ${byId.get(e.to).label}`;
    const model = byId.get(e.to).kind === "Model";
    const lines = [`관계: ${e.title}`, ...(e.method ? [e.method] : []),
      ...(model && e.sources.length && !e.packages.length ? ["모델명: 원문에 적혀 있지 않음"] : []),
      ...(!model && e.packages.length ? [`패키지 이름: ${e.packages.join(", ")}`] : [])];
    body.replaceChildren(...lines.map((text) => make("p", { textContent: text })), ...nameTags(model ? e.packages : []),
      section(e.sources.length > 1 ? `근거 파일 ${e.sources.length}개` : e.sources.length ? "근거" : "근거 기록 없음"),
      make("ul", { className: "sources" }, ...e.sources.map((s) => make("li", {}, s.url?.startsWith("https://github.com/")
        ? make("a", { href: s.url, target: "_blank", rel: "noopener noreferrer", textContent: s.path }) : s.path))));
    more.hidden = true;
    copier.textContent = "경로 복사";
    copyText = e.sources.map((s) => `${e.repo}/${s.path}`).join("\n");
    copied.textContent = "";
    card.hidden = false;
    card.scrollTop = 0;
    redraw();
  };
  let opener = null;
  function close() {
    focus = "";
    chosen = "";
    card.hidden = true;
    if (chooser) chooser.value = "";
    if (opener) opener.focus();
    opener = null;
  }
  const dismiss = () => { close(); redraw(); };

  const move = () => {
    if (!ready) return;
    moving = !moving;
    mover.textContent = moving ? "제자리로" : "움직이기";
    if (moving) {
      home = network.getPositions();
      redraw(); // 감춘 노드가 보이지 않게 밀고 당기지 않도록 먼저 뺀다
      // 자리를 잡을 때의 힘을 그대로 쓰면 1초에 천 점 넘게 튄다. 눈으로 따라갈 수 있게 빠르기를 묶고 더 빨리 가라앉힌다
      network.setOptions({ physics: { enabled: true, maxVelocity: 1.7, minVelocity: 0.05, timestep: 0.2, adaptiveTimestep: false,
        forceAtlas2Based: { damping: 0.9, avoidOverlap: 0.2 } } });
      network.startSimulation();
    } else {
      network.stopSimulation();
      network.setOptions({ physics: { enabled: false } });
      for (const [id, p] of Object.entries(home)) network.moveNode(id, p.x, p.y);
      fit();
    }
  };

  const begin = () => {
    if (ready) return;
    ready = true;
    network.stopSimulation();
    network.setOptions({ physics: false });
    stretch();
    spread(); // 이웃이 똑같은 두 프로젝트는 같은 자리에 겹쳐 놓인다
    placeHidden();
    fit();
    root.querySelectorAll("input").forEach((box) => { box.disabled = false; });
    mover.disabled = false;
    root.dataset.ready = "true";
  };
  network.once("stabilizationIterationsDone", () => setTimeout(begin, 0));
  setTimeout(begin, 6000); // 끝났다는 알림이 오지 않아도 진행한다

  network.on("click", (event) => {
    if (!ready) return;
    opener = null;
    if (event.nodes[0]) select(event.nodes[0]);
    else if (event.edges[0]) selectLine(event.edges[0]);
    else dismiss();
  });
  for (const what of ["Node", "Edge"]) {
    network.on(`hover${what}`, () => { canvas.style.cursor = "pointer"; });
    network.on(`blur${what}`, () => { canvas.style.cursor = ""; });
  }
  if (chooser) {
    chooser.addEventListener("change", () => {
      if (!ready) return;
      opener = chooser;
      if (!chooser.value) { dismiss(); return; }
      select(chooser.value);
      // 좁은 화면에서는 이름이 작아 이웃이 보이는 크기로 당긴다
      if (!matchMedia("(max-width: 600px)").matches) return;
      network.fit({ nodes: [...near] });
      // 안내 칸이 아래를 가리므로 조금 물러나 위쪽에 둔다
      network.moveTo({ position: network.getViewPosition(), scale: Math.min(network.getScale() * 0.5, 1),
        offset: { x: 0, y: -card.offsetHeight / 2 } });
    });
    chooser.addEventListener("keydown", (event) => { if (event.key === "Enter" && !card.hidden && !more.hidden) more.focus(); });
  }
  closer.addEventListener("click", dismiss);
  // 붙여 넣기 권한을 묻지 않도록 브라우저의 복사 동작에 이름만 실어 보낸다
  document.addEventListener("copy", (event) => {
    if (!(focus || chosen) || String(getSelection()) || event.target.closest?.("input, textarea")) return;
    event.clipboardData.setData("text/plain", copyText);
    event.preventDefault();
    copied.textContent = `복사했어요: ${copyText}`;
  });
  copier.addEventListener("click", () => {
    getSelection().removeAllRanges();
    if (!document.execCommand("copy")) copied.textContent = "복사하지 못했어요. 이름을 끌어서 복사해 주세요.";
  });
  document.addEventListener("keydown", (event) => { if (event.key === "Escape" && !card.hidden) dismiss(); });
  const zoom = (factor) => network.moveTo({ scale: network.getScale() * factor });
  zoomIn.addEventListener("click", () => zoom(1.3));
  zoomOut.addEventListener("click", () => zoom(1 / 1.3));
  whole.addEventListener("click", fit);
  mover.addEventListener("click", move);
  addEventListener("resize", () => { if (ready && !focus) fit(); });
  matchMedia("(prefers-color-scheme: light)").addEventListener("change", redraw);
})();
