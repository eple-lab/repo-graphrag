/* 그래프 HTML 안에 함께 넣는 화면 동작. pyvis가 만든 전역 network, nodes, edges를 쓴다.
 *
 * 하는 일
 * 1. 언어·보조 도구를 켜고 끈다. 원래 있던 노드는 움직이지 않고, 새 노드만 빈자리에 놓는다.
 * 2. 프로젝트나 기술을 누르면 안내 칸을 띄운다. 글자는 textContent로만 넣는다.
 * 3. 상세 화면은 자리를 다 잡은 뒤 겹친 글자를 벌리고 전체가 보이게 맞춘다.
 *
 * 근거: docs/decisions/0012-language-as-toggle.md
 *
 * 이력
 * 2026-12-28  eple  처음 작성 — 켜고 끄기와 안내 칸
 */
(() => {
  const data = JSON.parse(document.getElementById("extra").textContent);
  const boxes = [...document.querySelectorAll("input[data-kind]")];
  const card = document.getElementById("card");
  let placed = false;
  let opener = null;

  // 반복 횟수 없이 바로 움직이며 자리를 잡으면 vis가 끝남 이벤트를 내지 않아 상태를 직접 본다. 5초가 지나면 그냥 진행한다
  const whenSettled = (then, tries = 0) => {
    if (tries && (network.physics.stabilized || tries > 50)) then();
    else setTimeout(whenSettled, tries ? 100 : 300, then, tries + 1);
  };

  // 선이 다른 점을 지나가면 그 점에서 나온 선처럼 보인다
  const crosses = (a, b, q) => {
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    const t = ((q.x - a.x) * dx + (q.y - a.y) * dy) / (dx * dx + dy * dy || 1);
    return t > 0.05 && t < 0.95 && Math.hypot(a.x + t * dx - q.x, a.y + t * dy - q.y) < 24;
  };

  // 이미 놓인 점과 겹치지 않는 가장 가까운 자리를 찾는다. 난수를 쓰지 않아 늘 같다
  const freeSpot = (from, taken, inside) => {
    for (let r = 0; r <= 900; r += 15) {
      for (let i = 0; i < 24; i++) {
        const angle = (i * Math.PI) / 12;
        const p = { x: from.x + r * Math.cos(angle), y: from.y + r * Math.sin(angle) };
        if (inside(p) && taken.every((q) => ((p.x - q.x) / 105) ** 2 + ((p.y - q.y) / 65) ** 2 >= 1)) return p;
      }
    }
    return null;
  };

  const place = () => {
    network.setOptions({ physics: false });
    const at = network.getPositions();
    const taken = Object.values(at);
    const center = {
      x: taken.reduce((sum, p) => sum + p.x, 0) / taken.length,
      y: taken.reduce((sum, p) => sum + p.y, 0) / taken.length,
    };
    const canvas = document.getElementById("mynetwork");
    const low = network.DOMtoCanvas({ x: 60, y: 30 });
    const high = network.DOMtoCanvas({ x: canvas.clientWidth - 60, y: canvas.clientHeight - 90 });
    const inView = (p) => p.x >= low.x && p.x <= high.x && p.y >= low.y && p.y <= high.y;
    for (const node of data.weak.nodes) {
      const near = data.weak.edges.filter((e) => e.to === node.id).map((e) => at[e.from]);
      const from = {
        x: near.reduce((sum, p) => sum + p.x, 0) / near.length,
        y: near.reduce((sum, p) => sum + p.y, 0) / near.length,
      };
      if (near.length === 1) {
        const length = Math.hypot(from.x - center.x, from.y - center.y) || 1;
        from.x += ((from.x - center.x) / length) * 120;
        from.y += ((from.y - center.y) / length) * 120;
      }
      const clear = (p) => inView(p) && !near.some((a) => Object.values(at).some((q) => crosses(a, p, q)));
      const spot = freeSpot(from, taken, clear) || freeSpot(from, taken, inView) || freeSpot(from, taken, () => true) || from;
      Object.assign(node, { x: spot.x, y: spot.y, physics: false });
      taken.push(spot);
    }
    placed = true;
  };

  const toggle = (box) => {
    if (!placed) place();
    const added = data.weak.nodes.filter((n) => n.kind === box.dataset.kind);
    const ids = new Set(added.map((n) => n.id));
    const lines = data.weak.edges.filter((e) => ids.has(e.to));
    if (box.checked) {
      nodes.add(added.map((n) => ({ ...n })));
      edges.add(lines);
    } else {
      const now = network.getPositions([...ids]);
      added.forEach((n) => Object.assign(n, now[n.id]));
      edges.remove(lines.map((e) => e.id));
      nodes.remove([...ids]);
    }
    document.querySelector(`[data-legend="${box.dataset.kind}"]`).hidden = !box.checked;
    document.getElementById("node-count").textContent = nodes.length;
    document.getElementById("edge-count").textContent = edges.length;
  };

  if (boxes.length) {
    // 자리를 다 잡기 전에 켜면 배치가 흐트러지므로 그때까지 잠근다
    whenSettled(() => boxes.forEach((box) => { box.disabled = false; }));
    boxes.forEach((box) => box.addEventListener("change", () => toggle(box)));
  }
  // 파일 경로처럼 긴 이름이 겹치면 읽을 수 없어, 이름까지 포함한 네모가 겹친 만큼 서로 밀어낸다
  const spread = () => {
    network.setOptions({ physics: false });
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
    network.fit();
  };
  if (data.fit) whenSettled(spread);

  const close = () => {
    card.hidden = true;
    if (opener) opener.focus();
    opener = null;
  };

  const show = (id) => {
    const info = data.cards[id];
    card.hidden = !info;
    if (!info) return;
    card.querySelector("h2").textContent = info.title;
    card.querySelector("div").replaceChildren(...info.lines.map((text) => {
      const line = document.createElement("p");
      line.textContent = text;
      return line;
    }));
    const link = card.querySelector("a");
    link.hidden = !info.href;
    if (info.href) link.setAttribute("href", info.href);
  };

  if (card) {
    network.on("click", (event) => { opener = null; show(event.nodes[0]); });
    document.querySelectorAll("button[data-node]").forEach((button) => button.addEventListener("click", () => {
      opener = button;
      show(button.dataset.node);
      card.querySelector("a").focus();
    }));
    card.querySelector("button").addEventListener("click", close);
    document.addEventListener("keydown", (event) => { if (event.key === "Escape" && !card.hidden) close(); });
  }
})();
