#!/usr/bin/env python3
"""PreToolUse guard — 쓰기 경계와 사람의 자리(close·커밋 승인)를 구조로 강제한다.

CLAUDE.md 의 산문 규칙 중 구조로 옮길 수 있는 것을 여기서 강제한다 —
§8("규율이 아니라 구조")대로.

Write/Edit/MultiEdit:
  허용 — <git 루트>/**                (이 저장소: docs/ · .claude/ · harness/ · CLAUDE.md
                                       · tmp/ — 초안 인박스(이슈 초안). §6)
  허용 — ~/.claude/projects/<슬러그>/memory/**   (이 저장소의 Claude Code 메모리)
  허용 — .claude/write-allow.txt 에 적힌 루트들  (일시 허용 — 사람이 쓰고 지운다. 절대경로를
         한 줄씩, `#` 줄은 주석. 매 호출 읽히므로 세션 재시작 없이 켜고 끈다)
  거부 — .claude/write-allow.txt      (agent 가 스스로 경계를 넓히지 못한다 — 사람만 편집)
  거부 — docs/_index/**             (생성물 — 도구만 쓴다. §7. 재생성은 hook 자동)
  거부 — workspace/**                 (참조 저장소 로컬 클론 — agent 는 **읽고
         인용할 뿐** 고치지 않는다(§6). 코드 변경은 그 저장소의 PR 로, 사람이 한다)
  거부 — 그 외 전부(이 저장소 밖). OS 임시 디렉터리도 밖이다 — 이슈 본문·코멘트 등
         일회용 초안은 tmp/github-issues/ (gitignored)에 쓴다.

Bash:
  거부 — `gh issue close`             (close 는 언제나 사람 — §5)
  확인 — `git commit` · `git push`    (무인 write 금지 — §6. 사람 승인을 묻는다)

경계는 git 루트로 동적이다(하드코딩 없음) — 세션은 harness/<역할>/ 에서 열리므로
$CLAUDE_PROJECT_DIR(=cwd) 이 아니라 `git rev-parse --show-toplevel` 을 쓴다. Claude Code
권한 패턴이 env 확장을 못 하므로 이 hook 가 대신 강제한다.
"""
import os
import re
import sys
import json
import subprocess
import tempfile


def out_decision(decision, reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": decision,
        "permissionDecisionReason": reason,
    }}, ensure_ascii=False))
    sys.exit(0)


def out_deny(reason):
    out_decision("deny", reason)


def out_ask(reason):
    out_decision("ask", reason)


def allow():
    sys.exit(0)


