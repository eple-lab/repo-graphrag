/**
 * 질문하기 화면. 방문자의 키로 새 질문을 보내고, 답과 근거를 보여 준다.
 *
 * 하는 일
 * 1. 키는 입력 칸에만 둔다. 브라우저에 저장하지 않고, 주소에 넣지 않는다.
 * 2. 답을 기다리는 동안 다시 보내지 못하게 막는다.
 * 3. 준비된 질문은 저장된 답을 키 없이 보여 준다. 같은 질문을 직접 적어도 키가 없으면 저장된 답을 준다.
 * 4. 답 아래에 조회한 사실과 원문 링크, 이어진 길, 확인하지 못한 것을 함께 보여 준다.
 *
 * 근거: docs/decisions/0006-deploy-demo.md
 *
 * 이력
 * 2026-12-28  eple  처음 작성
 * 2026-12-28  eple  모델 고르기 추가
 * 2026-12-28  eple  언어와 보조 도구 관계 이름 추가
 * 2026-12-28  eple  그래프 화면에서 #ask로 오면 질문하기를 연다
 * 2026-12-28  eple  문서 관계 이름 추가
 * 2026-12-29  eple  AI 모델 관계와 정확한 이름 추가
 * 2026-12-29  eple  준비된 질문 추가, 새 질문은 제목을 눌러 펼침
 */
const RELATION = { USES_TECH: '쓰는 기술', HAS_ARCHITECTURE: '아키텍처', IN_DOMAIN: '도메인', INTEGRATES_WITH: '외부 서비스', MEASURED_BY: '평가지표',
  DEPLOYED_ON: '배포', USES_DATABASE: 'DB', HAS_IMPLEMENTATION: '구현 사례', IMPLEMENTS: '기능', LOCATED_IN: '파일', EXPLAINED_BY: '이유 문서',
  USES_LANGUAGE: '언어', USES_HELPER: '보조 도구', HAS_DOC: '있는 문서', USES_MODEL: '쓰는 AI 모델', uses_agent: '에이전트', uses_3d: '3D', main_language: '주요 언어' }
const NOTE = { link: '질문에 나온 이름을 그래프에서 찾지 못했어요. 둘러보기에서 이름을 확인해 보세요.',
  retrieve: '조건에 맞는 사실이 그래프에 없어요.', declined: '찾은 사실이 질문에 답하기에는 모자라요.', answer: '모델의 답에 근거 없는 내용이 있어, 조회한 결과를 그대로 보여 드려요.' }

function show(name) {
  for (const id of ['browse', 'ask']) {
    $(id).hidden = id !== name
    $(`go-${id}`).toggleAttribute('aria-current', id === name)
  }
}
$('go-browse').onclick = () => show('browse')
if (location.hash === '#ask') show('ask')
$('go-ask').onclick = () => { show('ask'); $('new-question').querySelector('summary').focus({ preventScroll: true }) }
// 찾기에서 고르면 둘러보기로 돌아가야 결과가 보인다
$('results').addEventListener('click', () => show('browse'), true)

function factTable(title, facts) {
  if (!facts.length) return []
  const value = (t) => (t === true ? '사용' : t === false ? '사용 안 함' : String(t))
  const rows = facts.map((f) => el('tr', {}, el('td', { textContent: f.h }), el('td', { textContent: RELATION[f.r] ?? f.r }),
    el('td', { textContent: value(f.t) + (f.exact?.length ? ` (${f.exact.join(', ')})` : '') }), el('td', {}, f.url ? link({ url: f.url }, f.path) : f.path ?? '확인한 값')))
  const head = el('tr', {}, ...['프로젝트', '관계', '값', '출처'].map((t) => el('th', { textContent: t })))
  return [el('h3', { textContent: title }), el('table', { className: 'facts' }, el('thead', {}, head), el('tbody', {}, ...rows))]
}

