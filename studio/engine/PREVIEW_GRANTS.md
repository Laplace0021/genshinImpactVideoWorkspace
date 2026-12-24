# One owner decision per chapter: standing private-preview authorization

A normal approval receipt locks an exact fingerprint: changing scene composition, source metadata or engine code requires another exact approval. A standing preview grant authorizes bounded private chapter previews while ChatGPT's editorial package stays fixed. It is not a release license, episode-level gate approval, new renderer or permission to bypass authority.

## 1. Batch review once

ChatGPT prepares an asset list and source/usage evidence. Use authentic published Genshin material only. The owner may approve an entire reviewed list in one decision. A common rights basis can cover multiple files where it actually applies (e.g. an applicable publisher fan-content policy for authentic officially published imagery, owner-captured or otherwise expressly permitted material). Separate written permission for each file is not automatically necessary where a policy or permission covers the intended use. Search results/wiki attribution alone do not establish rights; verify original game provenance and resolve independent third-party restrictions. Record exact hashes and source URLs. Do not add invented imagery, AI substitutes, protected game audio, or unreleased material. No raw asset reposts, uploads or removal of attribution. Preserve original reference manifests. A separate reviewed private-preview usage decision can allow eligible bytes without changing release rights; keep rights_status: review_needed in the candidate render manifest if release rights remain unreviewed, never falsely use approved. If an asset remains actually reference-only or render_allowed:false, exclude it. Unknown real rights gaps remain blockers.

## 2. Owner activates the grant outside OpenCode

Prepare a draft from studio/engine/templates/preview-grant.template.json with the exact script, narration and every visual/font SHA-256. ChatGPT or OpenCode may prepare a draft in scratch with approved:false; only the owner activates the grant.

Review the filled data. Set owner_reference, timezone-aware recorded_at and expires_at (max 30 days), approved:true and eligible private-preview asset records with genuine source, rights_basis and review_reference. For game visuals confirm authentic_game_material and crop_allowed after review. For fonts include applicable license and exact hash. Narration is bound by exact SHA-256 and existing manifest approval. Fix frame count, narration start and output gain, tail, dimensions/fps and worker limit. Grant is narration-only, authentic visuals only, no cards or reconstructions. Use allow_samples:false to avoid repeat benchmarks. Caption text must match the entire approved script; whitespace/line breaks can differ. Within these constraints, scene composition, cuts, motion, dissolves, crop and caption timing may change. For genuinely new assets, altered script or narration, different duration/output format, or use beyond the scope, perform a new batch review. Revoke simply by removing the active grant. Do not grant blanket code-writing permission.

For easier activation, from your own PowerShell terminal (not OpenCode), run once with the real candidate spec and reviewed draft:

    python studio/tools/activate_preview_grant.py studio/engine/specs/s01-a01-e01/p01.json _work/studio-v3/p01-preview-grant-draft.json

The tool checks the draft against the manifest, displays the complete grant, asks once for APPROVE PRIVATE PREVIEW, and saves a 14-day grant without overwriting any existing owner grant. Do not have an agent run this command. Alternatively the owner manually saves the reviewed JSON to the exact designated local-only path:

    studio/engine/specs/<episode_id>/<chapter_id>-owner-preview-grant.local.json

The path is enforced, ignored by Git (*.local.json), and blocked for agent writes by authority policy. The owner may edit it personally to authorize genuinely reviewed new files. These are record-based checks, not cryptographic owner signatures; filesystem and agent authority remain important. Never commit an active grant or allow an agent to activate it.

## 3. OpenCode validates and renders within scope

Use the existing engine command with the grant as the approval argument:

    python studio/tools/engine.py plan studio/engine/specs/s01-a01-e01/p01.json
    python studio/tools/engine.py render studio/engine/specs/s01-a01-e01/p01.json --approval studio/engine/specs/s01-a01-e01/p01-owner-preview-grant.local.json --run-id p01-private-r01 --workers 1 --execute

Plan is read-only. The render command validates the current manifest, grant scope, exact script and narration hashes, caption words, timing, worker limit, each visual/font hash and eligibility, no reconstructions/cards/additional audio, and expiration. It derives the current exact fingerprint receipt in the new run directory and snapshots both approval.snapshot.json and grant.snapshot.json. It rechecks actual inputs, grant and approved script. It does not write or edit the grant, Studio gates or original media. If the grant accepts the plan, run without another fingerprint approval. If it rejects for a genuine scope blocker, report the precise reason once. Do not self-approve or bypass policy.

Private preview is not final render or upload approval. Exact-fingerprint final/promotion/assembly receipts, existing final gate checks, applicable release rights, final human QC and manual publication remain mandatory. Episode 1 p00 is still protected.

## Upgrading an existing installation

Run the targeted approval upgrader in this repository (upgrade_preview_approval.py --help) manually as owner. It hashes intended inputs, preserves backups, refuses unexpected content, and does not touch prologue, masterplan, media or legacy scripts. Do not overwrite the project with the general installer. Exact receipts will acquire new fingerprints after engine code changes. Use a standing grant for new private work or a normal exact owner receipt for other scopes; do not rerender existing outputs merely because of this upgrade.
