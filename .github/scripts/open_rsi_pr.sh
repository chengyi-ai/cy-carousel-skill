#!/usr/bin/env bash
# RSI 判定通过后：打补丁 → 边界检查 → 提交到 agent/rsi-日期 → 创建 PR。
#
# 这一步带着写权限令牌运行，所以**不执行补丁里的任何代码**：本脚本和 rsi_report.py 都是打补丁前
# 复制出来的基线版本（工作流从 $RUNNER_TEMP/trusted 调用），校验和测试在没有密钥的 candidate job 里跑过，
# 结果从 TESTS_OK 和 .agent-out/test.log 传进来。
#
# 需要的环境变量：PATCH（补丁路径）、TESTS_OK（true/false）、PUSH_TOKEN、GH_TOKEN、GITHUB_REPOSITORY；
# 可选：BASE_BRANCH、RUN_URL、USING_FALLBACK_TOKEN。
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
report="${here}/rsi_report.py"
py="${PYTHON:-python}"
# 带上 run_attempt：只重跑 gate 时推到新分支，不撞上一次尝试留下的分支。
branch="agent/rsi-$(date -u +%Y%m%d)-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}"
title="$(head -n 1 .agent-out/pr-title.txt 2>/dev/null || true)"
[ -n "$title" ] || title="fix: RSI 自动改进 $(date -u +%Y-%m-%d)"
tests_ok="${TESTS_OK:-false}"
[ "$tests_ok" = "true" ] || tests_ok=false

git apply --index "$PATCH"
"$py" "$report" guard improve

"$py" "$report" body --run-url "${RUN_URL:-}" --tests-ok "$tests_ok" > .agent-out/pr-final.md
if [ "$tests_ok" != "true" ]; then
  {
    echo
    echo '<details><summary>测试输出（末尾 80 行）</summary>'
    echo
    echo '```'
    tail -n 80 .agent-out/test.log 2>/dev/null || echo "（没有测试输出）"
    echo '```'
    echo
    echo '</details>'
  } >> .agent-out/pr-final.md
fi

labels="agent-pr,rsi"
# 与 PR 说明里的高风险提示共用 rsi_report.py 的 HIGH_RISK 规则。
if "$py" "$report" risky; then labels="${labels},risk:high"; fi
[ "$tests_ok" = "true" ] || labels="${labels},agent:failed"

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git checkout -B "$branch"
git commit -q -m "$title" -m "由 RSI 工作流生成：${RUN_URL:-本地运行}"
git push -q "https://x-access-token:${PUSH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "HEAD:refs/heads/${branch}"

draft=()
[ "$tests_ok" = "true" ] || draft=(--draft)
gh pr create --base "${BASE_BRANCH:-main}" --head "$branch" --title "$title" \
  --body-file .agent-out/pr-final.md --label "$labels" "${draft[@]}"
number="$(gh pr list --head "$branch" --state open --json number --jq '.[0].number')"
url="$(gh pr list --head "$branch" --state open --json url --jq '.[0].url')"

# 用默认 GITHUB_TOKEN 建的 PR 不会触发 pull_request 事件，这里手动补触发 CI 与审查。
if [ "${USING_FALLBACK_TOKEN:-false}" = "true" ]; then
  gh workflow run validate.yml --ref "$branch" || true
  gh workflow run agent-review.yml -f pr_number="$number" || true
fi
echo "pr_url=${url}" >> "${GITHUB_OUTPUT:-/dev/null}"
