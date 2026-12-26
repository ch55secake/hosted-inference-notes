# Time allocation for the local comparisons

26 December 2026 UTC. The local machine runs one inference at a time.
The [earlier designs](../research-sensitivity/README.md) and all files
before this resource decision are in Git revision
`7747ccf55220f468bd5343f070a48ed69dbe7e11`. We have completed the
7B first pass, budget pass and shadow pass for paper 18. The second
model is still in its first pass. We know which 218 first replies
failed the four visible examples on 7B. No reserved grades, local
ranking calls, held-out decoder comparisons or new paired feedback
trials are available. Pilot results are already public within the
collection.

## Allocation fixed before evaluation

Complete both original paper 18 cohorts. Keep **every primary case,
method, threshold and endpoint** in papers 17, 19, 20 and 21. Run the
primary 201-issue ranking comparison first, then the feedback study
and then the 192-context next-action comparison. We allocate the
remaining device time to the second model as follows.

* **17.** Reserve the remaining device time for the other primary
  experiments. The 804-call second-model check would itself require
  about 20 minutes on the available hardware. We omit this transfer
  independently of all scores. The [earlier 23-minute rule](../research-ranking/resources.md)
  states a necessary condition for starting it.
* **20 and 21.** Use the first 24 failed replies in the original
  digest order on the second model. The design allowed up to 96.
  The initial implementation took 96 where available. Only the
  cap, the corresponding sampler test and the replay's size check
  change. Keep the other retries unobserved and bound their
  outcomes. The transfer is descriptive.
* **19.** Make the second-model sample a function of the UTC
  modification time of the completed 7B timing journal. At or before
  05:09 take 192 contexts, through 05:13 take 128, through 05:17 take
  64, through 05:19 take 32, through 05:20 take 16 and later take
  none. Each cutoff is at second zero. Use the first contexts in
  the already fixed acquisition order, retaining all four methods
  on each. Write a [receipt](allocation.py) of the time and file
  digest before looking at the timing contrasts. The 4B pilot took
  about 3.5 seconds per context. These steps reserve time to close
  and check the study. Keep any shortened transfer separate from
  the primary comparison. Never extend or shorten a cohort for
  a measured outcome.

The amendment changes only the available secondary sample sizes.
The local counter checks a full journal against the selected
prefix. The sensitivity checker independently requires the same
number of records. Neither threshold selection nor the serializer
is reopened. Use the published receipt when replicating the 4B
next-action sample, regardless of a new machine's date.
