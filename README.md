# mortgage-planner

One-page mortgage refinance and rate comparison. A "When does the refi happen?" bar sets the month Rate A hands over to Rate B (0 = both loans start together); a new loan term and closing costs make the refinance honest, and a break-even month shows when the lower rate repays the closing costs. Put two interest rates on the same loan and see the monthly payment, total interest, payoff date, a balance/interest/principal chart and a year-by-year amortization table. Styled after the local `drawdown-planner` page. Live at https://prmichaelsen.github.io/mortgage-planner/.

Open `index.html` in a browser. No build step.

## Tests

    node --test tests/engine.test.mjs
    /mnt/ext/reflection/.venv/bin/python tests/browser_check.py [--shots DIR]

The first checks the payment formula and schedule math (payment at 348,000 over 30 years: about 2,505 at 7.8% and 2,345 at 7.125%). The second loads the page in Chromium and checks the defaults, live updates, that every input and button is at least 16px, no overflow at phone, desktop, ultrawide and portrait sizes in light and dark, and no emoji.

## Publishing

This repo is public and served by GitHub Pages from `main`. Every committed change is pushed to `origin main` after its tests pass, by default, with no separate approval step.

Order for each change:

1. Run both test commands above.
2. Commit.
3. Privacy check (below).
4. `git push origin main`. Never force-push; if a push fails, report the error instead.
5. Load https://prmichaelsen.github.io/mortgage-planner/ (Pages can take a minute or two) and confirm the new change is served.

Privacy check: the files and the diff hold no personal data. Do not push if any of these appear: the originator's or family members' names, the street address, the loan number, the lender's name, or any email address. The exact search terms are in the publishing directive in the reflection repo's worker-001 track, not here, because listing them in a public repo would publish them. The default numbers (348,000, 7.8%, 7.125%) are fine. The only allowed occurrence of the GitHub account name is in this repo's own URLs.
