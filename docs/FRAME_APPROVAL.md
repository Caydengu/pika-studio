# Frame approval and release checks

A successful render indexes only the frames written by that job. Each parent stage keeps a `frames.manifest.json` keyed by one-based local frame number. It binds the full recipe digest to each PNG hash, required projection JSON hash and origin (`rendered` or `approved`). Recipe keys and cache locations stay unchanged. Running a cached render leaves existing frames unapproved unless already indexed.

## Existing renders

First review the completed parent shots against a trusted reference. Stop writers to those stages during approval. This command accepts the current bytes as the baseline. It cannot establish their history or detect a pre-existing swap in a legacy cache. Choose the original build root, variant, scale and sample override. Omit options that used defaults.

```sh
python -m studio.frame_manifest --episode habakkuk --shots ice --approve-existing
python -m studio.frame_manifest --episode greenwich --approve-existing
```

Approval checks each complete shot and its recipe, decodes each PNG, validates projections and prints the manifest digest and path. Earlier completed shots stay indexed if a later shot fails. A changed indexed frame stops approval. Recover the original bytes or render that frame again. Keep the printed digests separately if comparing deliveries. These local checksums provide drift detection.

## Release

Assemble again after approval. A proof cut may contain unindexed frames and will fail release verification. A changed indexed frame or sidecar stops assembly. The cut receipt stores selected rows in output order alongside the source ranges and recipe digests, so a cold release check works after cache removal. Use `--check-frames` while the selected PNGs, required projections, stage recipes and manifests are available. Unselected PNGs may be offline.

```sh
python -m studio --episode habakkuk@short verify "$movie" --release captioned --check-frames
python -m studio.caption_parity --episode habakkuk@short "$movie" "$graphics" \
  --require-receipts --out build/habakkuk/edits/short/parity.json
```

Here `movie` and `graphics` name current captioned and graphics-only full cuts. Strict parity checks both release receipts, enforces matching source frames, projections, mix and encoding settings, and records both receipt hashes. The default mode checks decoded caption pixels only. Keep the full technical decode and editorial review as separate checks.
