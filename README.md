# mortgage-planner

One-page mortgage refinance and rate comparison. A "When does the refi happen?" bar sets the month Rate A hands over to Rate B (0 = both loans start together); a new loan term and closing costs make the refinance honest, and a break-even month shows when the lower rate repays the closing costs. Put two interest rates on the same loan and see the monthly payment, total interest, payoff date, a balance/interest/principal chart and a year-by-year amortization table. Styled after the local `drawdown-planner` page. Live at https://prmichaelsen.github.io/mortgage-planner/.

Open `index.html` in a browser. No build step.

## Tests

    node --test tests/engine.test.mjs
    /mnt/ext/reflection/.venv/bin/python tests/browser_check.py [--shots DIR]

The first checks the payment formula and schedule math (payment at 348,000 over 30 years: about 2,505 at 7.8% and 2,345 at 7.125%). The second loads the page in Chromium and checks the defaults, live updates, that every input and button is at least 16px, no overflow at phone, desktop, ultrawide and portrait sizes in light and dark, and no emoji.
