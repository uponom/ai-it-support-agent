# Authorization matrix

All actors are fictional local development identities. Tools use the actor bound to the CLI session.

| Operation | Active employee or manager | Active support or security | Disabled or unknown |
|---|---|---|---|
| List assigned devices | Own devices | Own devices | Deny |
| Read device compliance or encryption | Own devices | Any device | Deny |
| Search employee knowledge | Allow | Allow | Deny |
| Search IT-restricted knowledge | Deny | Allow | Deny |
| Look up a sign-in error via Microsoft Learn MCP | Allow when the adapter is enabled and the runtime authorizes the current error reply or AADSTS code | Same policy as any active actor | Deny |
| Save or read a simulated support ticket | Own ticket, with explicit confirmation to save | Own ticket, with explicit confirmation to save | Deny |
| Read app status and request application access | Own assignment and eligible requests, with explicit confirmation to save | Same policy as any active actor | Deny |
| Grant application access or privileged roles | Deny | Deny | Deny |
| Unregistered operation | Deny | Deny | Deny |

A manager role alone does not confer endpoint access. Application access requests evaluate department eligibility, existing assignments, licensing and approver routing using trusted catalog and identity records. The deterministic workflow creates requests for review or fulfillment.
