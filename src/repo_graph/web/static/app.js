/**
 * 둘러보기 화면. 왼쪽 나무를 눌러 펼치고, 고른 것을 오른쪽에 보여 준다.
 *
 * 하는 일
 * 1. /api/graph를 한 번 받아 프로젝트 → 묶음 → 항목 → 파일 순서로 펼친다.
 * 2. 찾기는 서버(/api/search)에 묻는다. 늦게 온 옛 답은 버린다.
 * 3. 값이 비어 있으면 "없음"과 "확인하지 않음"을 구분해 적는다.
 * 4. 모든 글자는 textContent로 넣고, 링크는 github.com만 연다.
 *
 * 근거: docs/decisions/0010-implementation-layer.md, 0011-two-screens.md
 *
 * 이력
 * 2026-12-28  eple  처음 작성
 * 2026-12-28  eple  서버가 켜 둔 경우에만 결과 확인 링크를 보임
 * 2026-12-28  eple  언어와 보조 도구 묶음 추가
 */
const KIND = { Repo: '프로젝트', Implementation: '구현 사례', Feature: '기능', Tech: '기술', Architecture: '아키텍처', Domain: '도메인',
  Service: '외부 서비스', Metric: '평가지표', Deployment: '배포', Database: 'DB', Language: '언어',
  Helper: '보조 도구', File: '파일', Document: '이유를 적은 문서' }
const GROUPS = ['Implementation', 'Tech', 'Architecture', 'Domain', 'Service', 'Database', 'Deployment', 'Metric', 'Language', 'Helper']
const $ = (id) => document.getElementById(id)
const key = (type, name) => `${type}:${name}`
const nodes = new Map()
let edges = []
let current = ''

/** 요소를 만든다. 글자는 항상 textContent로 넣는다. */
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props)
  node.append(...children.filter((c) => c != null))
  return node
}

const out = (id, type) => edges.filter((e) => e.from === id && (!type || nodes.get(e.to).type === type)).map((e) => nodes.get(e.to))
const into = (id) => edges.filter((e) => e.to === id).map((e) => nodes.get(e.from))
const shortName = (n) => (n.type === 'Implementation' ? n.name.split(' · ').slice(1).join(' · ')
  : n.type === 'File' || n.type === 'Document' ? n.name.split('/').slice(1).join('/') : n.name)
const repoOf = (n) => n.name.split(n.type === 'Implementation' ? ' · ' : '/')[0]

function link(n, text) {
  const safe = typeof n.url === 'string' && n.url.startsWith('https://github.com/')
  return safe ? el('a', { href: n.url, target: '_blank', rel: 'noopener noreferrer', textContent: text }) : el('span', { textContent: text })
}

function tag(n, text = shortName(n)) {
  return el('button', { className: 'tag', type: 'button', textContent: text, onclick: () => select(n.id) })
}

/** 나무의 한 줄. children이 있으면 누를 때 펼치고 접는다. */
function branch(text, id, children) {
  const row = el('button', { className: 'row', type: 'button', textContent: text })
  const item = el('li', {}, row)
  if (id) row.dataset.id = id
  if (children) {
    row.setAttribute('aria-expanded', 'false')
    let list = null
    item.open = (want) => {
      if (!list) item.append(list = el('ul', {}, ...children()))
      list.hidden = !want
      row.setAttribute('aria-expanded', String(want))
    }
  }
  row.onclick = () => {
    if (children) item.open(row.getAttribute('aria-expanded') !== 'true')
    if (id) select(id, true)
  }
  return item
}

function repoBranch(repo) {
  return branch(repo.name, repo.id, () => GROUPS.filter((type) => out(repo.id, type).length).map((type) => {
    const items = out(repo.id, type)
    const group = branch(`${KIND[type]} ${items.length}`, null, () => items.map((n) => branch(shortName(n), n.id,
      type === 'Implementation' ? () => [...out(n.id, 'File'), ...out(n.id, 'Document')].map((f) => branch(shortName(f), f.id)) : null)))
    if (type === 'Implementation') group.open(true)
    return group
  }))
}

