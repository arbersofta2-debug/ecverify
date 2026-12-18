# ecverify v0.6.0: manual launch commands

These PowerShell blocks are for the
maintainer to run from the repository. Run them in order in the **same** shell
after reviewing the local commits. Stop if a command fails. Install [GitHub
CLI](https://cli.github.com/) if `gh` is missing and sign in with write access.

## 1. Push and merge the launch PR

```powershell
$repo = 'arbersofta2-debug/ecverify'
$branch = 'chore/launch-polish'
function Require-Success { if ($LASTEXITCODE -ne 0) { throw 'Command failed; stop here.' } }
gh auth status; Require-Success
if ((git branch --show-current).Trim() -ne $branch) { throw 'Wrong local branch' }
if (git -c core.fsmonitor=false status --porcelain) { throw 'Worktree is not clean' }
if (git tag -l '0.6.0' 'v0.6.0') { throw 'Inspect and remove any stale local 0.6.0 tag before pushing.' }
git -c push.followTags=false push -u origin $branch; Require-Success
$pr = gh pr create --repo $repo --base main --head $branch --title 'Polish the ecverify v0.6.0 launch' --body 'Verified launch docs, reproducible benchmarks, calculation-sheet previews, and contributor handoff.'
Require-Success
gh pr checks $pr --repo $repo --watch --fail-fast; Require-Success
$head = gh pr view $pr --repo $repo --json headRefOid --jq '.headRefOid'; Require-Success
gh pr merge $pr --repo $repo --squash --match-head-commit $head; Require-Success
$releaseSha = gh pr view $pr --repo $repo --json mergeCommit --jq '.mergeCommit.oid'; Require-Success
if ($releaseSha -notmatch '^[0-9a-f]{40}$') { throw 'No confirmed merge commit' }
git fetch --no-tags origin main; Require-Success
git merge-base --is-ancestor $releaseSha origin/main; Require-Success
```

## 2. Update homepage and topics

The topics command replaces the current set with the requested set.

```powershell
gh repo edit $repo --homepage 'https://arbersofta2-debug.github.io/ecverify/'; Require-Success
$topicJson = @{ names = @('eurocode','eurocodes','eurocode2','eurocode7','structural-engineering','civil-engineering','structural-analysis','geotechnical-engineering','reinforced-concrete','steel-design','python','pypi') } | ConvertTo-Json -Compress
$topicJson | gh api --method PUT "repos/$repo/topics" --input -; Require-Success
gh api --method PATCH "repos/$repo" -F delete_branch_on_merge=true; Require-Success
# If not permitted, enable Discussions in Settings > General > Features.
gh api --method PATCH "repos/$repo" -F has_discussions=true; Require-Success
```

## 3. Publish the release

The old **local-only** `v0.6.0` tag pointed to the original source snapshot
and was removed during release preflight. The remote had no 0.6.0 tag at
preflight. Do **not** use `git push --tags`; create the clean tag only after
the reviewed merge.
If someone has since made the remote tag, stop and inspect it; do not replace it.

Publishing triggers the existing [trusted PyPI workflow](../../.github/workflows/release.yml).
The published version was 0.3.0 at audit time. Check the version is still free
and that the PyPI publisher and repository environment are configured. If a
`v0.6.0` release is already open, do not rerun the creation command.

```powershell
$remoteTag = git ls-remote --tags origin 'refs/tags/v0.6.0'; Require-Success
if ($remoteTag) { throw 'Remote v0.6.0 tag now exists; inspect before proceeding.' }
$pypi = Invoke-RestMethod 'https://pypi.org/pypi/ecverify/json' -ErrorAction Stop
if ($pypi.releases.PSObject.Properties['0.6.0']) { throw 'PyPI 0.6.0 already exists' }
git tag -a v0.6.0 $releaseSha -m 'ecverify v0.6.0'; Require-Success
git -c push.followTags=false push origin 'refs/tags/v0.6.0:refs/tags/v0.6.0'; Require-Success
gh release create v0.6.0 --repo $repo --verify-tag --title 'ecverify v0.6.0' --notes-file docs/launch/release-v0.6.0.md; Require-Success
```

Check the PyPI workflow in Actions and verify PyPI separately. GitHub Release
creation alone does not prove the upload succeeded.

## 4. Delete only the two audited Dependabot branches

This checks that their corresponding PRs are merged and the remote heads have
not changed since the audit. It does not delete any other branch.

```powershell
$leftovers = @(
  @{ PR = 2; Name = 'dependabot/github_actions/actions/configure-pages-6'; SHA = '87b29b7aeb65842eefa15ba6373c54813cda0692' },
  @{ PR = 1; Name = 'dependabot/github_actions/actions/deploy-pages-5'; SHA = 'f55cc999a8bf929ffda87baaaf945e556cef9f1a' }
)
foreach ($item in $leftovers) {
  $remote = git ls-remote --heads origin "refs/heads/$($item.Name)"; Require-Success
  if (-not $remote) { continue }
  if (($remote -split '\s+')[0] -ne $item.SHA) { throw "Branch changed: $($item.Name)" }
  $state = gh pr view $item.PR --repo $repo --json state,headRefName | ConvertFrom-Json; Require-Success
  if ($state.state -ne 'MERGED' -or $state.headRefName -ne $item.Name) { throw "Unverified PR: $($item.PR)" }
  git push origin --delete $item.Name; Require-Success
}
```

## 5. Post the six ready-to-review issues

Review [the drafts](good-first-issues.md) first. Do not rerun the posting loop
after partial completion without checking which issues were already opened.

```powershell
$labels = gh label list --repo $repo --search 'good first issue' --json name --jq '.[].name'; Require-Success
if ('good first issue' -notin @($labels)) {
  gh label create 'good first issue' --repo $repo --color '7057ff' --description 'Suitable for a first contribution'; Require-Success
}
$labelsAll = gh label list --repo $repo --limit 100 --json name --jq '.[].name'; Require-Success
foreach ($item in @(
  @{ Name = 'help wanted'; Color = '008672' },
  @{ Name = 'national-annex'; Color = '1d76db' },
  @{ Name = 'validation'; Color = '5319e7' }
)) {
  if ($item.Name -notin @($labelsAll)) {
    gh label create $item.Name --repo $repo --color $item.Color; Require-Success
  }
}
$rows = @(Get-Content -LiteralPath docs/launch/good-first-issues.md -Encoding utf8 |
  Where-Object { $_ -match '^- \[(.+)\]\((issues/[0-9a-z-]+\.md)\)$' })
if ($rows.Count -ne 6) { throw 'Expected exactly six issue drafts' }
foreach ($row in $rows) {
  if ($row -notmatch '^- \[(.+)\]\((issues/[0-9a-z-]+\.md)\)$') { throw 'Invalid draft index' }
  $title = $Matches[1]
  $bodyFile = Join-Path 'docs/launch' $Matches[2]
  if (-not (Test-Path -LiteralPath $bodyFile -PathType Leaf)) { throw "Missing draft: $bodyFile" }
  $scopeLabel = if ($bodyFile -match '(01-netherlands-na|02-spain-na)\.md$') { 'national-annex' } else { 'validation' }
  gh issue create --repo $repo --title $title --body-file $bodyFile --label 'good first issue' --label 'help wanted' --label $scopeLabel
  Require-Success
}
```