function draw(question, data) {
  const extra = []
  if (NOTE[data.failure_stage]) extra.push(el('p', { className: 'limit', textContent: NOTE[data.failure_stage] }))
  if (data.unsupported.length) extra.push(el('p', { className: 'limit', textContent: `그래프로 확인하지 못한 조건: ${data.unsupported.join(', ')}` }))
  if (data.unknown.length) extra.push(el('p', { className: 'limit', textContent: `확인하지 않은 프로젝트: ${data.unknown.join(', ')}` }))
  const paths = data.paths.length ? [el('h3', { textContent: '이어진 길' }), el('ul', {}, ...data.paths.map((p) => el('li', { textContent: p.join(' → ') })))] : []
  const foot = data.saved
    ? `${data.saved}에 ${data.model}로 저장한 답이에요. 지금 모델을 부르지 않았어요.${data.stale ? ' 그 뒤에 그래프나 지시문이 바뀌어, 새로 물으면 답이 다를 수 있어요.' : ''}`
    : `모델 호출 ${data.calls}번 · 토큰 ${data.tokens.input + data.tokens.output}개`
  $('answer').replaceChildren(el('div', { className: 'kind', textContent: question }), el('p', { className: 'answer-text', textContent: data.answer }),
    ...extra, ...paths, ...factTable('조회한 사실', data.facts), ...factTable('조건에 맞지 않아 뺀 것', data.rejected),
    el('p', { className: 'muted', textContent: foot }))
  $('answer').hidden = false
  $('answer').focus({ preventScroll: true })
  if (matchMedia('(max-width: 860px)').matches) $('answer').scrollIntoView({ block: 'start' })
}

const READY_ROWS = 6
let ready = []
let turn = 0 // 늦게 온 옛 답이 새 답을 덮지 않게 한다
const plainText = (s) => s.toLowerCase().replace(/[\s?.!]+/g, '')

function press(id) {
  for (const b of $('ready-list').querySelectorAll('button[data-id]')) b.setAttribute('aria-pressed', String(b.dataset.id === id))
}

async function openReady(item) {
  const mine = ++turn
  press(item.id)
  $('ask-status').textContent = ''
  try {
    const res = await fetch(`/api/ready/${encodeURIComponent(item.id)}`)
    const data = await res.json()
    if (mine !== turn) return
    if (!res.ok) throw new Error(data.message)
    draw(data.question, data)
  } catch {
    if (mine !== turn) return
    press('')
    $('answer').replaceChildren(el('p', { textContent: '저장된 답을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.' }))
    $('answer').hidden = false
  }
}

async function loadReady() {
  try {
    const res = await fetch('/api/ready')
    if (!res.ok) throw new Error('ready')
    ready = (await res.json()).items ?? []
  } catch { /* 준비된 질문이 없어도 새 질문은 할 수 있다 */ }
  if (!ready.length) { $('new-question').open = true; return }
  const button = (item) => {
    const b = el('button', { type: 'button', textContent: item.question, onclick: () => openReady(item) })
    b.dataset.id = item.id
    b.setAttribute('aria-pressed', 'false')
    return b
  }
  const rest = ready.slice(READY_ROWS).map(button)
  const more = el('button', { className: 'more', type: 'button', textContent: `＋ ${rest.length}개 더 보기`, onclick: () => { more.replaceWith(...rest); rest[0].focus() } })
  $('ready-list').replaceChildren(...ready.slice(0, READY_ROWS).map(button), ...(rest.length ? [more] : []))
  $('ready').hidden = false
}
loadReady()

// 다른 회사에 키를 잘못 보내지 않게, 모델을 바꾸면 적어 둔 키를 지운다
$('provider').addEventListener('change', () => {
  $('key').value = ''
  $('key-label').textContent = `${$('provider').value === 'openai' ? 'OpenAI' : 'Gemini'} API 키`
})

$('ask-form').addEventListener('submit', async (e) => {
  e.preventDefault()
  if ($('send').disabled) return
  const question = $('question').value.trim()
  const visitorKey = $('key').value.trim()
  if (!question) { $('ask-status').textContent = '질문을 적어 주세요.'; $('question').focus(); return }
  const same = ready.find((x) => plainText(x.question) === plainText(question))
  if (!visitorKey && same) { openReady(same); return }
  if (!visitorKey) { $('ask-status').textContent = '새 질문에는 본인의 API 키가 필요해요.'; $('key').focus(); return }
  const mine = ++turn
  press('')
  $('send').disabled = true
  $('answer').hidden = true
  $('ask-status').textContent = '그래프에서 찾는 중이에요…'
  try {
    const res = await fetch('/api/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question, key: visitorKey, provider: $('provider').value }) })
    const data = await res.json()
    if (mine !== turn) { $('ask-status').textContent = '다른 질문을 열어, 이 답은 보여 드리지 않았어요.'; return }
    if (res.ok) { draw(question, data); $('ask-status').textContent = '' } else $('ask-status').textContent = data.message
  } catch {
    $('ask-status').textContent = '서버에 닿지 못했어요. 잠시 뒤 다시 해 주세요.'
  } finally {
    $('send').disabled = false
  }
})
