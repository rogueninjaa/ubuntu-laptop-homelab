# How the audit works

```mermaid
flowchart TB
    subgraph client["Workstation"]
        shell["collect.sh"] --> cli["audit.py CLI"]
        policy["Per-alias policy"] --> cli
        policy --> health
        policy --> diff
        timer["Optional systemd timer"] -->|check| cli
        cli -->|collect or check| transport["OpenSSH client"]
        cli -->|report, health or diff| loadDoc["Read saved JSON"]
        loadDoc --> validate["inventory.py · validate v1"]
        validate -->|save capture| store["Private JSON files"]
        store -->|previous or approved| loadDoc
        validate -->|one snapshot| health["rules.py · health"]
        validate -->|two snapshots| diff["rules.py · changes"]
        validate --> md["Markdown inventory"]
        health --> findings["Text or JSON findings"]
        diff --> findings
        findings -. check with notify .-> counts["Aggregate alert counts"]
    end
    subgraph remote["Ubuntu server"]
        probe["probe.py via Python standard input"] --> sources["Linux files and read-only commands"]
        sources --> response["JSON response"]
    end
    transport -->|SSH| probe
    response -->|SSH stdout| validate
    counts -. HTTPS .-> ntfy["Optional ntfy endpoint"]
```

[collect.sh](../../collect.sh) forwards arguments to [audit.py](../../audit.py). The CLI resolves policy by alias and streams [probe.py](../../probe.py) to `python3 -I -B -`. The flags isolate imports, suppress bytecode writes and read code from stdin. Disabled probe names come from the schema. The workstation finishes the envelope with the alias and UTC timestamp. [inventory.py](../../inventory.py) validates and renders it. [rules.py](../../rules.py) operates on data without SSH.

## Decisions I had to make

| Problem | Choice and benefit | Trade-off |
| --- | --- | --- |
| Limited resources on the server | Reuse SSH for each capture. One local copy of the probe stays current. | Both ends need Python and the host must be reachable. Sequential reads are not simultaneous. |
| Existing shell commands and a growing data model | Keep the POSIX shell entry point. Use Python’s standard library for parsing, subprocesses and tests. | Linux file locking and Ubuntu command output still limit portability. |
| Reports change format | Validate a versioned JSON record before analysis. Render Markdown from that record. | A strict schema needs explicit migration when shapes change. |
| A failed command can look like an empty list | Keep availability with every reading. Required gaps warn, optional gaps inform, disabled checks skip. | Less coverage can hide drift. A valid file can be incomplete. |
| A failure may predate an update | Evaluate current health separately from transitions. Set severity and resource thresholds per host. | A persistent issue can generate repeated alerts. Bad thresholds create noise. |
| Routine changes versus approved state | Rolling history highlights the latest transition. A separate reviewed baseline keeps deviations visible. | Rolling comparisons can normalize drift. Fixed baselines need review after intended changes. |
| A remote audit crosses a trust boundary | Pin known host keys, disable forwarding, use ordinary account access and leave repairs to the operator. | First use needs independent verification. Some readings remain unknown and repairs take manual work. |
| Real snapshots reveal network details | Keep captures private and test with synthetic files and mocked transports. | Offline tests are repeatable but cannot prove a real router, SSH login or notification path works. |

## Failure boundaries

A failed SSH connection cannot produce a new snapshot. A malformed response can invalidate the whole capture. A single inaccessible reading can still leave the other readings useful. Each saved file is published by rename, so a reader never needs to consume a half-written file. Saving JSON and Markdown together is not a single transaction.

[Command reference](../../AUDIT.md) · [Schema](inventory-schema.md) · [Security model](../security/security-model.md)
