# Implementation chronology

On 26 December 2026, internal record 705b37a fixed the protocol. The
initial implementation in 7e1270e recognized a plural field name for
linked subagent trajectories. While checking references before any test
timer extraction, we found that the
[Harbor ATIF specification](https://github.com/harbor-framework/harbor/blob/main/rfcs/0001-trajectory-format.md#observationresultschema)
uses `subagent_trajectory_ref` for a result's array of delegation links.
We added this spelling to the existing whole-session exclusion and a
sixteenth synthetic test. The protocol, estimator and development
aggregate are byte-identical. The revised manifest supersedes the first
implementation for the held-out analysis.
