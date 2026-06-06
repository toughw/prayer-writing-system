import os
import re
import json
import httpx
from anthropic import AsyncAnthropic

client = AsyncAnthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

NAVER_CLIENT_ID     = os.environ.get("NAVER_CLIENT_ID", "")
NAVER_CLIENT_SECRET = os.environ.get("NAVER_CLIENT_SECRET", "")


async def search_keyword(keyword: str) -> dict:
    """Search Bible verses + encyclopedia/reference content for a keyword."""
    bible_task   = _search_bible_verses(keyword)
    ref_task     = _search_references(keyword)
    bible, refs  = await asyncio.gather(bible_task, ref_task)
    return {"bible_verses": bible, "references": refs}


async def _search_bible_verses(keyword: str) -> list:
    prompt = f"""한국 기독교 성경(개역개정)에서 '{keyword}'와 직접 관련된 구절 5개를 찾아주세요.
반드시 실제 존재하는 구절만 인용하고, 정확한 본문을 사용하세요.

다음 JSON 배열 형식으로만 응답하세요:
[
  {{
    "reference": "성경책 장:절 (예: 요한복음 3:16)",
    "text": "개역개정 구절 원문",
    "relevance": "이 구절과 키워드의 연관성 설명 (1~2문장)"
  }}
]"""

    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1500,
        messages=[{"role": "user", "content": prompt}]
    )

    try:
        raw = response.content[0].text.strip()
        m = re.search(r'\[.*\]', raw, re.DOTALL)
        if m:
            return json.loads(m.group())
    except Exception:
        pass
    return []


async def _search_references(keyword: str) -> list:
    """Try Naver API first; fall back to Claude theological context."""
    if NAVER_CLIENT_ID and NAVER_CLIENT_SECRET:
        results = await _naver_search(keyword)
        if results:
            return results
    return await _claude_context(keyword)


async def _naver_search(keyword: str) -> list:
    headers = {
        "X-Naver-Client-Id":     NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET,
    }
    results = []
    async with httpx.AsyncClient(timeout=10) as http:
        # Encyclopedia
        try:
            r = await http.get(
                "https://openapi.naver.com/v1/search/encyc.json",
                params={"query": keyword, "display": 3},
                headers=headers,
            )
            if r.status_code == 200:
                for item in r.json().get("items", []):
                    results.append({
                        "title":       re.sub(r'<.*?>', '', item["title"]),
                        "description": re.sub(r'<.*?>', '', item["description"]),
                        "link":        item.get("link", ""),
                        "source":      "네이버 백과사전",
                    })
        except Exception:
            pass

        # Academic search
        try:
            r = await http.get(
                "https://openapi.naver.com/v1/search/academic.json",
                params={"query": f"기독교 {keyword}", "display": 3},
                headers=headers,
            )
            if r.status_code == 200:
                for item in r.json().get("items", []):
                    results.append({
                        "title":       re.sub(r'<.*?>', '', item.get("title", "")),
                        "description": re.sub(r'<.*?>', '', item.get("description", "")),
                        "link":        item.get("link", ""),
                        "source":      "학술자료",
                    })
        except Exception:
            pass

    return results


async def _claude_context(keyword: str) -> list:
    prompt = f"""기독교 신학 및 성경신학 관점에서 '{keyword}'에 대한 검증된 설명을 제공하세요.
웨스트민스터 신앙고백, 바르트 신학, 칼빈주의 등 공인된 신학적 자료를 근거로 설명하세요.

다음 JSON 배열 형식으로만 응답하세요 (3개 항목):
[
  {{
    "title": "항목 제목",
    "description": "신학적 설명 (3~4문장, 검증된 내용 기반)",
    "link": "",
    "source": "신학 참고자료 출처 명시"
  }}
]"""

    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1200,
        messages=[{"role": "user", "content": prompt}]
    )

    try:
        raw = response.content[0].text.strip()
        m = re.search(r'\[.*\]', raw, re.DOTALL)
        if m:
            return json.loads(m.group())
    except Exception:
        pass
    return []


# asyncio must be imported for gather
import asyncio
