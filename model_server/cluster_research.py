"""Optional MCP search and source readback for public upstream documentation."""

from ipaddress import ip_address
import re
from urllib.parse import urlsplit


EXA = "https://mcp.exa.ai/mcp?tools=web_search_exa,web_fetch_exa"


def upstream_readme(urls, repo, file_path):
    prefix = f"/{repo}/blob/".lower()
    for candidate in urls:
        url = urlsplit(candidate)
        if url.scheme == "https" and url.netloc.lower() == "github.com" and url.path.lower().startswith(prefix):
            ref, separator, path = url.path[len(prefix):].partition("/")
            if ref and separator and path == file_path:
                return url._replace(query="", fragment="").geturl()
    return None


def public_page(url):
    server = urlsplit(url)
    host = (server.hostname or "").rstrip(".")
    try:
        ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("Use a public domain name.")
    if (server.scheme != "https" or server.username or server.password or server.port not in {None, 443}
            or "." not in host or not any(c.isalpha() for c in host)
            or host.endswith((".local", ".internal", ".localhost", ".test", ".home", ".lan"))):
        raise ValueError("Use a public HTTPS URL.")
    return url


async def exa(name, args):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    async with streamable_http_client(EXA) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            result = await session.call_tool(name, args)
    if result.is_error:
        raise RuntimeError("The public search provider did not complete this request.")
    text = "\n".join(part.text for part in result.content if hasattr(part, "text"))
    urls = sorted(set(re.findall(r"https://[^\s<>\])\"']+", text)))[:12]
    return {"text": text[:6800], "sources": urls}


def register(server):
    from mcp.types import ToolAnnotations

    read_only = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)

    @server.tool(annotations=read_only)
    async def search_public_web(query: str) -> dict:
        """Find public sources using a short public query."""
        if not 3 <= len(query.strip()) <= 250:
            raise ValueError("Use a short public search query.")
        return await exa("web_search_exa", {"query": query.strip(), "numResults": 3})

    @server.tool(annotations=read_only)
    async def read_public_page(url: str) -> dict:
        """Read a public HTTPS source before citing it."""
        return await exa("web_fetch_exa", {"urls": [public_page(url)]})

    @server.tool(annotations=read_only)
    async def research_upstream_readme(repo: str, file_path: str, query: str) -> dict:
        """Search GitHub and read a named public upstream README in one operation."""
        names = repo.split("/") + file_path.split("/")
        if (len(repo.split("/")) != 2
                or any(not re.fullmatch(r"[A-Za-z0-9_.-]+", part) or part in {".", ".."} for part in names)
                or names[-1].lower() != "readme.md" or not 3 <= len(query.strip()) <= 180):
            raise ValueError("Specify the GitHub owner/repository, a README.md path and a short public query.")
        result = await exa("web_search_exa", {"query": f"site:github.com/{repo} {file_path} {query.strip()}",
                                             "numResults": 4})
        url = upstream_readme(result["sources"], repo, file_path)
        if url is None:
            return {"source": None, "message": "The search did not return the requested upstream README."}
        result = await exa("web_fetch_exa", {"urls": [url]})
        if url not in result["sources"] or not result["text"].strip():
            raise RuntimeError("The search provider did not confirm readable content from that source.")
        return {"source": url, "content": result["text"][:2600]}