function drawTree() {
  const wants = [['uses_agent', $('f-agent').value], ['uses_3d', $('f-3d').value], ['main_language', $('f-lang').value]]
  const all = [...nodes.values()].filter((n) => n.type === 'Repo')
  const shown = all.filter((r) => wants.every(([field, want]) => !want || String(r[field]) === want))
  const unknown = all.filter((r) => wants.some(([field, want]) => want && r[field] == null)).length
  $('count').textContent = shown.length ? `프로젝트 ${shown.length}개` : '조건에 맞는 프로젝트가 없어요. 조건을 하나 풀어 보세요.'
  if (unknown) $('count').textContent += ` · 확인하지 않은 프로젝트 ${unknown}개는 뺐어요`
  $('tree').replaceChildren(...shown.map(repoBranch))
  mark()
}

function mark() {
  for (const row of $('tree').querySelectorAll('.row')) row.classList.toggle('on', row.dataset.id === current)
}

function fileList(title, items) {
  if (!items.length) return null
  return el('div', {}, el('h3', { textContent: title }), el('ul', { className: 'files' }, ...items.map((f) => el('li', {}, link(f, shortName(f))))))
}

function caseBody(n) {
  return [el('p', { textContent: n.summary }),
    n.limit ? el('p', { className: 'limit' }, el('b', { textContent: '한계 ' }), n.limit) : null,
    fileList('파일', out(n.id, 'File')), fileList('이유를 적은 문서', out(n.id, 'Document'))]
}

function yesNo(value) { return value == null ? '확인하지 않음' : value ? '사용' : '사용 안 함' }

const VIEWS = {
  Repo: (n) => [
    el('p', {}, link(n, 'GitHub에서 보기')),
    el('p', { textContent: `에이전트 ${yesNo(n.uses_agent)} · 3D ${yesNo(n.uses_3d)} · 주요 언어 ${n.main_language ?? '확인하지 않음'}` }),
    ...GROUPS.flatMap((type) => {
      const items = out(n.id, type)
      const empty = n.absent.includes(type) ? '없음' : '확인하지 않음'
      if (!items.length && ['Tech', 'Implementation', 'Language', 'Helper'].includes(type)) return []
      return [el('h3', { textContent: KIND[type] }), items.length
        ? el('div', { className: 'tags' }, ...items.map((x) => tag(x, x.kind ? `${x.name} · ${x.kind}` : shortName(x))))
        : el('p', { className: 'muted', textContent: empty })]
    })],
  Implementation: (n) => {
    const feature = out(n.id, 'Feature')[0]
    const others = into(feature.id).filter((x) => x.id !== n.id)
    return [el('p', {}, '프로젝트 ', tag(nodes.get(key('Repo', repoOf(n))))),
      n.first_choice ? el('p', { className: 'first', textContent: '먼저 볼 곳' }) : null, ...caseBody(n),
      others.length ? el('h3', { textContent: '같은 기능을 만든 다른 프로젝트' }) : null,
      others.length ? el('div', { className: 'tags' }, ...others.map((x) => tag(x, repoOf(x) + (x.first_choice ? ' · 먼저 볼 곳' : '')))) : null]
  },
  Feature: (n) => into(n.id).sort((a, b) => Number(b.first_choice === true) - Number(a.first_choice === true)).map((x) =>
    el('div', { className: 'case' }, el('h3', {}, tag(x, repoOf(x)), x.first_choice ? el('span', { className: 'first', textContent: '  먼저 볼 곳' }) : null), ...caseBody(x))),
  File: (n) => [el('p', {}, link(n, 'GitHub에서 열기')), el('h3', { textContent: '이 파일이 나오는 구현 사례' }),
    el('div', { className: 'tags' }, ...into(n.id).map((x) => tag(x, x.name)))],
}
VIEWS.Document = VIEWS.File
const usedBy = (n) => [n.kind ? el('p', { textContent: n.kind }) : null, el('h3', { textContent: '이어진 프로젝트' }),
  el('div', { className: 'tags' }, ...into(n.id).map((x) => tag(x)))]

