// Tiny course: Git under the hood. Format and checks: see tools/codequiz/check.js
(() => { const R = String.raw;
QUIZ.course({ id: 'git-inside', title: 'Git under the hood', badge: '$_', level: 2, lang: 'bash', blurb: 'Blobs, trees, commits and why branches are free.', steps: [
  { lesson: { title: 'Everything is an object', body: 'Git stores your project as **objects** in `.git/objects`, each named by the hash of its content.\n\nA **blob** is a file\'s content, a **tree** is a folder listing (names pointing to blobs and trees), and a **commit** points to one tree, its parent commit(s), plus an author and a message.' } },
  { q: { id: 'cat-file', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`git init -q -b main && echo hi > a && git add a && git commit -qm one
git cat-file -t HEAD
git cat-file -t "HEAD^{tree}"`,
    choices: ['commit\ntree', 'commit\nblob', 'tree\ncommit', 'blob\ntree'], answer: 0,
    explain: 'HEAD resolves to a commit, and ^{tree} follows it to the tree (the root folder) it points to.' } },
  { lesson: { title: 'Same content, same object', body: 'The name of an object is the hash of its content, so two files with identical content are stored **once**, as the same blob.\n\nThis is also why Git notices any change: different content means a different hash.' } },
  { q: { id: 'dedupe', level: 2, type: 'output', prompt: 'Two files with the same text: how many distinct blobs does the commit\'s tree point to?',
    code: R`git init -q -b main
echo same > a && echo same > b
git add a b && git commit -qm x
git ls-tree HEAD | awk '{print $3}' | sort -u | wc -l`,
    choices: ['1', '2', '3', '0'], answer: 0,
    explain: 'Both names in the tree point to the same blob hash.' } },
  { lesson: { title: 'A branch is a tiny file', body: 'A branch is just a file in `.git/refs/heads/` that holds one commit hash. Committing writes the new hash into it.\n\n**HEAD** is a file that says which branch you\'re on: `ref: refs/heads/main`.' } },
  { q: { id: 'branch-file', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`git init -q -b main && git commit -q --allow-empty -m one
cat .git/HEAD
[ "$(git rev-parse main)" = "$(cat .git/refs/heads/main)" ] && echo same`,
    choices: ['ref: refs/heads/main\nsame', 'main\nsame', 'ref: refs/heads/main', 'HEAD\nsame'], answer: 0,
    explain: 'HEAD names the branch, and the branch file holds the commit hash that rev-parse reports.' } },
  { q: { id: 'branch-cost', level: 2, type: 'pick', prompt: 'So what does git branch feature actually do?',
    choices: ['Writes one small file holding the current commit\'s hash', 'Copies every file in the project', 'Copies the whole history', 'Contacts the remote to reserve the name'], answer: 0,
    explain: 'That is why branches are instant and free in Git. Use them for everything.' } },
  { lesson: { title: 'The index sits in between', body: 'The **index** (staging area, `.git/index`) is the tree your next commit will have.\n\n`git add` copies a file\'s content into a blob and records it in the index. `git commit` turns the index into a tree and makes a commit pointing to it.' } },
  { q: { id: 'index', level: 2, type: 'output', prompt: 'You add, then edit again. What gets committed?',
    code: R`git init -q -b main
echo v1 > f && git add f
echo v2 > f
git commit -qm one
git show HEAD:f`,
    choices: ['v1', 'v2', 'v1\nv2', 'nothing'], answer: 0,
    explain: 'The commit uses the index, which still holds v1. The v2 edit is still unstaged; run git add again to include it.' } },
  { q: { id: 'amend', level: 2, type: 'output', prompt: 'Does --amend change the commit, or replace it?',
    code: R`git init -q -b main && git commit -q --allow-empty -m one
before=$(git rev-parse HEAD)
git commit -q --amend --allow-empty -m "one, fixed"
[ "$before" = "$(git rev-parse HEAD)" ] && echo same || echo new
git log --oneline | wc -l`,
    choices: ['new\n1', 'same\n1', 'new\n2', 'same\n2'], answer: 0,
    explain: 'Objects never change: amend makes a new commit and moves the branch to it. The old one is still reachable through the reflog.' } },
] });
})();
