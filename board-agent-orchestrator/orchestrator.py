MAX_ATTEMPTS = 3


def fake_coder(task, feedback, attempt):
    print(f"[{attempt}/{MAX_ATTEMPTS}] 구현 에이전트 실행")
    if feedback:
        print(f"  전달받은 테스트 실패 내용: {feedback}")
    else:
        print(f"  요청: {task}")
    return "가짜 구현 결과"


def fake_tester(attempt):
    print(f"[{attempt}/{MAX_ATTEMPTS}] 테스트 에이전트 실행")

    if attempt == 1:
        return {
            "status": "FAIL",
            "findings": "검색 결과가 없을 때 안내 문구가 필요함",
        }

    return {
        "status": "PASS",
        "findings": "",
    }


def main():
    task = "게시판에 작성자 검색 기능 추가"
    feedback = ""

    for attempt in range(1, MAX_ATTEMPTS + 1):
        fake_coder(task, feedback, attempt)
        result = fake_tester(attempt)
        print(f"  테스트 결과: {result['status']}")

        if result["status"] == "PASS":
            print(f"성공: {attempt}회차에 완료")
            return

        feedback = result["findings"]

    print("실패: 최대 시도 횟수에 도달")


if __name__ == "__main__":
    main()