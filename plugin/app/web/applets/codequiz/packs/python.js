// Python questions. Format and checks: see tools/codequiz/check.js
(() => { const R = String.raw;
QUIZ.pack({ id: 'python', title: 'Python', badge: 'Py', lang: 'python', questions: [
  // ---------------------------------------------------------------- beginner
  { id: 'division', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`print(7 // 2, 7 / 2, 7 % 2)`,
    choices: ['3 3.5 1', '3.5 3.5 1', '3 3 1', '3 3.5 0'], answer: 0,
    explain: '// is floor division, / always gives a float, and % is the remainder.' },
  { id: 'alias', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`x = [1, 2, 3]
y = x
y.append(4)
print(len(x))`,
    choices: ['3', '4', 'Error', '7'], answer: 1,
    explain: 'y = x makes y another name for the same list, not a copy. Use x.copy() or list(x) for a copy.' },
  { id: 'repeat', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`print("ab" * 3)`,
    choices: ['ababab', 'ab3', 'TypeError', 'ab ab ab'], answer: 0,
    explain: 'Multiplying a string (or list) by an int repeats it.' },
  { id: 'return-indent', level: 1, type: 'bug', prompt: 'average([2, 4, 6]) should be 4. Tap the bug.',
    code: R`def average(nums):
    total = 0
    for n in nums:
        total += n
        return total / len(nums)`,
    answer: 5, fixed: '    return total / len(nums)', test: 'assert average([2, 4, 6]) == 4',
    explain: 'The return is indented into the loop, so the function returns after the first number. Indentation is the structure in Python.' },
  { id: 'countdown', level: 1, type: 'fix', prompt: 'countdown(3) should return [3, 2, 1]. Which line 2 is right?',
    code: R`def countdown(n):
    return list(range(n, 0))`, line: 2,
    choices: ['    return list(range(n, 0, -1))', '    return list(range(n, -1, -1))', '    return list(range(0, n))[::-1]', '    return list(reversed(range(n)))'], answer: 0,
    test: 'assert countdown(3) == [3, 2, 1]',
    explain: 'range stops before its end value and counts up by default. range(n, 0, -1) counts down and stops before 0.' },
  { id: 'truthy', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`print(bool(""), bool("0"), bool([]))`,
    choices: ['False True False', 'False False False', 'True True False', 'False True True'], answer: 0,
    explain: 'Empty strings and containers are falsy. "0" is a non-empty string, so it is truthy.' },
  // ---------------------------------------------------------------- intermediate
  { id: 'mutable-default', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`def add_item(item, items=[]):
    items.append(item)
    return items

add_item("a")
print(add_item("b"))`,
    choices: ["['a', 'b']", "['b']", "['a']", 'TypeError'], answer: 0,
    explain: 'A default value is created once, when the function is defined, so every call shares the same list. Use items=None and create the list inside.' },
  { id: 'comprehension', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`print([i * i for i in range(5) if i % 2])`,
    choices: ['[1, 9]', '[0, 4, 16]', '[1, 4, 9]', '[0, 1, 4, 9, 16]'], answer: 0,
    explain: 'i % 2 is truthy for odd i, so only 1 and 3 are kept, and their squares are 1 and 9.' },
  { id: 'is-eq', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`a = [1, 2]
b = [1, 2]
print(a == b, a is b)`,
    choices: ['True False', 'True True', 'False False', 'False True'], answer: 0,
    explain: '== compares values, and "is" checks whether both are the same object. Use "is" only for None, True and False.' },
  { id: 'dict-mutate', level: 2, type: 'bug', prompt: 'drop_empty should remove keys with falsy values. It crashes. Tap the bug.',
    code: R`def drop_empty(d):
    for k in d:
        if not d[k]:
            del d[k]
    return d`,
    answer: 2, fixed: '    for k in list(d):', test: 'assert drop_empty({"a": 1, "b": 0, "c": 2}) == {"a": 1, "c": 2}',
    explain: 'Changing a dict while looping over it raises "RuntimeError: dictionary changed size during iteration". Loop over a copy of the keys.' },
  { id: 'late-binding', level: 2, type: 'fix', prompt: '[f(10) for f in make_adders()] should be [10, 11, 12]. Which line 2 fixes it?',
    code: R`def make_adders():
    return [lambda x: x + i for i in range(3)]`, line: 2,
    choices: ['    return [lambda x, i=i: x + i for i in range(3)]', '    return [(lambda x: x + i) for i in range(3)]', '    return [lambda x: x + i for i in list(range(3))]', '    return list(lambda x: x + i for i in range(3))'], answer: 0,
    test: 'assert [f(10) for f in make_adders()] == [10, 11, 12]',
    explain: 'A lambda looks up i when it is called, and by then the loop has finished with i = 2. A default argument (i=i) captures the value at creation time.' },
  { id: 'sort-case', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`print(sorted(["b", "A", "c"]))`,
    choices: ["['A', 'b', 'c']", "['b', 'A', 'c']", "['b', 'c', 'A']", "['A', 'c', 'b']"], answer: 0,
    explain: 'Strings sort by code point, and every uppercase letter comes before every lowercase one. Here that happens to look alphabetical. For a case-insensitive sort, use key=str.lower.' },
  // ---------------------------------------------------------------- advanced
  { id: 'rounding', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`print(0.1 + 0.2 == 0.3, round(2.5), round(3.5))`,
    choices: ['False 2 4', 'False 3 4', 'True 2 4', 'False 3 3'], answer: 0,
    explain: 'Floats are binary approximations, so compare them with math.isclose. round() uses banker\'s rounding: halves go to the even neighbour.' },
  { id: 'generator-once', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`nums = (n * 2 for n in range(3))
print(sum(nums), sum(nums))`,
    choices: ['6 0', '6 6', '0 0', 'TypeError'], answer: 0,
    explain: 'A generator can be consumed only once. The second sum gets nothing and returns 0.' },
  { id: 'class-attr', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`class Bag:
    items = []
    def add(self, x):
        self.items.append(x)

a, b = Bag(), Bag()
a.add(1)
print(b.items)`,
    choices: ['[1]', '[]', 'AttributeError', 'None'], answer: 0,
    explain: 'items is a class attribute, so every instance shares one list. Create it in __init__ (self.items = []).' },
  { id: 'grid-alias', level: 3, type: 'bug', prompt: 'Setting g[0][0] = 1 also changes g[1][0]. Tap the bug.',
    code: R`def make_grid(n):
    row = [0] * n
    return [row] * n`,
    answer: 3, fixed: '    return [[0] * n for _ in range(n)]', test: 'g = make_grid(2)\ng[0][0] = 1\nassert g[1][0] == 0',
    explain: '[row] * n is a list of n references to the same row. Build a new row for each index with a comprehension.' },
  { id: 'sort-key', level: 3, type: 'fix', prompt: 'Sort by age, with ties broken by name. Which line 2 does it?',
    code: R`def by_age_then_name(people):
    return sorted(people, key=lambda p: p["age"])`, line: 2,
    choices: ['    return sorted(people, key=lambda p: (p["age"], p["name"]))', '    return sorted(people, key=lambda p: p["age"] + p["name"])', '    return sorted(people, key=lambda p: [p["name"], p["age"]])', '    return sorted(people, key=lambda p: p["age"] and p["name"])'], answer: 0,
    test: 'ps = [{"name": "Cy", "age": 30}, {"name": "Al", "age": 30}, {"name": "Bo", "age": 25}]\nassert [p["name"] for p in by_age_then_name(ps)] == ["Bo", "Al", "Cy"]',
    explain: 'Tuples compare item by item, so a (primary, secondary) key gives a multi-level sort.' },
  { id: 'star-sep', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`print(*map(len, ["a", "bb", ""]), sep="-")`,
    choices: ['1-2-0', '[1, 2, 0]', '1 2 0', '<map object>'], answer: 0,
    explain: '* unpacks the map into separate arguments, and sep joins them.' },
] });
})();
