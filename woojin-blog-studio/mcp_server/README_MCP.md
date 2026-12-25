# 우진토탈하우징 사내 표준 MCP 서버 (`woojin-mcp-server`)

Antigravity · Claude Desktop · Cursor · Gemini CLI 등 외부 AI 에이전트가 **우진토탈하우징 통합관리센터(v4.0)**의 최신 데이터를 표준 MCP(`stdio`) 프로토콜로 직접 조회할 수 있는 경량 로컬 서버입니다.

> **절대 안전 원칙:** 제공되는 5개 도구는 모두 **100% 읽기 전용 또는 발행 전 안전 검증 전용**입니다. 실제 네이버 블로그(`woojin0141`)·유튜브(`@인실반`)·인스타그램(`@insil_van`) 게시글을 수정·삭제·발행하거나, 영구 보호 49편 잠금을 해제하는 기능은 일절 포함하지 않습니다.

---

## 제공 도구 5종

| 도구명 | 인자 | 기능 설명 |
|---|---|---|
| `get_company_status` | 없음 | 블로그 W-Index · 49편 보호 수 · 유튜브 W-YT · 인스타 W-IG · 홈페이지 GEO 14/14 상태 · 공식 NAP 요약 |
| `check_content_quality` | `text`, `channel="blog"` (`blog` \| `instagram` \| `youtube`) | 우진 공통 품질 게이트(7대 오타 · 구 동래점 금지어 · 상업어 · 인스타 5태그 · 블로그 유사도 · NAP) 즉시 판정 |
| `get_project_roi_matrix` | `only_missing_youtube=False` | 39건+ 공식 홈페이지 시공 사례 3채널 ROI 매트릭스 조회 (`True` 시 블로그 1위인데 유튜브 쇼츠 미제작 현장 우선 정렬) |
| `list_geo_citation_targets` | 없음 | SQLite `geo_ai_citations` AI 검색(퍼플렉시티·ChatGPT·제미나이·클로드·네이버 AI) 10대 핵심 질의 노출 추적 보드 조회 |
| `export_notebooklm_digest` | 없음 | 💼 우진토탈하우징 Gemini Notebook 최신화용 통합 Markdown 문서 즉시 생성 |

---

## 10초 등록 방법 (Antigravity / Claude Desktop / Cursor)

아래 JSON 블록을 사용 중인 AI 클라이언트의 MCP 설정 파일에 복사해 붙여넣기만 하면 즉시 연결됩니다.

### 1) Antigravity (`~/.gemini/antigravity/mcp_config.json`)
```json
{
  "mcpServers": {
    "woojin-mcp-server": {
      "command": "C:\\Users\\wooji\\.gemini\\antigravity\\scratch\\woojin-total-housing\\woojin-blog-studio\\.venv\\Scripts\\python.exe",
      "args": [
        "-m",
        "mcp_server.woojin_mcp"
      ],
      "cwd": "C:\\Users\\wooji\\.gemini\\antigravity\\scratch\\woojin-total-housing\\woojin-blog-studio",
      "env": {
        "PYTHONUTF8": "1"
      }
    }
  }
}
```

### 2) Claude Desktop (`%APPDATA%\Claude\claude_desktop_config.json`) / Cursor (`.cursor/mcp.json`)
```json
{
  "mcpServers": {
    "woojin-mcp-server": {
      "command": "C:\\Users\\wooji\\.gemini\\antigravity\\scratch\\woojin-total-housing\\woojin-blog-studio\\.venv\\Scripts\\python.exe",
      "args": [
        "C:\\Users\\wooji\\.gemini\\antigravity\\scratch\\woojin-total-housing\\woojin-blog-studio\\mcp_server\\woojin_mcp.py"
      ],
      "env": {
        "PYTHONUTF8": "1"
      }
    }
  }
}
```

---

## 동작 확인 (터미널 1줄 테스트)

```powershell
cd "C:\Users\wooji\.gemini\antigravity\scratch\woojin-total-housing\woojin-blog-studio"
.\.venv\Scripts\python.exe -c "from mcp_server.woojin_mcp import get_company_status; print(get_company_status()['naverBlog'])"
```
