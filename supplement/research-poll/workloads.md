# Additional local workload

Chosen after scoring the archive and while the six authored schedules were
running. This comparison uses ordinary local research checks, including
programs that stream intermediate progress. We have run these checks before.
Their approximate duration and output size are known. No workload selection
based on a waiting-policy result. This set describes our own workflow.

Run each of the following nine commands once per mode in each of three
randomized complete blocks using the current interpreter with user packages,
environment overrides and bytecode writes disabled. The four verification
programs and ledger loader cover the independent study components. The other
four are the paper 30 computation, exact recount, identity and turn checks.

* research-frontier/identity.py
* research-frontier/turns.py
* research-frontier/estimate.py test
* research-frontier/recount.py test
* research-frontier/verify.py
* research-claude-bench/loader.py --split all
* research-transfer/verify.py
* research-parallel/verify.py
* research-claude-sources/verify.py

Use a one-second ordinary yield and a ten-second hard wait, with the same
ten-second boundary for all three modes. Extend only if the normal yield
would return no bytes, or always in the long mode. After an initial return
at one second, collect the remaining nine seconds in one poll, then collect
in ten-second intervals as necessary. A timeout may return partial data.
Each receipt is charged to the caller. No simulated think time or added
model charge. No model request or third-party network access. Run ordinary
buffered Python without forcing flushes. Compare return statuses and both
output byte streams. The full verification driver emits a unittest runtime
on standard error. Retain the raw digest and a separate comparison that
normalizes just this number. All other output must match byte for byte.

Report the number of receipts, silent timeouts, first data or completion
latency, total elapsed time and any deadline overshoot. Do not treat elapsed
time differences between repeated command invocations as caused by the
waiter. These measurements compare process interactions at a fixed interface.
