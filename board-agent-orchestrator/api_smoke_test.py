import asyncio
import os
from agents import Agent, Runner


agent = Agent(
    name="API 연결 확인",
    instructions="사용자의 질문에 한 문장으로 답한다.",
)


async def main():
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY 환경 변수가 설정되지 않았습니다.")

    print("OPENAI_API_KEY 설정됨. API를 호출합니다.")

    result = await Runner.run(
        agent,
        "API 연결 테스트입니다. 짧게 답해주세요.",
    )
    print("API 응답:", result.final_output)


if __name__ == "__main__":
    asyncio.run(main())