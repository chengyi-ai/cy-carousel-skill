#!/usr/bin/env python3
"""RSI 工作流的辅助命令：改动边界检查、往期 PR 记录、PR 说明和运行摘要。

    python .github/scripts/rsi_report.py guard probe     # 试做 / 评审 Agent 不许改仓库里任何文件
    python .github/scripts/rsi_report.py guard improve   # 改进 Agent 不许碰裁判、基准、工作流、字体
    python .github/scripts/rsi_report.py risky           # 改到红线检查或渲染默认值时退出码为 0
    python .github/scripts/rsi_report.py history > .agent-in/rsi-history.json
    python .github/scripts/rsi_report.py body --run-url URL > .agent-out/pr-final.md
    python .github/scripts/rsi_report.py summary >> "$GITHUB_STEP_SUMMARY"
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

# 改进 Agent 碰不得的路径：工作流和 Agent 提示、许可证、随包字体、基准用例和裁判本身。
FORBIDDEN = re.compile(r"^(\.github/|LICENSE$|assets/fonts/|bench/|tools/rsi_score\.py$|tests/test_rsi\.py$)")
# 改到这些文件时 PR 标为高风险：红线检查和它调用的规则库、渲染与版式默认值、依赖。
# tools/validate_repo.py 也算：候选的测试结果由候选自己的 job 产出，弱化校验的补丁要人工把关。
HIGH_RISK = re.compile(r"^(scripts/(check_all|render|build|layouts_v2|手排|io_paths|验证背景|验证排版|验证留白|浅色排版)\.py"
                       r"|requirements\.txt|tools/validate_repo\.py)$")
MAINTAINERS = {"OWNER", "MEMBER", "COLLABORATOR"}
LIMIT = 1500


def parse_porcelain_z(out):
    """git status --porcelain -z：每条「XY 路径」以 NUL 结尾，路径不加引号；改名时后面再跟一条原路径。"""
    files, items, i = [], out.split("\0"), 0
    while i < len(items):
        entry = items[i]
        i += 1
        if len(entry) < 4:
            continue
        files.append(entry[3:])
        if entry[0] in "RC":          # 改名/复制：下一项是原路径，原路径也算改动
            if i < len(items) and items[i]:
                files.append(items[i])
            i += 1
    return files


def changed_files():
    out = subprocess.run(["git", "status", "--porcelain", "-z", "--untracked-files=all"],
                         capture_output=True, text=True, check=True).stdout
    return parse_porcelain_z(out)


def guard(mode, files):
    """返回违规文件列表。probe 模式下任何改动都算违规（产出只能写在被 .gitignore 忽略的 .rsi/ 里）。"""
    if mode == "probe":
        return list(files)
    return [f for f in files if FORBIDDEN.match(f)]


def gh_json(*args):
    out = subprocess.run(["gh", *args], capture_output=True, text=True, check=True).stdout
    return json.loads(out or "null")


def maintainer_notes(items, kind):
    notes = []
    for c in items or []:
        if c.get("author_association") not in MAINTAINERS or not (c.get("body") or "").strip():
            continue
        notes.append({"kind": kind, "author": (c.get("user") or {}).get("login"), "state": c.get("state"),
                      "body": c["body"][:LIMIT]})
    return notes


def build_history(prs, comments, reviews):
    """只保留维护者的意见：外部评论不进 Agent 的输入。"""
    history = []
    for pr in prs:
        n = pr["number"]
        history.append({
            "number": n,
            "title": pr.get("title"),
            "outcome": "merged" if pr.get("mergedAt") else ("closed" if pr.get("state") == "CLOSED" else "open"),
            "description": (pr.get("body") or "")[:LIMIT],
            "maintainer_feedback": maintainer_notes(comments.get(n), "comment") + maintainer_notes(reviews.get(n), "review"),
        })
    return history


def history(repo, limit=10):
    prs = gh_json("pr", "list", "--repo", repo, "--label", "rsi", "--state", "all", "--limit", str(limit),
                  "--json", "number,title,state,mergedAt,body")
    comments, reviews = {}, {}
    for pr in prs:
        n = pr["number"]
        comments[n] = gh_json("api", f"repos/{repo}/issues/{n}/comments?per_page=100")
        reviews[n] = gh_json("api", f"repos/{repo}/pulls/{n}/reviews?per_page=100")
    return build_history(prs, comments, reviews)


def load(path, default=None):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else default


def fmt_summary(s):
    if not s:
        return "（无）"
    return (f"错误 {s['errors']} · 严格视觉阻断 {s['visual_blockers']} · 建议项 {s['advisories']} · "
            f"崩溃 {s['crashed']} · 渲染 {s['render_seconds']}s")


def bullet(items, empty="无"):
    return "\n".join(f"- {x}" for x in items) if items else f"- {empty}"


def render_body(agent_body, verdict, probe, files, tests_ok, run_url, brief):
    risky = [f for f in files if HIGH_RISK.match(f)]
    parts = [agent_body.strip(), "", "---", "", "## RSI 评分（冻结裁判，固定基准）", "",
             f"- 改动前：{fmt_summary(verdict.get('baseline'))}",
             f"- 改动后：{fmt_summary(verdict.get('candidate'))}", "",
             "**变好的地方**", bullet(verdict.get("improvements")), "",
             "**退步**", bullet(verdict.get("regressions")), ""]
    changed = verdict.get("changed_pages") or []
    parts += [f"**成图有变化的页**（{len(changed)} 页）", bullet(changed[:20], "没有，渲染结果逐字节一致"), ""]
    env_diff = verdict.get("env_diff") or []
    if env_diff:
        parts += ["**基线与候选的依赖版本不同**，上面的成图变化可能有一部分来自环境：", bullet(env_diff[:20]), ""]
    review = verdict.get("visual_review")
    if review:
        parts += [f"**看图评审**：{review.get('verdict')}——{review.get('reason', '')}", ""]
    if probe:
        s = probe.get("summary", {})
        parts += [f"## 本轮试做（{brief}）", "",
                  f"- 裁判检查：{fmt_summary(s)} · 缺交付文件 {s.get('missing_files', 0)}",
                  "- 卡点见运行产物里的 `probe/卡点.md`", ""]
    if risky:
        parts += ["> ⚠️ 改到了红线检查或渲染默认值：" + "、".join(f"`{f}`" for f in risky) +
                  "。请对照运行产物里的前后样张审查，`check_all.py` 不能被放宽。", ""]
    parts += ["✅ `tools/validate_repo.py` 与单元测试已通过。" if tests_ok else
              "❌ 校验或测试未通过，已作为草稿 PR 提交。", ""]
    if run_url:
        parts += [f"前后样张、评分和试做成品：[运行产物]({run_url})", ""]
    parts.append("_本 PR 由 RSI 工作流自动生成，合并前需要维护者审查。关闭不合并时请留一句原因，下一轮 Agent 会读到。_")
    return "\n".join(parts)


def render_summary(verdict, probe, no_change, brief, pr_url):
    lines = ["# RSI 本轮结果", "", f"- 试做题目：{brief or '（未运行）'}"]
    if probe:
        s = probe.get("summary", {})
        lines.append(f"- 试做成品：{fmt_summary(s)} · 缺交付文件 {s.get('missing_files', 0)}")
    if no_change:
        lines += ["- 改进 Agent 判断本轮不改代码：", "", "```", no_change.strip()[:3000], "```"]
    elif verdict:
        lines += [f"- 判定：**{verdict['decision']}**", f"- 改动前：{fmt_summary(verdict.get('baseline'))}",
                  f"- 改动后：{fmt_summary(verdict.get('candidate'))}", "", "变好：", bullet(verdict.get("improvements")),
                  "", "退步：", bullet(verdict.get("regressions"))]
    if pr_url:
        lines += ["", f"PR：{pr_url}"]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("guard")
    g.add_argument("mode", choices=["probe", "improve"])
    sub.add_parser("risky")
    h = sub.add_parser("history")
    h.add_argument("--repo", default=None)
    b = sub.add_parser("body")
    b.add_argument("--run-url", default="")
    b.add_argument("--tests-ok", default="true")
    sub.add_parser("summary").add_argument("--pr-url", default="")
    a = ap.parse_args(argv)
    brief = (Path(".rsi/brief.txt").read_text(encoding="utf-8").strip() if Path(".rsi/brief.txt").is_file() else "")
    if a.cmd == "guard":
        bad = guard(a.mode, changed_files())
        for f in bad:
            print(f"✗ 不允许的改动：{f}", file=sys.stderr)
        return 1 if bad else 0
    if a.cmd == "risky":
        return 0 if any(HIGH_RISK.match(f) for f in changed_files()) else 1
    if a.cmd == "history":
        import os
        print(json.dumps(history(a.repo or os.environ["GITHUB_REPOSITORY"]), ensure_ascii=False, indent=2))
        return 0
    verdict = load(".rsi/verdict.json", {})
    probe = load(".rsi/probe-score.json")
    if a.cmd == "body":
        agent_body = Path(".agent-out/pr-body.md").read_text(encoding="utf-8") if Path(".agent-out/pr-body.md").is_file() else ""
        print(render_body(agent_body, verdict, probe, changed_files(), a.tests_ok == "true", a.run_url, brief))
        return 0
    no_change = Path(".agent-out/no-change.md")
    print(render_summary(verdict, probe, no_change.read_text(encoding="utf-8") if no_change.is_file() else "", brief, a.pr_url))
    return 0


if __name__ == "__main__":
    sys.exit(main())
