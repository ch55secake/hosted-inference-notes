# Running the model on a separate GPU

The decision to move inference to a Google Colab runtime followed
paper 16 and the development checks for papers 19 and 20. The
[ranking study protocol](../research-ranking/protocol.md), the
[time comparison](../research-draft/live.md) and the
[feedback study](../research-retry/live.md) were already fixed.
No evaluation reply on those new calls was available at the time.
The host and the GPU machine have different roles. The CUDA timings
belong to the GPU runtime on which each complete comparison ran.
They cannot be pooled with earlier Apple silicon times. Model weights,
tokenizers and exact input messages stay pinned. Differences in kernels
can change greedy decisions.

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
