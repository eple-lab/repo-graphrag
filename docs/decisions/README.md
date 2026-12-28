# 결정 기록

상태: **확정**은 eple이 정한 것, **확인 대기**는 Claude 제안이며 아직 정해지지 않은 것.

| D | 제목 | 상태 |
| --- | --- | --- |
| [0001](0001-start-small.md) | 저장소를 적게 골라 끝까지 만든 뒤 늘린다 | 확정 |
| [0002](0002-public-repos-only.md) | eple-lab의 공개 저장소만 다룬다 | 확정 (fork 제외는 확인 대기) |
| [0003](0003-decision-as-node.md) | 결정을 노드로 꺼내고 언어 노드를 뺀다 | 대체됨 → D-0007 (확정된 적 없음) |
| [0004](0004-project-structure.md) | 실행 파일은 맨 위에 얇게, 로직은 역할별로 나눈다 | 확정 |
| [0005](0005-code-first-extraction.md) | 관계는 LLM 없이 뽑고 도구는 tools/에 둔다 | 확정 |
| [0006](0006-deploy-demo.md) | 데모를 인터넷에 배포한다 | 확정 (Render, 새 질문은 방문자 키로) |
| [0007](0007-portfolio-schema.md) | 메인 그래프는 모든 저장소에 공통인 기술·아키텍처로 만든다 | 확정 |
| [0008](0008-llm-providers.md) | LLM은 Gemini, Claude, OpenCode를 API 키로 바꿔 쓰고 최소로 부른다 | 확정 (기본값은 확인 대기) |
| [0009](0009-more-nodes-and-aliases.md) | 도메인·서비스·평가지표·배포·DB 노드와 별칭을 더하고 부정 질문을 받는다 | 확정 |
| [0010](0010-implementation-layer.md) | 구현 사례를 상세 층으로 더해 기능에서 파일과 이유까지 잇는다 | 확정 |
| [0011](0011-two-screens.md) | 둘러보기는 HTML, 결과 확인은 Gradio로 나누고 한 서버에 담는다 | 확정 |
