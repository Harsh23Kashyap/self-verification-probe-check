// Turns the LaTeX in MATH-500 questions and answers into plain readable text for display only.
// The saved data and the exported trace card keep the original strings.

const SYMBOLS: Record<string, string> = {
  pi: "π", theta: "θ", alpha: "α", beta: "β", gamma: "γ", delta: "δ", omega: "ω", phi: "φ", psi: "ψ", lambda: "λ",
  mu: "μ", sigma: "σ", infty: "∞", le: "≤", leq: "≤", ge: "≥", geq: "≥", neq: "≠", ne: "≠", cdot: "·", times: "×",
  div: "÷", pm: "±", circ: "°", angle: "∠", triangle: "△", cup: "∪", cap: "∩", in: "∈", to: "→", equiv: "≡",
  perp: "⊥", parallel: "∥", prime: "′", star: "*", dots: "...", ldots: "...", cdots: "...", dotsm: "...", dotsb: "...",
  sum: "Σ", lfloor: "⌊", rfloor: "⌋", lceil: "⌈", rceil: "⌉", quad: " ", qquad: " ", sin: "sin", cos: "cos",
  tan: "tan", cot: "cot", sec: "sec", log: "log", ln: "ln", gcd: "gcd", arcsin: "arcsin", arccos: "arccos",
};
const SUPER: Record<string, string> = { "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", "-": "⁻", "+": "⁺", n: "ⁿ" };

const group = "\\{([^{}]*)\\}";
// compiled once: plainMath runs for every option in the trace list, and rebuilding these on each call was most of its cost
const RX = {
  wrapper: new RegExp(`\\\\(?:text|textbf|mathbf|mathrm|bold|mbox|operatorname|boxed|overline|overrightarrow|underbrace)\\s*${group}`, "g"),
  frac: new RegExp(`\\\\[dc]?frac\\s*${group}\\s*${group}`, "g"),
  binom: new RegExp(`\\\\d?binom\\s*${group}\\s*${group}`, "g"),
  rootN: new RegExp(`\\\\sqrt\\s*\\[([^\\]]*)\\]\\s*${group}`, "g"),
  root: new RegExp(`\\\\sqrt\\s*${group}`, "g"),
  fracLeft: new RegExp(`\\\\[dc]?frac\\s*(\\w)\\s*${group}`, "g"),
  fracRight: new RegExp(`\\\\[dc]?frac\\s*${group}\\s*(\\w)`, "g"),
  sup: new RegExp(`\\^\\s*${group}`, "g"),
  sub: new RegExp(`_\\s*${group}`, "g"),
};
const wrap = (s: string) => (/^[\w.π]+$/.test(s) ? s : `(${s})`);
const sup = (s: string) => ([...s].every((ch) => ch in SUPER) ? [...s].map((ch) => SUPER[ch]).join("") : `^(${s})`);

export function plainMath(input: string): string {
  // a JSON escape in the source turned \f, \b and \v at the start of a command into control characters
  let s = input.replace(/\x0c/g, "\\f").replace(/\x08/g, "\\b").replace(/\x0b/g, "\\v").replace(/\t(?=ext|imes|heta|an|riangle|frac)/g, "\\t")
    .replace(/\n(?=eq|e\b|u\b|ot\b)/g, "\\n").replace(/\r(?=ight|floor|ceil|angle)/g, "\\r");
  s = s.replace(/\$\$?/g, "").replace(/\\\(|\\\)|\\\[|\\\]/g, "");
  s = s.replace(/\\([A-Za-z]+)/g, (m, name) => SYMBOLS[name] ?? m);
  s = s.replace(/\\(left|right|displaystyle|mathop|not|hline)\b\.?/g, "").replace(/\\[,;:! ]/g, " ");
  s = s.replace(/\\begin\{[a-z*]+\}(\{[^}]*\})?|\\end\{[a-z*]+\}/g, " ").replace(/\\\\/g, "; ").replace(/&/g, ", ");
  for (let k = 0; k < 6; k++) {
    const before = s;
    s = s.replace(RX.wrapper, "$1");
    s = s.replace(RX.frac, (_m, a, b) => `${wrap(a.trim())}/${wrap(b.trim())}`);
    s = s.replace(RX.binom, (_m, a, b) => `C(${a}, ${b})`);
    s = s.replace(RX.rootN, (_m, n, a) => `${n}√${wrap(a.trim())}`);
    s = s.replace(RX.root, (_m, a) => `√${wrap(a.trim())}`);
    s = s.replace(RX.fracLeft, (_m, a, b) => `${a}/${wrap(b.trim())}`);
    s = s.replace(RX.fracRight, (_m, a, b) => `${wrap(a.trim())}/${b}`);
    s = s.replace(/\\[dc]?frac\s*(\w)\s*(\w)/g, "$1/$2").replace(/\\sqrt\s*(\w+)/g, "√$1");
    s = s.replace(/\^\s*\{\s*°\s*\}|\^\s*°/g, "°");
    s = s.replace(RX.sup, (_m, a) => sup(a.trim()));
    s = s.replace(RX.sub, (_m, a) => (/^\w+$/.test(a.trim()) ? `_${a.trim()}` : `_(${a.trim()})`));
    if (s === before) break;
  }
  s = s.replace(/\^([0-9n])/g, (_m, a) => SUPER[a]).replace(/\\pmod\s*\{?([^}\s]*)\}?/g, "(mod $1)");
  s = s.replace(/\\([A-Za-z]+)/g, (m, name) => SYMBOLS[name] ?? m).replace(/\\(?=[A-Za-z])/g, "");
  return s.replace(/[{}]/g, "").replace(/\s+([,.;)])/g, "$1").replace(/\(\s+/g, "(").replace(/\s{2,}/g, " ").trim();
}
