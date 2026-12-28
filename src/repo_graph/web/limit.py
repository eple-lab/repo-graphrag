"""큰 요청을 앱이 읽기 전에 끊는다. 다 받은 뒤에 거절하면 그동안 메모리를 쓰기 때문이다.

하는 일
1. 알려 준 길이가 상한을 넘거나 숫자가 아니면 본문을 받지 않고 413으로 답한다.
2. 길이를 알려 주지 않거나 속인 요청은 받으면서 세고, 상한을 넘는 순간 끊는다.
3. 결과 확인 화면(/check)은 로컬에서만 쓰고 자체 제한이 있어 건드리지 않는다.

근거: docs/05-check-questions.md 보안 시험

이력
2026-12-29  eple  처음 작성
"""

from __future__ import annotations

from starlette.responses import JSONResponse

MAX_BODY = 10_000  # 질문 300자와 키 200자는 가장 길어도 5KB를 넘지 않는다


class BodyLimit:
    def __init__(self, app, limit: int = MAX_BODY) -> None:
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope["path"] == "/check" or scope["path"].startswith("/check/"):
            return await self.app(scope, receive, send)
        for name, value in scope["headers"]:
            if name == b"content-length" and not (value.isdigit() and len(value) < 10 and int(value) <= self.limit):
                return await self._refuse(scope, receive, send)
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] != "http.request":
                return None  # 다 보내기 전에 끊은 방문자
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > self.limit:
                return await self._refuse(scope, receive, send)
        given = False

        async def replay():
            nonlocal given
            if given:
                return await receive()
            given = True
            return {"type": "http.request", "body": body, "more_body": False}

        await self.app(scope, replay, send)

    async def _refuse(self, scope, receive, send) -> None:
        # 남은 본문을 계속 받지 않도록 연결도 닫는다
        response = JSONResponse({"message": "보낸 내용이 너무 커요. 질문은 300자까지 쓸 수 있어요."}, 413,
                                headers={"Cache-Control": "no-store", "Connection": "close"})
        await response(scope, receive, send)
