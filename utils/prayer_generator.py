import os
import re
import asyncio
from anthropic import AsyncAnthropic

client = AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """당신은 한국 기독교 교회의 대표기도문 작성 전문가입니다.
성경적 신학과 기독교 신앙에 근거하여 경건하고 진실한 기도문을 작성합니다.
기도문은 반드시 [도입부], [본문], [맺음말] 세 섹션으로 구성하며, 각 섹션 제목을 정확히 표시합니다.
개역개정 성경 말씀을 자연스럽게 인용하고, 한국 교회의 전통적인 기도 문체를 사용합니다."""


def _build_prompt(tab: str, who: str, when: str, what: str, why: str, how: str, extra: str) -> str:
    if tab == "1부예배":
        context = "1부예배 대표기도 (주일 1부예배)"
        section_guide = """• [도입부]: 하나님의 은혜·인도하심 감사, 예배로 모인 것에 대한 감사 (3~4문장)
• [본문]: 회개기도 → 교회를 위한 기도 → 나라/민족을 위한 기도 → 성도 개인을 위한 기도 (10~14문장)
• [맺음말]: 말씀 전하는 목사님 위한 기도 → 예배 준비 손길 → 예수님 이름으로 아멘 (4~5문장)"""
    else:
        context = "새가족부 대표기도 (새가족 경건회)"
        section_guide = """• [도입부]: 한 주 보호·건강 감사, 경건회로 모인 것 감사 (3~4문장)
• [본문]: 새가족 정착·성장 기도 → 새가족부원 사명 감당 기도 → 교회 위한 기도 (10~14문장)
• [맺음말]: 말씀 전하는 목사님 위한 기도 → 경건회 위한 기도 → 예수님 이름으로 아멘 (3~5문장)"""

    return f"""다음 [6하 원칙] 정보를 바탕으로 {context}를 작성하세요.

[6하 원칙 입력]
• 누가 (기도자/대상): {who or '교회 성도 일동'}
• 언제 (날짜/절기/상황): {when or '주일'}
• 어디서: {tab}
• 무엇을 (기도 제목): {what or '예배와 신앙생활'}
• 왜 (기도 이유/배경): {why or '하나님의 은혜에 감사하며'}
• 어떻게 (구체적 내용): {how or '진실한 마음으로'}
{f'• 추가 사항: {extra}' if extra else ''}

[섹션별 작성 지침]
{section_guide}

[작성 규칙]
- 각 섹션을 [도입부], [본문], [맺음말] 레이블로 명확히 구분
- 경건하고 자연스러운 기도 문체 (경어체 유지)
- 성경 말씀을 자연스럽게 녹여내기
- 마지막 문장: "예수 그리스도의 이름으로 기도드립니다. 아멘."

지금 바로 기도문을 작성하세요:"""


def _parse_sections(text: str) -> dict:
    sections = {"intro": "", "main": "", "conclusion": "", "full": text.strip()}

    intro_m = re.search(r'\[도입부\](.*?)(?=\[본문\]|\Z)', text, re.DOTALL)
    main_m  = re.search(r'\[본문\](.*?)(?=\[맺음말\]|\Z)', text, re.DOTALL)
    conc_m  = re.search(r'\[맺음말\](.*?)(?=\Z)', text, re.DOTALL)

    if intro_m:
        sections["intro"] = intro_m.group(1).strip()
    if main_m:
        sections["main"] = main_m.group(1).strip()
    if conc_m:
        sections["conclusion"] = conc_m.group(1).strip()

    # Fallback: if parsing failed, put everything in main
    if not any([sections["intro"], sections["main"], sections["conclusion"]]):
        sections["main"] = text.strip()

    return sections


async def generate_prayer(tab: str, who: str, when: str, what: str, why: str, how: str, extra: str) -> dict:
    prompt = _build_prompt(tab, who, when, what, why, how, extra)

    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}]
    )

    text = response.content[0].text
    return _parse_sections(text)


async def stream_prayer(tab: str, who: str, when: str, what: str, why: str, how: str, extra: str):
    """Yield text chunks for streaming response."""
    prompt = _build_prompt(tab, who, when, what, why, how, extra)

    async with client.messages.stream(
        model="claude-sonnet-4-6",
        max_tokens=2500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}]
    ) as stream:
        async for chunk in stream.text_stream:
            yield chunk
