#!/usr/bin/env python3
"""RSI（递归自我改进）评分：给一份 Skill 代码跑固定基准，并比较改动前后。

评分的「裁判」是本文件所在的仓库（RSI 工作流里是另一个 job 里全新检出的基线提交，Agent 碰不到）：基准用例 bench/、
红线检查 scripts/check_all.py 都取裁判这边的；被评的「选手」（--subject）只提供 scripts/ 里的
手排和渲染代码。这样 Agent 改了 check_all.py 或基准，也改变不了本轮的分数。

    python tools/rsi_score.py bench   --subject . --out .rsi/baseline        # 本地：渲染 + 打分一步完成
    python tools/rsi_score.py render  --subject 候选副本 --out .rsi/rendered   # 工作流：选手只渲染（无密钥的 job）
    python tools/rsi_score.py check   --rendered .rsi/rendered --out .rsi/candidate   # 裁判只读产物打分
    python tools/rsi_score.py probe   --subject . --note .rsi/probe --out .rsi/probe-score.json
    python tools/rsi_score.py compare .rsi/baseline/score.json .rsi/candidate/score.json --review .rsi/review.json --out .rsi/verdict.json

compare 的退出码：0 表示可以提 PR（没有退步），1 表示有退步。
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

JUDGE = Path(__file__).resolve().parents[1]
BENCH = JUDGE / "bench"
NOTE_FILES = ("research/事实表.md", "标题.txt", "正文.txt", "置顶评论.txt", "来源.md")
# 渲染变慢超过这个倍数（再加 2 秒余量）算退步。
SLOWDOWN = 1.5


def run(cmd, env=None, cwd=None, timeout=600):
    merged = {**os.environ, **(env or {})}
    proc = subprocess.run(cmd, env=merged, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, (proc.stdout + proc.stderr)[-4000:]


def page_hashes(pages_dir):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(pages_dir).glob("p*.png"))}


def check(note, pages):
    """裁判的 check_all（严格视觉开）；返回解析后的 JSON。
    渲染报告是选手写的数据：成图路径一律改指本目录的 pages/pNN.png，选手指到别处的图不算数，
    渲染和打分在不同机器上路径不同也没关系。"""
    out = note / "check.json"
    report = note / "check-report.json"
    try:
        records = json.loads((pages / "render-report.json").read_text(encoding="utf-8"))
        for n, r in enumerate(records, 1):
            r["output_file"] = str(pages / f"p{int(r.get('page', n)):02d}.png")
        report.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        return {"passed": False, "errors": [f"渲染报告无法读取：{exc}"], "advisories": [], "visual_blockers": []}
    run([sys.executable, str(JUDGE / "scripts/check_all.py"), str(note / "页面脚本.json"), "--pages", str(pages),
         "--report", str(report), "--assets-root", str(note), "--strict-visual", "--out", str(out)])
    if not out.is_file():
        return {"passed": False, "errors": ["check_all 没有产出结果"], "advisories": [], "visual_blockers": []}
    return json.loads(out.read_text(encoding="utf-8"))


def render(note, subject):
    pages = note / "pages"
    start = time.monotonic()
    code, log = run([sys.executable, str(subject / "scripts/render.py"), str(note / "页面脚本.json"),
                     "--out", str(pages), "--assets-root", str(note)])
    return pages, round(time.monotonic() - start, 2), code, log


def preview(pages, out, subject):
    code = (f"import sys;sys.path.insert(0,{str(subject / 'scripts')!r});import 手排 as S;"
            f"S.preview({str(pages)!r},{str(out)!r})")
    run([sys.executable, "-c", code])


def case_result(name, crashed=None, chk=None, seconds=None, hashes=None):
    chk = chk or {}
    return {
        "case": name,
        "crashed": crashed,
        "errors": chk.get("errors", []),
        "visual_blockers": chk.get("visual_blockers", []),
        "advisories": chk.get("advisories", []),
        "render_seconds": seconds,
        "page_hashes": hashes or {},
    }


def render_case(case_dir, subject, out):
    """选手这一半：生成素材 → 选手手排 → 选手渲染。结果写进 笔记目录/render-meta.json，不做任何检查。
    RSI 工作流里这一步在没有密钥、只读权限的 job 里跑，产物再交给裁判。"""
    name = case_dir.name
    note = out / name
    note.mkdir(parents=True, exist_ok=True)
    meta = {"case": name, "crashed": None, "render_seconds": None}
    code, log = run([sys.executable, str(BENCH / "make_assets.py"), str(note)])
    if code:
        meta["crashed"] = "素材生成失败：" + log
    else:
        env = {"RSI_NOTE": str(note), "PYTHONPATH": str(subject / "scripts")}
        code, log = run([sys.executable, str(case_dir / "制作.py")], env=env, cwd=note)
        if code:
            meta["crashed"] = "手排失败：" + log
        else:
            _, seconds, code, log = render(note, subject)
            meta["render_seconds"] = seconds
            if code:
                meta["crashed"] = "渲染失败：" + log
    (note / "render-meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def check_case(note, out):
    """裁判这一半：只读选手的产物（页面脚本、成图、渲染报告），用裁判自己的 check_all 打分，不运行选手的代码。"""
    note = Path(note)
    name = note.name
    try:
        meta = json.loads((note / "render-meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return case_result(name, crashed="缺少渲染结果 render-meta.json")
    if meta.get("crashed"):
        return case_result(name, crashed=str(meta["crashed"]))
    pages = note / "pages"
    seconds = meta.get("render_seconds")
    preview(pages, out / f"{name}-预览.jpg", JUDGE)
    return case_result(name, chk=check(note, pages), seconds=seconds if isinstance(seconds, (int, float)) else None,
                       hashes=page_hashes(pages))


def summarize(cases):
    return {
        "cases": len(cases),
        "crashed": sum(bool(c["crashed"]) for c in cases),
        "errors": sum(len(c["errors"]) for c in cases),
        "visual_blockers": sum(len(c["visual_blockers"]) for c in cases),
        "advisories": sum(len(c["advisories"]) for c in cases),
        "render_seconds": round(sum(c["render_seconds"] or 0 for c in cases), 2),
    }


def bench_cases(only=None):
    return [d for d in sorted((BENCH / "cases").iterdir()) if d.is_dir() and (not only or d.name in only)]


def render_all(subject, out, only=None):
    subject = Path(subject).resolve()
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    return [render_case(d, subject, out) for d in bench_cases(only)]


def check_all_rendered(rendered, out=None, only=None):
    """按裁判的基准用例清单逐个打分：选手少交一个用例，就记为该用例崩溃。"""
    rendered = Path(rendered).resolve()
    out = Path(out).resolve() if out else rendered
    out.mkdir(parents=True, exist_ok=True)
    results = [check_case(rendered / d.name, out) for d in bench_cases(only)]
    score = {"kind": "bench", "judge": str(JUDGE), "summary": summarize(results), "cases": results}
    (out / "score.json").write_text(json.dumps(score, ensure_ascii=False, indent=2), encoding="utf-8")
    return score


def bench(subject, out, only=None):
    """本地一步跑完：选手渲染 + 裁判打分。"""
    render_all(subject, out, only)
    return check_all_rendered(out, out, only)


def probe(subject, note, out):
    """给 Agent 按 SKILL.md 试做出来的笔记打分：缺哪些交付文件、裁判检查结果。"""
    subject = Path(subject).resolve()
    note = Path(note).resolve()
    missing = [f for f in NOTE_FILES if not (note / f).is_file() or not (note / f).read_text(encoding="utf-8").strip()]
    if not (note / "页面脚本.json").is_file():
        result = case_result("probe", crashed="没有生成 页面脚本.json")
    else:
        pages, seconds, code, log = render(note, subject)
        if code:
            result = case_result("probe", crashed="渲染失败：" + log)
        else:
            preview(pages, note / "全套预览.jpg", JUDGE)
            result = case_result("probe", chk=check(note, pages), seconds=seconds, hashes=page_hashes(pages))
    result["missing_files"] = missing
    blob = {"kind": "probe", "summary": {**summarize([result]), "missing_files": len(missing)}, "cases": [result]}
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(blob, ensure_ascii=False, indent=2), encoding="utf-8")
    return blob


VERDICTS = ("better", "same", "worse")


# 打包工具本身：新版 pip 的 freeze 可能列出它们，两边版本不同也不影响渲染。
FREEZE_IGNORE = {"pip", "setuptools", "wheel"}


def parse_freeze(text):
    """pip freeze 输出 → {包名小写: 版本行}，忽略打包工具。"""
    pkgs = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name = line.split("==")[0].split(" @ ")[0].strip().lower().replace("_", "-")
        if name not in FREEZE_IGNORE:
            pkgs[name] = line
    return pkgs


def diff_freeze(base_text, cand_text):
    """两边依赖版本的差异，列成「包：基线 → 候选」。只当说明，不作为判定依据。"""
    a, b = parse_freeze(base_text), parse_freeze(cand_text)
    return [f"{name}：{a.get(name, '（无）')} → {b.get(name, '（无）')}" for name in sorted(set(a) | set(b)) if a.get(name) != b.get(name)]


def deps_note(status):
    """候选 job 记下的依赖安装方式：locked 表示按锁定版本安装；其他情况都要提醒。"""
    status = status.strip()
    if status == "locked":
        return []
    if status == "drifted":
        return ["候选的依赖与锁定版本冲突，按不加约束的方式安装"]
    return ["缺少候选的依赖安装记录，无法确认是否按锁定版本安装"]


def compare(base, cand, review=None, require_review=True, env_diff=None):
    """改动前后对比。regressions 非空就不提 PR；improvements 写进 PR 说明。
    成图有变化时必须有合法的看图评审（fail-closed）；require_review=False 只用于本地或算变化页的草稿。"""
    regressions, improvements = [], []
    b, c = base["summary"], cand["summary"]
    base_cases = {x["case"]: x for x in base["cases"]}
    cand_cases = {x["case"]: x for x in cand["cases"]}
    missing = sorted(set(base_cases) - set(cand_cases))
    if missing:
        regressions.append(f"候选结果缺少基准用例 {missing}")
    for case in cand["cases"]:
        old = base_cases.get(case["case"])
        if old is None:
            continue
        name = case["case"]
        if case["crashed"] and not old["crashed"]:
            regressions.append(f"{name}：原来能跑，现在崩了：{case['crashed'][:300]}")
        new_errors = [e for e in case["errors"] if e not in old["errors"]]
        if new_errors:
            regressions.append(f"{name}：新增红线/技术错误 {new_errors}")
        fixed = [e for e in old["errors"] if e not in case["errors"]]
        if fixed and not case["crashed"]:
            improvements.append(f"{name}：消除错误 {fixed}")
        # 按用例比较数量：一个用例变好不能抵消另一个用例变差。崩了的用例没有检查结果，不算「减少」。
        if case["crashed"]:
            continue
        for key, label in (("visual_blockers", "严格视觉阻断"), ("advisories", "建议项")):
            n0, n1 = len(old[key]), len(case[key])
            if n1 > n0:
                regressions.append(f"{name}：{label}从 {n0} 增加到 {n1}")
            elif n1 < n0:
                improvements.append(f"{name}：{label}从 {n0} 减少到 {n1}")
    if c["render_seconds"] > b["render_seconds"] * SLOWDOWN + 2:
        regressions.append(f"渲染变慢：{b['render_seconds']}s → {c['render_seconds']}s")
    elif b["render_seconds"] and c["render_seconds"] < b["render_seconds"] * 0.85:
        improvements.append(f"渲染变快：{b['render_seconds']}s → {c['render_seconds']}s")
    changed = sorted({
        f"{name}/{page}"
        for name in set(base_cases) | set(cand_cases)
        for page in set(base_cases.get(name, {}).get("page_hashes", {})) | set(cand_cases.get(name, {}).get("page_hashes", {}))
        if base_cases.get(name, {}).get("page_hashes", {}).get(page) != cand_cases.get(name, {}).get("page_hashes", {}).get(page)
    })   # 新增、改变、消失的页都算变化
    verdict = review.get("verdict") if isinstance(review, dict) else None
    if changed and require_review and verdict not in VERDICTS:
        regressions.append("成图有变化，但没有有效的看图评审结果（缺 review.json 或 verdict 不是 better/same/worse）")
    if verdict in VERDICTS:
        if changed and verdict == "worse":
            regressions.append("看图评审认为改动后的页面变差了：" + review.get("reason", "")[:300])
        elif verdict == "better":
            improvements.append("看图评审认为改动后的页面更好：" + review.get("reason", "")[:300])
    return {
        "decision": "reject" if regressions else "propose",
        "regressions": regressions,
        "improvements": improvements,
        "changed_pages": changed,
        # 基线与候选渲染时的依赖版本差异：非空时成图变化可能来自环境而不是代码。
        "env_diff": list(env_diff or []),
        "visual_review": review,
        "baseline": b,
        "candidate": c,
    }


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("bench", help="跑全部基准用例（渲染 + 打分）")
    b.add_argument("--subject", type=Path, default=JUDGE)
    b.add_argument("--out", type=Path, required=True)
    b.add_argument("--case", action="append", help="只跑指定用例（目录名），可重复")
    r = sub.add_parser("render", help="只用选手代码渲染基准用例，不打分")
    r.add_argument("--subject", type=Path, required=True)
    r.add_argument("--out", type=Path, required=True)
    r.add_argument("--case", action="append")
    k = sub.add_parser("check", help="裁判给 render 的产物打分，不运行选手代码")
    k.add_argument("--rendered", type=Path, required=True)
    k.add_argument("--out", type=Path)
    k.add_argument("--case", action="append")
    p = sub.add_parser("probe", help="给 Agent 试做的笔记打分")
    p.add_argument("--subject", type=Path, default=JUDGE)
    p.add_argument("--note", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("compare", help="比较基线与候选的 score.json")
    c.add_argument("base", type=Path)
    c.add_argument("cand", type=Path)
    c.add_argument("--review", type=Path, help="看图评审的 JSON（verdict: better/same/worse）")
    c.add_argument("--env", nargs=2, type=Path, metavar=("基线FREEZE", "候选FREEZE"),
                   help="两边渲染时的 pip freeze 输出，差异写进结果的 env_diff")
    c.add_argument("--deps", type=Path, metavar="DEPS",
                   help="候选的依赖安装方式记录（locked / drifted），不是 locked 时写进 env_diff")
    c.add_argument("--allow-missing-review", action="store_true",
                   help="成图有变化也不要求看图评审（本地自查、算变化页的草稿用）")
    c.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "bench":
        result = bench(a.subject, a.out, a.case)["summary"]
    elif a.cmd == "render":
        result = render_all(a.subject, a.out, a.case)
    elif a.cmd == "check":
        result = check_all_rendered(a.rendered, a.out, a.case)["summary"]
    elif a.cmd == "probe":
        result = probe(a.subject, a.note, a.out)["summary"]
    else:
        try:
            review = load(a.review) if a.review and a.review.is_file() else None
        except ValueError:
            review = None
        env_diff = None
        if a.env:
            texts = [p.read_text(encoding="utf-8") if p.is_file() else "" for p in a.env]
            env_diff = diff_freeze(*texts) if all(texts) else ["缺少一侧的依赖记录，无法确认两边环境一致"]
        if a.deps:
            env_diff = (env_diff or []) + deps_note(a.deps.read_text(encoding="utf-8") if a.deps.is_file() else "")
        result = compare(load(a.base), load(a.cand), review, not a.allow_missing_review, env_diff)
        if a.out:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if a.cmd == "compare" and result["decision"] == "reject" else 0


if __name__ == "__main__":
    sys.exit(main())
