# AI Office Agent V5 — Internet Remote Portal Plan

## V4 audit
- Existing `remote.py` starts a LAN HTTP server on `0.0.0.0:8766`.
- Existing pairing token was only 32 bits. V5 baseline increases it to 256 bits.
- Existing remote screen and input endpoints were protected by feature toggles but not per-action browser approval. V5 baseline requires explicit approval on every remote request.
- Existing browser client polls JPEG screenshots; it is not real-time video.
- Existing remote connection is plain HTTP and must remain LAN-only.

## Target Internet architecture
1. Windows PC agent makes an outbound HTTPS connection to a Render Cloud Relay. No inbound PC port and no router port forwarding.
2. Browser portal authenticates the owner with a strong account session.
3. Device pairing uses a one-time pairing code, then a revocable device credential.
4. Browser submits a proposed action; the owner explicitly approves it. The relay records the approval and forwards only approved actions.
5. Windows agent independently checks the action allowlist and approval metadata before execution.
6. Audit log records login, pairing, approvals, action type, result, and device revocation. Secrets are never logged.

## Important constraints
- Render free instances may sleep and have ephemeral local storage; a sleeping relay cannot guarantee continuous remote desktop.
- Full-motion remote screen requires WebRTC or a dedicated streaming transport; periodic JPEG polling is only a preview.
- Do not expose the current V4 LAN HTTP server to the public internet.
- Shell/PowerShell/CMD remain disabled for remote operation.
- Destructive file operations, sending messages, purchases, and other consequential actions must require explicit approval.

## Current milestone
V5 security baseline is added to the LAN client: 256-bit pairing secret and a browser confirmation before screen access, AI commands, mouse, keyboard, scroll, and typing. Internet Cloud Relay is not yet implemented or deployed.
