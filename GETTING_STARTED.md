# Getting started with Claude Code on Blueprint Studio (Windows)

Folder: `C:\Karthick Nethaji\Claude\Projects\Blueprint Studio` (the repository root). Use quotes around the path in PowerShell because it contains spaces.

## 0. Check your tools
```powershell
claude --version
python --version
node --version
git --version
```
If `claude` is missing, install it with the method on the official page (https://code.claude.com/docs/en/setup). The npm route is marked deprecated in the project's README; the recommended Windows routes are the PowerShell installer or WinGet [verify on that page]. Inside Claude Code, `/doctor` checks the installation [verify].

## 1. Put the files in place
Copy this kit into the folder so you have:
```
Blueprint Studio\
  CLAUDE.md
  .gitignore
  .env.example
  .claude\            rules, subagents, commands, settings
  docs\
    specs\            the 11 spec files and README_Execution_Order.md
    prototype\        prototype copy, extract, README, screens\ (add screenshots)
  engagements\basf-ptw\    (gitignored) v0.8 HTML and the 8 BASF source files, when you reach M2
  reference\seed\          (read-only) the seed's reference\ and docs\ folders
```
Move the specs you already placed into `docs\specs\`. Do not put BASF files anywhere except `engagements\`.

## 2. Create the local repository
```powershell
cd "C:\Karthick Nethaji\Claude\Projects\Blueprint Studio"
git init
git add CLAUDE.md .gitignore .env.example .claude docs
git commit -m "chore: add specs, prototype reference and Claude Code setup"
```
Add no remote. Decide where the code lives later; nothing goes to the shared AIPMToolKitFS repo.

## 3. Add your key, privately
```powershell
Copy-Item .env.example .env
notepad .env
```
Paste the key into `.env` only. Never paste it into the chat. `.env` is gitignored and `.claude\settings.json` denies Claude Code reading it.

## 4. Start Claude Code
```powershell
claude
```
Then check what loaded: `/memory` (shows CLAUDE.md and rules), `/agents` (shows code-reviewer and spec-conformance), `/permissions`. Do not run `/init`: it would try to write its own CLAUDE.md, and ours is already curated [verify what /init does in your version].

## 5. First session: planning only
```
/plan-milestone M0
```
Read the plan. Answer its questions. Approve it. Then ask it to build M0. After M0:
```
/review-milestone M0
```
Fix what you choose, commit, and start a new session for M1.

## 6. The loop for every milestone
1. `/clear` (fresh context), then `/plan-milestone Mn`.
2. Approve the plan; let it build in small steps, committing as it goes.
3. `/review-milestone Mn` runs the checks and both reviewers.
4. You and the Designer check the catalogue page and the screens against `docs\prototype`.
5. Commit; update CLAUDE.md if a decision changed; next milestone.

## 7. When specs and reality disagree
Claude Code writes the problem to `docs\change-requests\` and asks you. You decide; you change the spec; it continues. It never edits specs on its own.

## 8. Things to confirm inside Claude Code
The kit uses file formats I could confirm exist in Claude Code's public changelog (CLAUDE.md with imports, path-scoped rules in `.claude\rules`, subagents in `.claude\agents`, commands in `.claude\commands`, `settings.json` permissions, `/code-review`, `/simplify`, plan mode). I could not open the documentation site to check exact syntax, so confirm with `/memory`, `/agents`, `/permissions` and the docs at https://code.claude.com/docs. If a permission rule is rejected, `/permissions` shows the accepted format.

## 9. Windows notes
- Activate the venv with `.\.venv\Scripts\Activate.ps1`. If scripts are blocked: `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` (no admin needed, if your policy allows it).
- Claude Code runs shell commands through Git Bash or PowerShell on Windows [per its changelog]; Git for Windows is already installed on your machine.
- Use Python, not curl, to test the Anthropic API (curl fails on the revocation check on your network).
- Python 3.14 is new; if a tool or package fails to install, tell Claude Code to report the exact error rather than work around it silently.
