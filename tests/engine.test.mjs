// Run: node --test tests/
// Pulls the engine out of index.html (between ENGINE-START and ENGINE-END) and checks the loan math.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const html = readFileSync(join(dirname(fileURLToPath(import.meta.url)), "..", "index.html"), "utf8");
const src = html.split("// ENGINE-START")[1].split("// ENGINE-END")[0];
const { monthlyPayment, amortize, stateAt, calculateRefinanceAmortization } = new Function(src + "; return { monthlyPayment, amortize, stateAt, calculateRefinanceAmortization };")();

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

// ---- Refinance: Rate A to the offset month, then Rate B on the remaining balance ----
const base = { P: 348000, rA: 7.8, rB: 7.125, yrs: 30, ext: 0, offset: 0, newYrs: 30, closing: 0, keep: false };
const calc = o => calculateRefinanceAmortization({ ...base, ...o });

test("offset 0 and no closing costs gives today's two payments", () => {
  const d = calc({});
  assert.ok(Math.abs(d.A.payment - 2505) < 1 && Math.abs(d.B.payment - 2345) < 1, `${d.A.payment} ${d.B.payment}`);
  const old = amortize(348000, 7.125, 30);
  assert.equal(d.B.months, old.months);
  assert.ok(Math.abs(d.B.totalInterest - old.totalInterest) < 0.01);
});
test("offset 5 years: refinanced balance equals Rate A's balance after month 60", () => {
  const d = calc({ offset: 60 });
  const a60 = stateAt(d.A, 60).balance;
  assert.ok(Math.abs(d.refiBalance - a60) < 0.005, `${d.refiBalance} vs ${a60}`);
  assert.ok(Math.abs(stateAt(d.B, 60).balance - a60) < 0.005, "balance is continuous at the offset");
  assert.equal(stateAt(d.B, 30).cumI, stateAt(d.A, 30).cumI, "path follows Rate A before the offset");
});
test("refinance path counts the interest paid on A before the offset", () => {
  const d = calc({ offset: 60 });
  const tail = amortize(d.refiBalance, 7.125, 30);
  assert.ok(Math.abs(d.B.totalInterest - (stateAt(d.A, 60).cumI + tail.totalInterest)) < 0.01);
  assert.equal(d.B.months, 60 + tail.months);
  assert.ok(Math.abs(d.B.totalPaid - (d.B.totalInterest + 348000)) < 0.01, "principal repaid is the whole loan");
});
test("new payment is the payment on the remaining balance at Rate B over the new term", () => {
  const d = calc({ offset: 60, newYrs: 25 });
  assert.equal(d.B.payment, monthlyPayment(d.refiBalance, 7.125, 25));
  assert.equal(d.B.months, 60 + 300);
});
test("closing costs are rolled into the new balance", () => {
  const d = calc({ offset: 60, closing: 6000 });
  assert.ok(Math.abs(d.refiBalance - (stateAt(d.A, 60).balance + 6000)) < 0.005);
  assert.ok(Math.abs(stateAt(d.B, 61).cumP - stateAt(d.B, 60).cumP) > 0);
  assert.ok(d.B.totalPaid > calc({ offset: 60 }).B.totalPaid);
});
test("break-even month appears only when closing costs are above zero and is after the offset", () => {
  assert.equal(calc({ offset: 60 }).breakEven, null);
  const d = calc({ offset: 60, closing: 6000 });
  assert.ok(d.breakEven > 60 && d.breakEven < 360, `${d.breakEven}`);
  // at the break-even month interest so far plus closing costs is no more than keeping A; the month before it has cost more
  const cost = (s, m, cc) => stateAt(s, m).cumI + cc;
  assert.ok(cost(d.B, d.breakEven, 6000) <= cost(d.A, d.breakEven, 0) + 1e-6);
  assert.ok(cost(d.B, d.breakEven - 1, 6000) > cost(d.A, d.breakEven - 1, 0));
});
test("closing costs that the lower rate never repays give no break-even", () => {
  assert.equal(calc({ offset: 60, closing: 400000 }).breakEven, "never");
});
test("keeping the old payment after the refinance pays off sooner than the new payment", () => {
  const own = calc({ offset: 60 }), keep = calc({ offset: 60, keep: true });
  assert.ok(keep.B.months < own.B.months);
  assert.ok(Math.abs(keep.Bown.payment - own.B.payment) < 1e-9);
  assert.ok(keep.gap > 0);
});
test("offset at the end of the loan changes nothing", () => {
  const d = calc({ offset: 360 });
  assert.equal(d.B.months, d.A.months);
  assert.ok(Math.abs(d.B.totalInterest - d.A.totalInterest) < 0.01);
});
test("offset after Rate A is paid off early is the same as keeping Rate A", () => {
  const d = calc({ offset: 300, ext: 1500 });
  assert.ok(d.A.months < 300);
  assert.ok(Math.abs(d.B.totalInterest - d.A.totalInterest) < 0.01);
});