/** 고른 항목을 보여 준다. 나무의 프로젝트를 눌러 펼친 것이면 좁은 화면에서도 자리를 옮기지 않는다. */
function select(id, fromTree = false) {
  const n = nodes.get(id)
  if (!n) return
  current = id
  const names = (n.aliases ?? []).length ? el('p', { className: 'muted', textContent: `다른 이름: ${n.aliases.join(', ')}` }) : null
  const back = el('button', { className: 'tag back', type: 'button', textContent: '↑ 목록으로', onclick: toList })
  $('detail').replaceChildren(back, el('div', { className: 'kind', textContent: KIND[n.type] }), el('h2', { textContent: shortName(n) }),
    ...[names, ...(VIEWS[n.type] ?? usedBy)(n)].filter(Boolean))
  $('detail').scrollTop = 0
  mark()
  history.replaceState(null, '', `#${encodeURIComponent(id)}`)
  if (matchMedia('(max-width: 860px)').matches && !(fromTree && n.type === 'Repo')) $('detail').scrollIntoView({ block: 'start' })
}

/** 좁은 화면에서 나무의 고른 줄로 돌아간다. 접혀 있거나 걸러졌으면 목록 맨 위로 간다. */
function toList() {
  const row = $('tree').querySelector('.row.on')
  const target = row?.offsetParent ? row : $('count')
  target.scrollIntoView({ block: 'center' })
  row?.focus({ preventScroll: true })
}

let asked = 0
let timer = 0
async function find() {
  const text = $('q').value.trim()
  const turn = ++asked
  if (!text) { $('results').hidden = true; return }
  let items = null
  try {
    const res = await fetch(`/api/search?q=${encodeURIComponent(text)}`)
    if (res.ok) items = await res.json()
  } catch { /* 아래에서 안내한다 */ }
  if (turn !== asked) return
  const say = (message) => [el('li', {}, el('p', { className: 'muted', textContent: message }))]
  const rows = !items ? say('찾지 못했어요. 잠시 뒤 다시 해 주세요.') : !items.length ? say('맞는 것이 없어요. 다른 말로 찾아보세요.')
    : items.map((x) => el('li', {}, el('button', { className: 'row', type: 'button', onclick: () => pick(key(x.type, x.name)) },
      el('span', { textContent: shortName(x) }), el('span', { className: 'kind', textContent: KIND[x.type] }))))
  $('results').replaceChildren(...rows)
  $('results').hidden = false
}
function pick(id) { asked++; $('results').hidden = true; select(id); $('detail').focus({ preventScroll: true }) }

$('q').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(find, 150) })
$('q').addEventListener('keydown', (e) => {
  if (e.key === 'Escape') $('results').hidden = true
  if (e.key === 'Enter') $('results').querySelector('button')?.click()
})
document.addEventListener('click', (e) => { if (!e.target.closest('.search')) $('results').hidden = true })
for (const id of ['f-agent', 'f-3d', 'f-lang']) $(id).addEventListener('change', drawTree)

async function start() {
  try {
    const res = await fetch('/api/graph')
    if (!res.ok) throw new Error('graph')
    const data = await res.json()
    for (const n of data.nodes) nodes.set(key(n.type, n.name), { ...n, id: key(n.type, n.name) })
    edges = data.edges.map((e) => ({ from: key(...e.h), to: key(...e.t), rel: e.r }))
    $('go-check').hidden = data.check !== true
  } catch {
    $('count').textContent = '그래프를 불러오지 못했어요. 새로고침해 주세요.'
    return
  }
  const langs = [...new Set([...nodes.values()].map((n) => n.main_language).filter(Boolean))].sort()
  $('f-lang').append(...langs.map((l) => el('option', { value: l, textContent: l })))
  drawTree()
  let wanted = ''
  try { wanted = decodeURIComponent(location.hash.slice(1)) } catch { /* 깨진 주소는 무시한다 */ }
  if (nodes.has(wanted)) select(wanted)
  else $('detail').replaceChildren(el('h2', { textContent: '어디부터 볼까요?' }),
    el('p', { textContent: '왼쪽에서 프로젝트를 누르면 만든 기능과 파일이 펼쳐져요. 기능으로 찾아도 돼요.' }),
    el('div', { className: 'tags' }, ...[...nodes.values()].filter((n) => n.type === 'Feature').map((n) => tag(n))))
}
start()
