#!/usr/bin/env bash
# RSI 改进通过裁判后：跑校验与测试 → 提交到 agent/rsi-日期 → 创建 PR。边界检查已在工作流里做过，这里再做一遍兜底。
set -euo pipefail
branch="agent/rsi-$(date -u +%Y%m%d)-${GITHUB_RUN_ID:-local}"
title="$(head -n 1 .agent-out/pr-title.txt 2>/dev/null || true)"
[ -n "$title" ] || title="fix: RSI 自动改进 $(date -u +%Y-%m-%d)"

python .github/scripts/rsi_report.py guard improve

tests_ok=true
: > .agent-out/test.log
python tools/validate_repo.py >> .agent-out/test.log 2>&1 || tests_ok=false
python -m unittest discover -s tests >> .agent-out/test.log 2>&1 || tests_ok=false

python .github/scripts/rsi_report.py body --run-url "${RUN_URL:-}" --tests-ok "$tests_ok" > .agent-out/pr-final.md
if ! $tests_ok; then
  {
    echo
    echo '<details><summary>测试输出（末尾 80 行）</summary>'
    echo
    echo '```'
    tail -n 80 .agent-out/test.log
    echo '```'
    echo
    echo '</details>'
  } >> .agent-out/pr-final.md
fi

labels="agent-pr,rsi"
git -c core.quotePath=false status --porcelain | sed 's/^...//' | grep -Eq '^scripts/(check_all|render|build|手排)\.py$' && labels="${labels},risk:high"
$tests_ok || labels="${labels},agent:failed"

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git checkout -B "$branch"
git add -A
git commit -q -m "$title" -m "由 RSI 工作流生成：${RUN_URL:-本地运行}"
git push -q "https://x-access-token:${PUSH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" "HEAD:refs/heads/${branch}"

draft=()
$tests_ok || draft=(--draft)
gh pr create --base "${BASE_BRANCH:-main}" --head "$branch" --title "$title" \
  --body-file .agent-out/pr-final.md --label "$labels" "${draft[@]}"
pr="$(gh pr list --head "$branch" --state open --json number,url --jq '.[0]')"
number="$(printf '%s' "$pr" | python -c 'import json,sys;print(json.load(sys.stdin)["number"])')"
url="$(printf '%s' "$pr" | python -c 'import json,sys;print(json.load(sys.stdin)["url"])')"

# 用默认 GITHUB_TOKEN 建的 PR 不会触发 pull_request 事件，这里手动补触发 CI 与审查。
if [ "${USING_FALLBACK_TOKEN:-false}" = "true" ]; then
  gh workflow run validate.yml --ref "$branch" || true
  gh workflow run agent-review.yml -f pr_number="$number" || true
fi
echo "pr_url=${url}" >> "${GITHUB_OUTPUT:-/dev/null}"
