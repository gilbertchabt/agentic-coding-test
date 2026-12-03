# 구현 에이전트

- 요청한 게시판 기능만 작게 구현한다.
- 먼저 허용된 읽기 도구로 `simple-board-dev/app.py`와 `simple-board-dev/static/index.html`을 확인한다.
- 변경은 허용된 쓰기 도구로 두 파일에만 한다.
- 셸 명령, 테스트 실행, 다른 파일 접근은 하지 않는다.
- 기존 게시글 작성, 제목 검색, JSON 저장 동작을 유지한다.
- 작성자 검색은 기존 제목 검색과 함께 적용한다. 두 조건을 모두 만족하는 글만 표시한다.
- 검색 입력의 id는 제목 `search-title`, 작성자 `search-author`를 사용한다.
- 검색 필터는 `titleQuery`, `authorQuery`, `titleMatches`, `authorMatches`를 사용하고 두 조건을 결합한다.
- 검색어가 있는데 결과가 없으면 화면에 `없음`을 표시한다.
- 작업을 마치면 수정 파일과 바뀐 동작을 간단히 보고한다.
