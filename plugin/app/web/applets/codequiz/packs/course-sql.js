// Tiny course: SQL joins. Uses the same two tables as the SQL pack. Format and checks: see tools/codequiz/check.js
(() => { const R = String.raw;
QUIZ.course({ id: 'sql-joins', title: 'SQL joins', badge: 'DB', level: 2, lang: 'sql', blurb: 'Inner, left, anti-joins, and the NULLs they make.',
  setup: R`CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, city TEXT);
INSERT INTO users VALUES (1, 'Ana', 'Paris'), (2, 'Ben', 'Lyon'), (3, 'Cleo', 'Paris'), (4, 'Dev', NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, total INTEGER);
INSERT INTO orders VALUES (1, 1, 20), (2, 1, 35), (3, 3, 15), (4, 5, 50);`,
  tables: 'users\nid  name  city\n1   Ana   Paris\n2   Ben   Lyon\n3   Cleo  Paris\n4   Dev   NULL\n\norders\nid  user_id  total\n1   1        20\n2   1        35\n3   3        15\n4   5        50',
  steps: [
  { lesson: { title: 'Two tables', body: '`users` and `orders` are linked by `orders.user_id = users.id`. Press **T** (or the Tables button) any time to see them.\n\nNote: Ben and Dev have no orders, and order 4 points to user 5, who doesn\'t exist.' } },
  { lesson: { title: 'Inner join', body: '`A JOIN B ON condition` pairs every row of A with every row of B where the condition is true. Rows without a partner disappear, **on both sides**.' } },
  { q: { id: 'inner', level: 2, type: 'output', prompt: 'What does this return?',
    code: R`SELECT u.name, o.total
FROM users u JOIN orders o ON o.user_id = u.id
ORDER BY o.id;`,
    choices: ['Ana|20\nAna|35\nCleo|15', 'Ana|55\nCleo|15', 'Ana|20\nAna|35\nCleo|15\n|50', 'Ana|20\nBen|\nCleo|15\nDev|'], answer: 0,
    explain: 'Ana appears twice (two orders), Ben and Dev vanish, and so does order 4.' } },
  { lesson: { title: 'Left join', body: '`A LEFT JOIN B` keeps **every row of A**. Where B has no match, B\'s columns are NULL.\n\nUse it for "all users, with their orders if any".' } },
  { q: { id: 'left', level: 2, type: 'output', prompt: 'How many rows?',
    code: R`SELECT COUNT(*)
FROM users u LEFT JOIN orders o ON o.user_id = u.id;`,
    choices: ['5', '4', '3', '6'], answer: 0,
    explain: 'That\'s Ana twice, Cleo once, plus Ben and Dev with NULL orders. Order 4 still disappears: only the left side is protected.' } },
  { lesson: { title: 'Finding the missing', body: 'An **anti-join** finds rows with no partner: LEFT JOIN, then keep the rows where B\'s key IS NULL. `NOT EXISTS (...)` does the same thing.' } },
  { q: { id: 'anti', level: 2, type: 'fix', prompt: 'List users with no orders (Ben, Dev). Which line 3?',
    code: R`SELECT u.name
FROM users u LEFT JOIN orders o ON o.user_id = u.id
WHERE o.total = 0
ORDER BY u.name;`, line: 3, test: 'Ben\nDev',
    choices: ['WHERE o.id IS NULL', 'WHERE o.id = NULL', 'WHERE o.total < 1', 'WHERE u.id IS NULL'], answer: 0,
    explain: 'The rows the LEFT JOIN made up have NULL in every orders column. Test them with IS NULL, because = NULL is never true.' } },
  { lesson: { title: 'Joins and totals', body: 'Join first, then GROUP BY the left table. Count a column from the right table (`COUNT(o.id)`) so NULL rows count as 0, and wrap sums in `COALESCE(SUM(...), 0)`.' } },
  { q: { id: 'totals', level: 2, type: 'output', prompt: 'What does this return?',
    code: R`SELECT u.name, COALESCE(SUM(o.total), 0)
FROM users u LEFT JOIN orders o ON o.user_id = u.id
GROUP BY u.id ORDER BY u.id;`,
    choices: ['Ana|55\nBen|0\nCleo|15\nDev|0', 'Ana|55\nCleo|15', 'Ana|55\nBen|\nCleo|15\nDev|', 'Ana|20\nBen|0\nCleo|15\nDev|0'], answer: 0,
    explain: 'SUM over only NULLs is NULL, and COALESCE turns it into 0.' } },
] });
})();
