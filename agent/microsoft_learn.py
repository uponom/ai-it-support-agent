"""Look up user-submitted Microsoft sign-in errors over MCP."""
import asyncio
import json
import re

ENDPOINT = "https://learn.microsoft.com/api/mcp"
SEARCH_TOOL = "microsoft_docs_search"
AADSTS_CODE = re.compile(r"\bAADSTS[0-9]{5,8}\b", re.IGNORECASE)
MAX_LOOKUP_LENGTH = 1200
REPLY_LABEL = re.compile(
    r"^(?:(?:the\s+)?(?:error\s+)?code\s+(?:is|was)(?:\s*[:=]\s*|\s+)"
    r"|(?:(?:the\s+)?(?:error\s+)?code|код(?:\s+ошибки)?)\s*[:=]\s*)",
    re.IGNORECASE,
)


class LearnUnavailable(Exception):
    """Microsoft Learn did not complete the lookup."""


async def search(code: str):
    import httpx
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared.exceptions import McpError

    try:
        async with asyncio.timeout(12):
            async with httpx.AsyncClient(timeout=5, trust_env=False) as http:
                async with streamable_http_client(ENDPOINT, http_client=http) as (read, write, _):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        tools = await session.list_tools()
                        if not any(tool.name == SEARCH_TOOL for tool in tools.tools):
                            raise LearnUnavailable
                        result = await session.call_tool(
                            SEARCH_TOOL, {"query": f"Microsoft Entra sign-in error {code} Conditional Access"},
                        )
                        if result.isError:
                            raise LearnUnavailable
                        return result
    except (TimeoutError, httpx.HTTPError, McpError, ExceptionGroup) as error:
        raise LearnUnavailable from error


def excerpts(code: str, result) -> list[dict]:
    # Learn can return structured results or JSON in text blocks.
    documents = [result.structuredContent] if result.structuredContent else []
    for block in result.content[:12] if not documents else ():
        if block.type == "text" and len(block.text) <= 128_000:
            try:
                documents.append(json.loads(block.text))
            except (ValueError, RecursionError):
                continue

    # Also match the text after a conversational label. Learn may list an AADSTS code by its digits.
    unlabeled = REPLY_LABEL.sub("", code, count=1).strip()
    terms = [r"\s+".join(re.escape(word) for word in code.split())]
    if unlabeled and unlabeled != code:
        terms.append(r"\s+".join(re.escape(word) for word in unlabeled.split()))
    if AADSTS_CODE.fullmatch(unlabeled):
        terms.append(re.escape(unlabeled[6:]))
    exact_text = re.compile(rf"(?<!\w)(?:{'|'.join(terms)})(?!\w)", re.IGNORECASE)
    references = {}
    for document in documents:
        entries = document.get("results", [document]) if isinstance(document, dict) else document
        if not isinstance(entries, list):
            continue
        for entry in entries[:12]:
            if not isinstance(entry, dict):
                continue
            title, url, content = (entry.get(key) for key in ("title", "contentUrl", "content"))
            if not all(isinstance(value, str) for value in (title, url, content)):
                continue
            if not re.fullmatch(r"https://learn\.microsoft\.com/[^\s\x00-\x1f\x7f-\x9f]{1,500}", url):
                continue
            match = exact_text.search(content)
            if match and url not in references:
                start = max(0, match.start() - 150)
                references[url] = {"title": title[:160], "url": url, "excerpt": content[start:start + 800]}
                if len(references) == 2:
                    return list(references.values())
    return list(references.values())


def lookup_error(code: str) -> list[dict]:
    if not code.strip() or len(code) > MAX_LOOKUP_LENGTH:
        raise ValueError("Enter nonblank error text within the lookup length limit.")
    return excerpts(code, asyncio.run(search(code)))