def project_root():
    """쓰기 경계 = git 저장소 루트. CLAUDE_PROJECT_DIR 은 세션을 연 디렉터리(하네스 cwd)라
    harness/<역할>/ 에서 열면 저장소 루트가 아니다 — 경계는 어디서 열어도 같아야 한다."""
    base = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    try:
        r = subprocess.run(["git", "-C", base, "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except Exception:
        pass
    return os.environ.get("CLAUDE_PROJECT_DIR")


def norm(p):
    return os.path.realpath(os.path.abspath(p))


def under(path, root):
    if not root:
        return False
    root = norm(root)
    path = norm(path)
    return path == root or path.startswith(root + os.sep)


def memory_dir(proj: str) -> str:
    """이 저장소의 Claude Code 메모리 디렉터리 — ~/.claude/projects/<슬러그>/memory.
    슬러그는 저장소 루트 절대경로의 영숫자 외 문자를 '-'로 바꾼 것이다."""
    config: str = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
    slug: str = re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(proj))
    return os.path.join(config, "projects", slug, "memory")


def allow_file_path(proj: str) -> str:
    """일시 허용 목록 — <git 루트>/.claude/write-allow.txt (gitignored · 사람만 편집)."""
    return os.path.join(proj, ".claude", "write-allow.txt")


def temp_allow_roots(proj: str) -> list[str]:
    """사람이 일시 허용한 루트들. 파일이 없거나 읽지 못하면 허용 없음."""
    try:
        with open(allow_file_path(proj), encoding="utf-8") as f:
            lines: list[str] = [line.strip() for line in f]
    except OSError:
        return []
    return [line for line in lines if line and not line.startswith("#")]


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        allow()  # 입력 파싱 불가 → 가드 불가. 세션을 브릭하지 않는다(fail-open).

    tool = data.get("tool_name", "")
    tool_input = data.get("tool_input") or {}

    if tool == "Bash":
        cmd = tool_input.get("command", "") or ""
        if re.search(r"\bgh\s+issue\s+close\b", cmd) or (
            re.search(r"\bgh\s+api\b", cmd)
            and re.search(r"(?:-[fF]|--field|--raw-field)[ =]+['\"]?state=closed", cmd)
        ):
            out_deny("close 는 언제나 사람이 한다(CLAUDE.md §5) — PR 머지 ≠ 티켓 종료, "
                     "그 사이에 사람의 검수가 산다. agent 는 코멘트까지만 남긴다.")
        if re.search(r"\bgit\s+(commit|push)\b", cmd):
            out_ask("무인 write 금지(CLAUDE.md §6) — 지식 플레인의 최종 저자는 사람이다. "
                    "커밋·push 는 사람이 이 프롬프트로 승인할 때만 실행된다.")
        allow()

    if tool not in ("Write", "Edit", "MultiEdit"):
        allow()

    fp = tool_input.get("file_path")
    if not fp:
        allow()

    proj = project_root()
    if not proj:
        allow()  # 경계를 모르면 가드 불가. hook 부재와 같은 상태로 둔다.

    if under(fp, os.path.join(proj, "docs", "_index")):
        out_deny("docs/_index/ 는 생성물이다(CLAUDE.md §7) — 손으로 고치지 않는다. "
                 "고칠 곳은 원본 문서의 frontmatter 이고, 재생성은 도구가 한다(hook 자동).")

    if under(fp, os.path.join(proj, "workspace")):
        out_deny(
            "참조 저장소는 read only 다(CLAUDE.md §6): %s — workspace/ref 는 코드를 "
            "읽고 인용하기 위한 로컬 클론이다(이 저장소에 코드는 없다 — §1). "
            "코드를 읽고 결정의 '왜'를 여기 문서로 남기되, 코드 자체는 고치지 않는다. "
            "변경이 필요하면 티켓으로 남기고, 그 저장소의 PR 로 사람이 한다." % fp
        )

    if norm(fp) == norm(allow_file_path(proj)):
        out_deny(
            "일시 허용 목록은 사람만 고친다: %s — agent 가 자기 쓰기 경계를 넓히지 않는다. "
            "저장소 밖에 써야 하면 어느 경로가 왜 필요한지 사람에게 말한다." % fp
        )

    if under(fp, proj) or under(fp, memory_dir(proj)):
        allow()

    if any(under(fp, root) for root in temp_allow_roots(proj)):
        allow()

    tmp_roots = {tempfile.gettempdir(), "/tmp", "/private/tmp", "/var/folders"}
    if any(under(fp, t) for t in tmp_roots):
        out_deny(
            "OS 임시 디렉터리에 쓰지 않는다: %s — 이슈 본문·코멘트 등 일회용 초안은 저장소의 "
            "tmp/github-issues/ 에 쓴다(gitignored). 사람이 초안을 볼 수 있는 자리다." % fp
        )

    out_deny(
        "쓰기 경계 위반: %s — 이 하네스는 저장소 루트(%s) 안에만 쓴다. "
        "바깥 저장소는 읽기 전용이다. 밖에 써야 하면 어느 경로가 왜 필요한지 사람에게 말한다 "
        "— 사람이 .claude/write-allow.txt 에 그 경로를 적으면 일시 허용된다." % (fp, proj)
    )


if __name__ == "__main__":
    main()
