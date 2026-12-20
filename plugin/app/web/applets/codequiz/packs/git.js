// Git & shell questions. bash ones run in an empty temp folder. Format and checks: see tools/codequiz/check.js
(() => { const R = String.raw;
QUIZ.pack({ id: 'git', title: 'Git & shell', badge: '$_', lang: 'bash', questions: [
  // ---------------------------------------------------------------- beginner
  { id: 'diff-unstaged', level: 1, type: 'pick', prompt: 'Which command shows the changes you made but have not staged yet?',
    choices: ['git diff', 'git diff --staged', 'git status --short', 'git log -p'], answer: 0,
    explain: 'git diff compares your files with the index (the staging area). git diff --staged compares the index with the last commit.' },
  { id: 'undo-commit', level: 1, type: 'pick', prompt: 'You committed on the wrong branch and haven\'t pushed. Which undoes the commit but keeps your changes staged?',
    choices: ['git reset --soft HEAD~1', 'git reset --hard HEAD~1', 'git revert HEAD', 'git checkout HEAD~1'], answer: 0,
    explain: '--soft moves the branch back and leaves the index and your files alone. --hard throws the changes away. revert adds a new, opposite commit.' },
  { id: 'wc', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`echo "a b c" | wc -w`,
    choices: ['3', '1', '5', 'a b c'], answer: 0,
    explain: 'The pipe sends echo\'s output into wc, and -w counts words.' },
  { id: 'grep-ls', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`mkdir -p d && touch d/x.txt d/y.md
ls d | grep txt`,
    choices: ['x.txt', 'x.txt\ny.md', 'd/x.txt', 'nothing'], answer: 0,
    explain: 'ls lists the names in d, and grep keeps only the lines that contain "txt".' },
  { id: 'gitignore-tracked', level: 1, type: 'pick', prompt: 'You add an already-committed file to .gitignore. What happens to it?',
    choices: ['Nothing: Git keeps tracking it until you run git rm --cached', 'Git deletes it from the repository', 'Git stops tracking it on the next commit', 'Git deletes it from your disk'], answer: 0,
    explain: '.gitignore only affects untracked files. git rm --cached <file> stops tracking a file and keeps it on disk.' },
  // ---------------------------------------------------------------- intermediate
  { id: 'stash', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`git init -q && echo a > f && git add f && git commit -qm one
echo b >> f
git stash -q
cat f`,
    choices: ['a', 'a\nb', 'b', 'nothing'], answer: 0,
    explain: 'git stash saves your uncommitted changes and puts the files back to the last commit. git stash pop brings the changes back.' },
  { id: 'rebase', level: 2, type: 'pick', prompt: 'On a feature branch you run git rebase main. What happens?',
    choices: ['Your branch\'s commits are replayed on top of main as new commits', 'main is merged into your branch with a merge commit', 'main is moved to point at your branch', 'Your commits are squashed into one'], answer: 0,
    explain: 'Rebase rewrites your commits so they start from the tip of main. They get new hashes, so don\'t rebase commits others already have.' },
  { id: 'uniq-count', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`printf 'b\na\nb\n' | sort | uniq -c | sort -rn | head -1`,
    choices: ['2 b', '1 a', 'b', '3 b'], answer: 0,
    explain: 'uniq only merges neighbouring duplicates, which is why you sort first. sort -rn then orders by count, highest first.' },
  { id: 'quotes', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`x=hello
echo '$x' "$x"`,
    choices: ['$x hello', 'hello hello', '$x $x', 'hello $x'], answer: 0,
    explain: 'Single quotes keep text exactly as written. Double quotes still expand variables.' },
  { id: 'range', level: 2, type: 'pick', prompt: 'What does git log main..feature list?',
    choices: ['Commits on feature that are not on main', 'Commits on main that are not on feature', 'All commits on both branches', 'Commits made between two dates'], answer: 0,
    explain: 'A..B means "reachable from B but not from A". It is handy for seeing what a branch would bring in.' },
  // ---------------------------------------------------------------- advanced
  { id: 'fast-forward', level: 3, type: 'output', prompt: 'How many commits does the log show?',
    code: R`git init -q && echo 1 > f && git add f && git commit -qm c1
git checkout -qb side && echo 2 > f && git commit -qam c2
git checkout -q - && git merge -q side
git log --oneline | wc -l`,
    choices: ['2', '1', '3', 'merge conflict'], answer: 0,
    explain: 'main had no new commits of its own, so the merge just moved main forward to c2 (a fast-forward). No merge commit is made.' },
  { id: 'detached', level: 3, type: 'pick', prompt: 'In "detached HEAD" state, what does HEAD contain?',
    choices: ['A commit hash directly, instead of a branch name', 'Nothing: HEAD is deleted', 'The name of the remote branch', 'The hash of the index'], answer: 0,
    explain: 'Normally HEAD says "ref: refs/heads/main". Detached, it holds a commit hash, so new commits belong to no branch until you create one.' },
  { id: 'pipefail', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`set -e
false | true
echo ok`,
    choices: ['ok', 'nothing', 'false', 'ok\nfalse'], answer: 0,
    explain: 'A pipeline\'s exit status is that of its last command (true), so set -e doesn\'t stop the script. set -o pipefail changes that.' },
  { id: 'reflog', level: 3, type: 'pick', prompt: 'You ran git reset --hard and lost a commit. Where is it?',
    choices: ['git reflog still lists it, so you can get it back with its hash', 'It is gone for good', 'In git stash list', 'Only on the remote'], answer: 0,
    explain: 'Git keeps unreachable commits for a while (90 days by default), and the reflog records every place HEAD has been.' },
  { id: 'braces', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`echo {a,b}{1,2}`,
    choices: ['a1 a2 b1 b2', '{a,b}{1,2}', 'a1 b2', 'ab12'], answer: 0,
    explain: 'Brace expansion makes every combination, before anything else runs. It is handy for mkdir -p src/{lib,test}.' },
] });
})();
