// JavaScript questions. Format and checks: see tools/codequiz/check.js
(() => { const R = String.raw;
QUIZ.pack({ id: 'js', title: 'JavaScript', badge: 'JS', lang: 'js', questions: [
  // ---------------------------------------------------------------- beginner
  { id: 'plus-minus', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`console.log("5" + 3);
console.log("5" - 3);`,
    choices: ['53\n2', '8\n2', '53\nNaN', '8\n8'], answer: 0,
    explain: '+ with a string joins text, so "5" + 3 is "53". - only works on numbers, so "5" is turned into 5 and the result is 2.' },
  { id: 'const', level: 1, type: 'output', prompt: 'What happens?',
    code: R`const n = 1;
n = 2;
console.log(n);`,
    choices: ['2', '1', 'TypeError', 'undefined'], answer: 2,
    explain: 'A const binding can never be reassigned: the second line throws a TypeError. (The value inside a const object or array can still change.)' },
  { id: 'typeof-null', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`console.log(typeof null);`,
    choices: ['null', 'object', 'undefined', 'TypeError'], answer: 1,
    explain: 'A famous bug from the first version of JavaScript, kept forever for compatibility. Check for null with value === null.' },
  { id: 'sum-init', level: 1, type: 'bug', prompt: 'sum([1, 2, 3]) should return 6. Tap the line with the bug.',
    code: R`function sum(nums) {
  let total;
  for (const n of nums) total += n;
  return total;
}`,
    answer: 2, fixed: '  let total = 0;', test: 'if (sum([1, 2, 3]) !== 6) throw new Error();',
    explain: 'total starts as undefined, and undefined + 1 is NaN. Start it at 0.' },
  { id: 'sort-numbers', level: 1, type: 'fix', prompt: 'sortNumbers([3, 1, 10, 2]) should give [1, 2, 3, 10]. Which line 2 fixes it?',
    code: R`function sortNumbers(nums) {
  return nums.sort();
}`, line: 2,
    choices: ['  return nums.sort((a, b) => a - b);', '  return nums.sort((a, b) => b - a);', '  return nums.sort().reverse();', '  return nums.sort((a, b) => String(a) < String(b) ? -1 : 1);'], answer: 0,
    test: 'if (JSON.stringify(sortNumbers([3, 1, 10, 2])) !== "[1,2,3,10]") throw new Error();',
    explain: 'sort() compares items as text by default, so 10 comes before 2. A comparator returning a - b sorts numbers in ascending order.' },
  { id: 'block-scope', level: 1, type: 'output', prompt: 'What does this print?',
    code: R`let x = 1;
{
  let x = 2;
}
console.log(x);`,
    choices: ['1', '2', 'SyntaxError', 'undefined'], answer: 0,
    explain: 'let is block-scoped: the inner x is a different variable that only exists inside the braces.' },
  // ---------------------------------------------------------------- intermediate
  { id: 'map-parseint', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`console.log(["1", "2", "3"].map(parseInt).join(","));`,
    choices: ['1,2,3', '1,NaN,NaN', 'NaN,NaN,NaN', '1,2,NaN'], answer: 1,
    explain: 'map passes (value, index), and parseInt reads the index as the radix: parseInt("2", 1) and parseInt("3", 2) are NaN. Use .map(Number).' },
  { id: 'var-loop', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`var fns = [];
for (var i = 0; i < 3; i++) fns.push(() => i);
console.log(fns.map((f) => f()).join(","));`,
    choices: ['0,1,2', '3,3,3', '2,2,2', '0,0,0'], answer: 1,
    explain: 'var creates one i for the whole function, and every arrow reads it after the loop ends, when it is 3. With let, each loop turn gets its own i and you get 0,1,2.' },
  { id: 'or-nullish', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`console.log(0 || "a", 0 ?? "b");`,
    choices: ['a b', 'a 0', '0 b', '0 0'], answer: 1,
    explain: '|| falls back on any falsy value, including 0 and "". ?? only falls back on null or undefined, so 0 is kept.' },
  { id: 'missing-await', level: 2, type: 'bug', prompt: 'getPrice(id) returns a Promise of a number. total([1, 2]) should be 20. Tap the bug.',
    setup: 'async function getPrice(id) { return 10; }',
    code: R`async function total(ids) {
  let sum = 0;
  for (const id of ids) {
    const price = getPrice(id);
    sum += price;
  }
  return sum;
}`,
    answer: 4, fixed: '    const price = await getPrice(id);', test: 'if (await total([1, 2]) !== 20) throw new Error();',
    explain: 'Without await, price is a Promise, and 0 + Promise gives the text "0[object Promise]". Await it to get the number.' },
  { id: 'shared-defaults', level: 2, type: 'fix', prompt: 'Each call must return a new object and leave DEFAULTS untouched. Which line 2 fixes it?',
    setup: 'const DEFAULTS = { color: "blue", size: 1 };',
    code: R`function withDefaults(opts) {
  const merged = DEFAULTS;
  Object.assign(merged, opts);
  return merged;
}`, line: 2,
    choices: ['  const merged = { ...DEFAULTS };', '  const merged = DEFAULTS.valueOf();', '  const merged = Object.freeze(DEFAULTS);', '  let merged = DEFAULTS;'], answer: 0,
    test: 'const a = withDefaults({ size: 2 }); if (a.size !== 2 || DEFAULTS.size !== 1 || withDefaults({}).size !== 1) throw new Error();',
    explain: 'Assigning an object copies the reference, not the object. Spread makes a new (shallow) copy. valueOf returns the same object, and a frozen object makes Object.assign throw.' },
  { id: 'loose-eq', level: 2, type: 'output', prompt: 'What does this print?',
    code: R`console.log([] == false, [] === false);`,
    choices: ['true false', 'false false', 'true true', 'false true'], answer: 0,
    explain: '== converts both sides: [] becomes "" and then 0, and false becomes 0, so they are equal. === never converts. Prefer ===.' },
  // ---------------------------------------------------------------- advanced
  { id: 'event-loop', level: 3, type: 'output', prompt: 'In what order are the letters printed?',
    code: R`console.log("A");
setTimeout(() => console.log("B"), 0);
Promise.resolve().then(() => console.log("C"));
console.log("D");`,
    choices: ['A\nD\nC\nB', 'A\nB\nC\nD', 'A\nD\nB\nC', 'A\nC\nD\nB'], answer: 0,
    explain: 'Synchronous code runs first (A, D). Then all microtasks, such as promise callbacks (C), run before the next macrotask, such as a timer (B).' },
  { id: 'nan', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`console.log(typeof NaN, NaN === NaN, Object.is(NaN, NaN));`,
    choices: ['number false true', 'NaN false false', 'number true true', 'undefined false true'], answer: 0,
    explain: 'NaN is a number value that is not equal to anything, itself included. Object.is and Number.isNaN treat it sensibly.' },
  { id: 'binary-search', level: 3, type: 'bug', prompt: 'indexOf([1, 3, 5, 7], 7) returns -1. Tap the bug.',
    code: R`function indexOf(sorted, target) {
  let lo = 0, hi = sorted.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (sorted[mid] === target) return mid;
    if (sorted[mid] < target) lo = mid + 1;
    else hi = mid - 1;
  }
  return -1;
}`,
    answer: 3, fixed: '  while (lo <= hi) {',
    test: 'const a = [1, 3, 5, 7]; a.forEach((v, i) => { if (indexOf(a, v) !== i) throw new Error(); }); if (indexOf(a, 4) !== -1 || indexOf([], 1) !== -1) throw new Error();',
    explain: 'hi is inclusive (length - 1), so the range lo..hi still holds one item when lo === hi. Loop while lo <= hi.' },
  { id: 'splice-loop', level: 3, type: 'fix', prompt: 'removeEvens([2, 4, 1, 6, 8, 3]) should give [1, 3]. Which line 2 fixes it?',
    code: R`function removeEvens(nums) {
  for (let i = 0; i < nums.length; i++) {
    if (nums[i] % 2 === 0) nums.splice(i, 1);
  }
  return nums;
}`, line: 2,
    choices: ['  for (let i = nums.length - 1; i >= 0; i--) {', '  for (let i = 1; i < nums.length; i++) {', '  for (let i = 0; i <= nums.length; i++) {', '  for (const i in nums) {'], answer: 0,
    test: 'if (JSON.stringify(removeEvens([2, 4, 1, 6, 8, 3])) !== "[1,3]") throw new Error();',
    explain: 'splice shifts the next item into the current index, which the loop then skips. Walking backwards avoids that (or use filter).' },
  { id: 'key-order', level: 3, type: 'output', prompt: 'What does this print?',
    code: R`const o = { b: 1, 2: "x", a: 2, 1: "y" };
console.log(Object.keys(o).join(","));`,
    choices: ['1,2,b,a', 'b,2,a,1', 'a,b,1,2', '1,2,a,b'], answer: 0,
    explain: 'Integer-like keys always come first, in ascending order. Then the other string keys follow in the order they were added.' },
] });
})();
