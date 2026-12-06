# 저장소 작업 안내

## 프로젝트 구조

이 저장소에는 서로 독립적인 여러 로컬 프로젝트가 있습니다. `simple-board-dev/`는 Python 게시판이며 화면은 `static/index.html`, 게시글은 `data/posts.json`에 있습니다. `schedule-agent/`는 Python 일정 관리 프로그램이며 화면은 `static/index.html`, 일정은 `data/schedules.json`에 저장됩니다. `board-agent-orchestrator/`에는 OpenAI Agents SDK 오케스트레이터, 역할별 프롬프트, 제한된 도구와 테스트가 있습니다. 저장소 루트의 HTML 파일은 독립 실행 화면입니다. 변경은 해당 프로젝트 범위로 제한하고, 하위 폴더에 더 구체적인 `AGENTS.md` 또는 `SKILL.md`가 있으면 함께 따르세요.

## 실행 및 개발 명령

저장소 전체에 공통 빌드 시스템이나 npm 테스트 명령은 없습니다. 각 Python 프로그램을 해당 폴더에서 실행합니다.

```powershell
cd simple-board-dev; python app.py       # http://127.0.0.1:8001
cd schedule-agent; python app.py         # http://127.0.0.1:8000
```

오케스트레이터는 가상환경을 활성화한 뒤 작업 프롬프트를 지정해 실행합니다.

```powershell
cd board-agent-orchestrator
.\.venv\Scripts\Activate.ps1
python orchestrator.py --task prompts\add-author-search.md
```

고정 통합 테스트는 해당 폴더에서 `python tests\test_board.py`로 실행합니다. 테스트는 임시 게시판 복사본을 사용해야 하며 실제 게시글 데이터 파일을 테스트 대상으로 삼지 마세요.

## 코딩 스타일과 이름 규칙

로컬 Python 앱은 특별한 이유가 없으면 Python 기본 기능을 사용합니다. Python은 공백 4칸 들여쓰기와 `snake_case`를 사용하고, 프롬프트 파일은 설명적인 kebab-case 이름을 사용합니다. HTML, CSS, JavaScript는 각 프로젝트의 `static/` 화면에 두고, 읽기 쉬운 들여쓰기와 접근성 있는 레이블을 유지합니다. 필요하지 않은 생성 파일이나 패키지는 추가하지 마세요.

## 테스트 지침

Python 테스트 파일 이름은 `test_*.py` 형식을 사용합니다. 화면을 바꾸면 관련 자동 테스트와 브라우저 동작을 확인하고, 저장 기능은 임시 데이터로 저장과 재조회를 확인합니다. 테스트 중 `simple-board-dev/data/posts.json`과 `schedule-agent/data/schedules.json`을 변경하지 마세요.

## 커밋과 풀 리퀘스트

기존 커밋 메시지는 짧고 일반적인 설명이며 엄격한 접두어 규칙은 없습니다. `Add author search`처럼 동작을 설명하는 명령형 문구를 사용하세요. 풀 리퀘스트에는 변경한 프로젝트와 동작, 실행한 테스트와 결과를 적고 화면 변경에는 스크린샷을 첨부하세요. 로컬 데이터, API 키, 로그, 가상환경은 커밋하지 말고 `OPENAI_API_KEY`는 환경 변수로 관리하세요.
