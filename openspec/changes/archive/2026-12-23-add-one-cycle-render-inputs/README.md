# add-one-cycle-render-inputs

A base without `.kb-onboard.json` refreshes its instruction files in one plan-and-approve cycle: `plan --values FILE` takes the render inputs from a file outside the base, the decisions' `take` writes the proposals the owner accepts, and nothing in the base changes before the plan is approved (question Q1 of the plan review of `fix-upgrade-trial-findings`); merged in PR #50 and released in 0.7.0
