# Running the model on a separate GPU

## Which runs used this setup?

We tried a Tesla T4 after paper 16 and the development checks for
papers 19 and 20. The [ranking protocol](../research-ranking/protocol.md),
[time comparison](../research-draft/live.md) and
[feedback study](../research-retry/live.md) were already fixed.
For a speed check we measured eight 7B requests covering the first two
issues in the ranking schedule. These took **132.585 seconds** in total.
See the [device record](pilot-device.json), [timings](pilot-times.json)
and [check against the fixed prompt schedule](check_pilot.py). Run
`python3 -B check_pilot.py` here to reproduce the total. No CUDA
predictions were scored. We stopped the pilot because of the time
required to run the whole comparison. The two issues remain in the
planned cohort and start again from fresh contexts on Apple silicon.

All primary comparisons use the same local hardware within each study.
We exclude all pilot requests from their estimates. Differences in
kernels can affect both greedy replies and timing. The instructions
below preserve the separate CUDA setup for reproduction of the pilot.

The [staged routing design](phases.md) for paper 18 works with both
roles on the same machine. We used its host and inference processes
locally. This preserved the [384 decisions](routing.json) recorded before
any model reply. The [reconstruction steps](../research-gate/reproduce.md)
give the exact sequence. The procedures for papers 19 and 20 remain
the ones in their respective local protocols.

## Selecting a location

[bundle.py](bundle.py) checks both the original study manifest and
the four private packet hashes on the host, then uses an explicit
list of required files. It sends only the two question sets, their
frozen input fingerprints, public experiment code and dependency
information. Reference patch rows, target packets and outcomes stay
on the host. For each file used by the generator the reduced
manifest repeats the corresponding original hash. The unmodified
generator consults this subset during inference. The independent
[verification pass](../research-ranking/verify_ranks.py) uses the
complete original manifest on the host.

With the packets reconstructed as in the [ranking guide](../research-ranking/reproduce.md),
run the following command here. It only creates a local ZIP.
The ZIP contains public issue text and repository files under their
original terms. Keep these research inputs outside the Git repository.

```sh
python3 -B bundle.py "$work" "$work/ranking.zip"
```

Use a fresh scratch directory on a Linux NVIDIA runtime. Confirm the
archive digest before extracting it. No mounted drive, account tokens
or project checkout are needed by the inference processes. Python
3.13.15 and the MLX CUDA backend are installed in a separate environment.
The lock files correspond to the original package versions with
`mlx-metal` replaced by the matching CUDA extra. They were resolved
with uv 0.12.5 for x86-64 Linux and glibc 2.39. The [installer](setup_vm.py)
checks GPU capability, pins the packages with hashes and downloads both
public model snapshots with the original file checks. The following
commands run inside the extracted directory on that machine. Running
them consumes resources.

```sh
python3 -B research-colab/runner.py audit
python3 -B research-colab/setup_vm.py
env/bin/python -u -B research-colab/runner.py 7
env/bin/python -u -B research-colab/runner.py 4
```

The [runner](runner.py) checks that MLX has selected the GPU and records
the device, driver and versions. It verifies the model before each launch
and again on a complete prefix of each live answer log. It passes the
same paths to the generator throughout a run. If a run needs resumption,
keep its complete journal, environment and exact same model. The
`--resume` flag rechecks the saved records. Collect `output/` and check
the raw journal digests on the host. Finish with the original reader
and offline scoring steps. Keep raw replies and model files outside
the supplement. Release the runtime when finished.
