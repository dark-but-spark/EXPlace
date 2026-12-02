# OpenROAD-flow — vendored, pinned, not tracked on `cjy-test`

`OpenROAD-flow/` is a **third-party plugin tree**: it is the OpenROAD-flow copy that the
original EXPlace authors vendored inside `lamda-bbo/EXPlace`. It is 264 MB (639 files) of
which **13 files (~18 KB) are ours**. Tracking it on the working branch made every clone
heavy and every Tier-2 run leave a giant diff, so from 2026-12-02 it is **ignored** and
restored on demand.

## What we actually changed (the only EXPlace-specific part)

Everything else is byte-identical to upstream. Verified 2026-12-02 against
`lamda-bbo/EXPlace@d5d534a:OpenROAD-flow` (639 files, 0 additions, 0 deletions, 13 edits):

| file | why |
|---|---|
| `designs/nangate45/{ariane133,ariane136,black_parrot,bp_be_top,bp_fe_top,swerv_wrapper}/config_EXPlace.mk` | per-design flow knobs for the EXPlace placement handoff (CORE_AREA inset, routing layer adjustment, stage skips) |
| `designs/nangate45/<same designs>/own_pdn.tcl` | PDN script that tolerates the EXPlace macro placement |
| `scripts/write_ref_sdc.tcl` | reference SDC written from the EXPlace output instead of the default flow |

Copies of these 13 files live in this directory so the overlay is readable/versioned here
even though the parent tree is ignored.

## Where the restorable tree comes from

A dedicated branch in the same repository holds the pinned vendor tree **with the overlay
already applied and without the generated `results/`**:

```
branch:  vendor/openroad-flow   (root = the old OpenROAD-flow/ directory)
source:  lamda-bbo/EXPlace@d5d534a : OpenROAD-flow/ , plus the 13 overlay files
```

It was produced with:

```bash
# from a commit whose OpenROAD-flow/results/ was already removed
git subtree split -P OpenROAD-flow -b vendor/openroad-flow <commit>
git push fork vendor/openroad-flow
```

If the branch is lost it can be rebuilt from `lamda-bbo/EXPlace@d5d534a` by copying
`OpenROAD-flow/` (minus `results/`) and then this overlay directory on top.

## Usage

```bash
script/setup_openroad_flow.sh restore   # clone the vendor branch into ./OpenROAD-flow
script/setup_openroad_flow.sh check     # compare the 13 files on disk with this overlay
script/setup_openroad_flow.sh status    # is the tree present? what pin?
```

`restore` refuses to overwrite a non-empty `OpenROAD-flow/` (the cloud has 2.7 GB of build
artifacts there); pass `--force` only if you mean it.

## Why not a git submodule

A submodule needs a repository whose **root** is the vendor tree. Upstream vendors
`OpenROAD-flow/` as a plain directory inside `lamda-bbo/EXPlace`, so there is no commit to
point at, and a fork+submodule would move our 13 modified files into a second repository
where they would show up as "uncommitted changes in submodule" — the exact drift problem
we are trying to remove. A branch (`vendor/openroad-flow`) gives the same pinning with one
`git clone` and no extra state on the machine that only runs experiments.

## Do not

- `git add -f OpenROAD-flow/...` on `cjy-test`.
- Edit files inside `OpenROAD-flow/` without updating `patches/openroad-flow/` and the
  vendor branch; `check` will then report drift (that is the point).
