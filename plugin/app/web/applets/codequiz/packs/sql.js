// SQL questions, run with SQLite. Every question uses the two tables below. Format and checks: see tools/codequiz/check.js
(() => { const R = String.raw;
QUIZ.pack({ id: 'sql', title: 'SQL', badge: 'DB', lang: 'sql',
  setup: R`CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, city TEXT);
INSERT INTO users VALUES (1, 'Ana', 'Paris'), (2, 'Ben', 'Lyon'), (3, 'Cleo', 'Paris'), (4, 'Dev', NULL);
CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, total INTEGER);
INSERT INTO orders VALUES (1, 1, 20), (2, 1, 35), (3, 3, 15), (4, 5, 50);`,
  tables: 'users\nid  name  city\n1   Ana   Paris\n2   Ben   Lyon\n3   Cleo  Paris\n4   Dev   NULL\n\norders\nid  user_id  total\n1   1        20\n2   1        35\n3   3        15\n4   5        50',
  questions: [
  // ---------------------------------------------------------------- beginner
  { id: 'count-where', level: 1, type: 'output', prompt: 'What does this return?',
    code: R`SELECT COUNT(*) FROM users WHERE city = 'Paris';`,
    choices: ['2', '1', '3', '4'], answer: 0,
    explain: 'COUNT(*) counts the rows that pass the WHERE filter: Ana and Cleo.' },
  { id: 'order-limit', level: 1, type: 'output', prompt: 'What does this return?',
    code: R`SELECT name FROM users ORDER BY name DESC LIMIT 1;`,
    choices: ['Dev', 'Ana', 'Cleo', 'Ben'], answer: 0,
    explain: 'DESC sorts from Z to A, and LIMIT 1 keeps the first row.' },
  { id: 'sum', level: 1, type: 'output', prompt: 'What does this return?',
    code: R`SELECT SUM(total) FROM orders;`,
    choices: ['120', '70', '4', '50'], answer: 0,
    explain: 'SUM adds up the column over all rows: 20 + 35 + 15 + 50.' },
  { id: 'is-null', level: 1, type: 'fix', prompt: 'Find the users with no city (should return Dev). Which line 3?',
    code: R`SELECT name
FROM users
WHERE city = NULL;`, line: 3, test: 'Dev',
    choices: ['WHERE city IS NULL;', 'WHERE city == NULL;', "WHERE city = '';", 'WHERE NOT city;'], answer: 0,
    explain: 'NULL means "unknown", and comparing anything with it gives unknown, never true. Use IS NULL or IS NOT NULL.' },
  { id: 'like', level: 1, type: 'output', prompt: 'What does this return?',
    code: R`SELECT COUNT(*) FROM users WHERE name LIKE '%e%';`,
    choices: ['3', '1', '2', '4'], answer: 0,
    explain: '% matches any run of characters, so this finds names containing an e: Ben, Cleo and Dev.' },
  // ---------------------------------------------------------------- intermediate
  { id: 'count-column', level: 2, type: 'output', prompt: 'What does this return?',
    code: R`SELECT COUNT(city) FROM users;`,
    choices: ['3', '4', '2', 'NULL'], answer: 0,
    explain: 'COUNT(column) skips NULLs. COUNT(*) counts rows.' },
  { id: 'not-equal-null', level: 2, type: 'output', prompt: 'What does this return?',
    code: R`SELECT COUNT(*) FROM users WHERE city != 'Paris';`,
    choices: ['1', '2', '0', '4'], answer: 0,
    explain: 'Only Ben. For Dev, NULL != \'Paris\' is unknown, so the row is filtered out. Add OR city IS NULL to include it.' },
  { id: 'inner-join', level: 2, type: 'output', prompt: 'What does this return?',
    code: R`SELECT COUNT(*)
FROM users u JOIN orders o ON o.user_id = u.id;`,
    choices: ['3', '4', '2', '16'], answer: 0,
    explain: 'An inner join keeps only the pairs that match. Order 4 belongs to user 5, who doesn\'t exist, so it drops out.' },
  { id: 'left-join', level: 2, type: 'output', prompt: 'What does this return?',
    code: R`SELECT u.name, COUNT(o.id)
FROM users u LEFT JOIN orders o ON o.user_id = u.id
GROUP BY u.id ORDER BY u.id;`,
    choices: ['Ana|2\nBen|0\nCleo|1\nDev|0', 'Ana|2\nCleo|1', 'Ana|2\nBen|1\nCleo|1\nDev|1', 'Ana|1\nBen|0\nCleo|1\nDev|0'], answer: 0,
    explain: 'A LEFT JOIN keeps every user and fills in NULLs where there is no order. COUNT(o.id) skips those NULLs. COUNT(*) would give 1.' },
  { id: 'having', level: 2, type: 'fix', prompt: 'Show the buyers who spent more than 30 in total. Which line 4?',
    code: R`SELECT user_id, SUM(total) AS spent
FROM orders
GROUP BY user_id
WHERE spent > 30;`, line: 4, test: '1|55\n5|50',
    choices: ['HAVING SUM(total) > 30;', 'WHERE SUM(total) > 30;', 'AND spent > 30;', 'LIMIT 30;'], answer: 0,
    explain: 'WHERE filters rows before grouping, and HAVING filters groups after. Aggregates belong in HAVING.' },
  // ---------------------------------------------------------------- advanced
  { id: 'not-in-null', level: 3, type: 'output', prompt: 'What does this return?',
    code: R`SELECT COUNT(*) FROM users WHERE city NOT IN ('Lyon', NULL);`,
    choices: ['0', '2', '3', '1'], answer: 0,
    explain: 'x NOT IN (a, NULL) means x != a AND x != NULL, and the second part is never true. A NULL in a NOT IN list (or subquery) matches nothing.' },
  { id: 'not-exists', level: 3, type: 'output', prompt: 'Who has never ordered?',
    code: R`SELECT name FROM users u
WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.user_id = u.id)
ORDER BY name;`,
    choices: ['Ben\nDev', 'Ben', 'Dev', 'Ben\nCleo\nDev'], answer: 0,
    explain: 'NOT EXISTS is the NULL-safe way to find missing matches (an anti-join).' },
  { id: 'window', level: 3, type: 'output', prompt: 'What does this return?',
    code: R`SELECT id, SUM(total) OVER (ORDER BY id) FROM orders;`,
    choices: ['1|20\n2|55\n3|70\n4|120', '1|120\n2|120\n3|120\n4|120', '1|20\n2|35\n3|15\n4|50', '4|120'], answer: 0,
    explain: 'A window function computes over related rows without merging them. With ORDER BY, SUM gives a running total.' },
  { id: 'avg-join', level: 3, type: 'output', prompt: 'What does this return?',
    code: R`SELECT AVG(total)
FROM orders o JOIN users u ON u.id = o.user_id;`,
    choices: ['23.3333333333333', '30.0', '40.0', '23'], answer: 0,
    explain: 'The join drops order 4 (no user 5), leaving (20 + 35 + 15) / 3. AVG returns a float.' },
  { id: 'left-join-filter', level: 3, type: 'fix', prompt: 'Every user should be listed, with only their orders over 30. Which line 3?',
    code: R`SELECT u.name, o.total
FROM users u
LEFT JOIN orders o ON o.user_id = u.id WHERE o.total > 30
ORDER BY u.name;`, line: 3, test: 'Ana|35\nBen|\nCleo|\nDev|',
    choices: ['LEFT JOIN orders o ON o.user_id = u.id AND o.total > 30', 'JOIN orders o ON o.user_id = u.id AND o.total > 30', 'LEFT JOIN orders o ON o.user_id = u.id WHERE o.total > 30 OR o.total IS NULL'], answer: 0,
    explain: 'WHERE runs after the join and drops the NULL rows a LEFT JOIN added, which turns it into an inner join. Put the condition in ON instead.' },
] });
})();
