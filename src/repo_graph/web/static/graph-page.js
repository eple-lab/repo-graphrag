/**
 * /graph 화면의 머리 부분. 지금 보는 판을 표시하고, 상세 화면에서는 다른 프로젝트로 옮겨 가게 한다.
 * 그림은 graph.js가 그린다.
 *
 * 이력
 * 2026-12-28  eple  처음 작성
 */
document.addEventListener('graph-data', ({ detail: data }) => {
  const $ = (id) => document.getElementById(id)
  $('title').textContent = data.title
  $('go-check').hidden = data.check !== true
  if (!data.repo) return
  $('others').hidden = false
  $('other').replaceChildren(...data.projects.map((name) => Object.assign(document.createElement('option'),
    { value: name, textContent: name, selected: name === data.repo })))
})
{
  const name = location.pathname.replace(/\/+$/, '').split('/')[2]
  if (!name || name === 'v0') document.getElementById(name ? 'v0' : 'v1').setAttribute('aria-current', 'page')
  else document.getElementById('v1').textContent = '← 전체 그래프 (v1)'
  const other = document.getElementById('other')
  other.addEventListener('change', () => location.assign(`/graph/${encodeURIComponent(other.value)}`))
}
