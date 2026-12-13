import type { SupportedLanguage } from "./types";

export const SAMPLE_SOLUTIONS: Record<string, Partial<Record<SupportedLanguage, string>>> = {
  "two-sum": {
    python: `import sys

def solve() -> None:
    data = list(map(int, sys.stdin.read().split()))
    if not data:
        return
    n = data[0]
    nums = data[1:1 + n]
    target = data[1 + n]
    seen = {}
    for i, val in enumerate(nums):
        need = target - val
        if need in seen:
            print(f"{seen[need]} {i}")
            return
        seen[val] = i

if __name__ == "__main__":
    solve()
`,
    javascript: `const fs = require('fs');
const data = fs.readFileSync(0, 'utf8').trim().split(/\\s+/).map(Number);
const n = data[0], nums = data.slice(1, 1 + n), target = data[1 + n];
const seen = new Map();
for (let i = 0; i < n; i++) {
  const need = target - nums[i];
  if (seen.has(need)) {
    console.log(\`\${seen.get(need)} \${i}\`);
    break;
  }
  seen.set(nums[i], i);
}
`,
    java: `import java.util.*;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        int n = sc.nextInt();
        int[] nums = new int[n];
        for (int i = 0; i < n; i++) nums[i] = sc.nextInt();
        int target = sc.nextInt();
        Map<Integer, Integer> seen = new HashMap<>();
        for (int i = 0; i < n; i++) {
            int need = target - nums[i];
            if (seen.containsKey(need)) {
                System.out.println(seen.get(need) + " " + i);
                return;
            }
            seen.put(nums[i], i);
        }
    }
}
`,
  },
  "valid-parentheses": {
    python: `import sys

s = sys.stdin.read().strip()
pairs = {')': '(', ']': '[', '}': '{'}
stack = []
ok = True
for ch in s:
    if ch in '([{':
        stack.append(ch)
    elif not stack or stack.pop() != pairs.get(ch):
        ok = False
        break
print('true' if ok and not stack else 'false')
`,
    javascript: `const fs = require('fs');
const s = fs.readFileSync(0, 'utf8').trim();
const pairs = { ')': '(', ']': '[', '}': '{' };
const stack = [];
let ok = true;
for (const ch of s) {
  if (ch === '(' || ch === '[' || ch === '{') stack.push(ch);
  else if (!stack.length || stack.pop() !== pairs[ch]) { ok = false; break; }
}
console.log(ok && stack.length === 0 ? 'true' : 'false');
`,
  },
  "binary-search": {
    python: `import sys

tokens = list(map(int, sys.stdin.read().split()))
n = tokens[0]
nums = tokens[1:1 + n]
target = tokens[1 + n]
lo, hi, ans = 0, n - 1, -1
while lo <= hi:
    mid = (lo + hi) // 2
    if nums[mid] == target:
        ans = mid
        break
    if nums[mid] < target:
        lo = mid + 1
    else:
        hi = mid - 1
print(ans)
`,
  },
  "climbing-stairs": {
    python: `import sys

n = int(sys.stdin.read().strip())
a, b = 1, 1
for _ in range(n - 1):
    a, b = b, a + b
print(b)
`,
  },
};
