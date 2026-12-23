// Run: node --test tests/
// Pulls the engine out of index.html (between ENGINE-START and ENGINE-END) and checks the loan math.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const html = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "..", "index.html"), "utf8");
const src = html.split("// ENGINE-START")[1].split("// ENGINE-END")[0];
const { monthlyPayment, amortize, stateAt } = new Function(src + "; return { monthlyPayment, amortize, stateAt };")();

test("payment at 348,000 over 30 years, 7.8% is about 2,505", () => {
  const p = monthlyPayment(348000, 7.8, 30);
  assert.ok(Math.abs(p - 2505) < 1, `got ${p}`);
});
test("payment at 348,000 over 30 years, 7.125% is about 2,345", () => {
  const p = monthlyPayment(348000, 7.125, 30);
  assert.ok(Math.abs(p - 2345) < 1, `got ${p}`);
});
test("payment matches the formula M = P r / (1 - (1+r)^-n) to the cent", () => {
  const r = 7.8 / 1200, n = 360, m = 348000 * r / (1 - Math.pow(1 + r, -n));
  assert.equal(monthlyPayment(348000, 7.8, 30), Math.round(m * 100) / 100);
});
test("a 30-year schedule has 360 months, ends at zero, interest + principal = total paid", () => {
  const s = amortize(348000, 7.8, 30);
  assert.equal(s.months, 360);
  assert.equal(s.rows.at(-1).balance, 0);
  assert.ok(Math.abs(s.totalPrincipal - 348000) < 0.01);
  assert.ok(Math.abs(s.totalPaid - (s.totalInterest + 348000)) < 0.01);
  assert.ok(Math.abs(s.totalInterest - (s.payment * 360 - 348000)) < 5, "interest about payment x 360 minus principal");
});
test("lower rate means lower payment and less interest", () => {
  const a = amortize(348000, 7.8, 30), b = amortize(348000, 7.125, 30);
  assert.ok(b.payment < a.payment && b.totalInterest < a.totalInterest);
});
test("keeping the higher payment at the lower rate pays off sooner and saves interest", () => {
  const a = amortize(348000, 7.8, 30), own = amortize(348000, 7.125, 30);
  const keep = amortize(348000, 7.125, 30, { pay: a.payment });
  assert.ok(keep.months < own.months, `${keep.months} vs ${own.months}`);
  assert.ok(keep.totalInterest < own.totalInterest);
});
test("extra payment shortens the loan", () => {
  assert.ok(amortize(348000, 7.8, 30, { extra: 200 }).months < 360);
});
test("zero rate splits the loan evenly", () => {
  const s = amortize(120000, 0, 10);
  assert.equal(s.months, 120); assert.equal(s.totalInterest, 0); assert.equal(s.payment, 1000);
});
test("stateAt holds the final state after payoff and starts at the full balance", () => {
  const s = amortize(100000, 6, 15);
  assert.equal(stateAt(s, 0).balance, 100000);
  assert.equal(stateAt(s, 9999).balance, 0);
  assert.ok(Math.abs(stateAt(s, 9999).cumP - 100000) < 0.01);
});
