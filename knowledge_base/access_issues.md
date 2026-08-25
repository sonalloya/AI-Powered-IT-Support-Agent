# Access Issues

**Issue Category:** Identity & Access Management / Permissions
**Document Version:** 1.0
**Maintained By:** IT Support Team

---

## Overview

This article covers problems where users are unable to access internal applications, shared network folders, or other organization resources they believe they should have access to. Access issues are typically caused by missing permissions, an expired or disabled account, a misconfigured group membership, or the access not yet having been provisioned.

Access control is managed centrally by the IT support team and, where applicable, by designated application owners. Users cannot grant themselves access to resources they do not have permission to use, and IT support must not bypass existing permission controls without appropriate authorization.

---

## Common Symptoms

- The user receives an "Access Denied" error when trying to open a shared folder or network drive.
- An internal web application displays "403 Forbidden", "You do not have permission to view this page", or "Insufficient privileges."
- The user can see a shared folder in File Explorer but cannot open it, or can open it but cannot create, edit, or delete files.
- A mapped network drive is showing a red X in File Explorer, indicating it is no longer accessible.
- The user is prompted to log in repeatedly when accessing an internal application, but their credentials are not accepted.
- An application the user previously had access to is now showing a "Your account is not authorized" message.
- A new employee cannot access applications, drives, or systems that their role requires.
- A user who has changed roles or departments no longer has access to previously available resources and has not yet been given access to resources required for the new role.

---

## Possible Causes

- The user's account has not been added to the correct security group or permission set for the resource.
- The user's role has changed and their access permissions have not yet been updated to reflect the new role.
- A temporary access grant has expired.
- The user's account has been moved to a different organizational unit (OU) in the directory, which may have changed their inherited permissions.
- The shared folder or application permissions have been updated, and the user's access was unintentionally removed.
- The user is connecting from a different device that does not have the network drive mapping configured.
- The user's account is disabled or has not been fully provisioned (common for new starters).
- A password change has invalidated stored credentials used to authenticate to the resource.
- The resource itself (application server, file server) is experiencing an outage.

---

## Troubleshooting Steps

### Step 1 — Verify the Exact Error Message

1. Ask the user to provide the exact wording of the error message they are seeing.
2. Note whether the error is "Access Denied" (permission issue), "Not Found" / "404" (the resource does not exist or the path is wrong), or "Authentication Failed" (credential issue).
3. A permission error indicates the account exists but does not have the right level of access.
4. An authentication error suggests the credentials themselves are invalid — refer to the **Password Reset** article first.

---

### Step 2 — Confirm the Correct Path or URL

For shared folders and network drives:

1. Confirm the user is using the correct UNC path or mapped drive letter.
2. Ask the user to try accessing the folder directly using the full UNC path (for example: `\\server-name\folder-name`) rather than through a mapped drive.
3. If the path is correct and the error persists, the issue is with permissions rather than the path.

For internal web applications:

1. Confirm the user is navigating to the correct URL.
2. Confirm the application is accessible from another device with a different user account to rule out a general application outage.

---

### Step 3 — Check Whether Other Users Have Access

1. Ask a colleague who should have the same level of access to test whether they can access the same resource.
2. If the colleague can access it but the reporting user cannot, the issue is specific to the reporting user's account or group membership.
3. If neither user can access it, the resource may be down or the permissions may have been changed for the group — escalate immediately.

---

### Step 4 — Reconnect the Mapped Network Drive

If the issue is a mapped drive showing a red X:

1. Right-click on the mapped drive in File Explorer and select **Disconnect**.
2. Open a Run dialog (`Windows + R`) and type the UNC path of the share directly (for example, `\\server-name\share-name`) and press Enter.
3. Enter credentials if prompted, using the organization username and current password.
4. If the drive connects this way, remap it permanently:
   - Open **File Explorer > This PC > Map network drive**.
   - Enter the UNC path and check **Reconnect at sign-in**.

> **Note:** If the user does not know the UNC path for the share, contact the IT support team for the correct path.

---

### Step 5 — Re-authenticate the Session

Some applications cache credentials. Signing out and back in can resolve stale session issues.

1. Log out of the internal application completely (do not just close the browser tab).
2. Close the browser and reopen it.
3. Navigate to the application URL and log in again with the current organization credentials.

---

### Step 6 — Check Group Policy Refresh (for IT staff)

If a user has been recently added to a security group and still cannot access the associated resource:

1. Group Policy and security group changes may take time to propagate. Ask the user to lock their screen and log back in, or restart the device, to force a fresh authentication token.
2. After logging back in, test access again.
3. If the user's device has not connected to the organization network (for example, they are remote and have not connected via VPN), group membership changes may not have synchronized. Ask the user to connect via VPN, lock and unlock the screen, then test again.

---

## Access Request Process

If a user needs access to a resource they do not currently have:

1. The user (or their manager) should log in to the company portal.
2. Navigate to the **Access Request** or **IT Service Request** section.
3. Submit a request specifying:
   - The resource they need access to (application name, folder path, or system).
   - The level of access required (read-only, read/write, full control, administrator).
   - The business justification for the access.
   - The manager's name for approval (if approval workflow is required).
4. The manager will receive an approval request via email or the portal.
5. Once approved, the IT support team will provision the access and notify the user.

> **Important:** IT support staff must not provision access to any resource without the appropriate approval from the user's manager or the designated resource owner. This applies even if the request appears routine or urgent.

---

## Verification Steps

After access has been provisioned or a permission issue has been resolved:

1. Ask the user to log out and log back in (or reconnect to VPN if remote) to refresh their authentication token.
2. Test access to the specific resource (folder, application, drive).
3. Confirm the correct level of access — for example, that the user can create or edit files if write access was requested, not just read.
4. Ask the user to confirm that the access meets their business requirement.

---

## When to Escalate

Escalate to the IT support team or the relevant system administrator if:

- The user's access should already be in place based on their role but has been lost — this may indicate an unintended change to group membership or permissions that needs investigation.
- Multiple users have lost access to the same resource simultaneously.
- Access is required urgently (for example, to meet a business deadline) and cannot wait for the standard request process.
- The resource has been deleted, moved, or renamed — the IT team needs to confirm the correct path or provision a new resource.
- The user is a new starter and their account has not been fully provisioned as part of the onboarding process.
- A user has left the organization and a handover of their resource access is needed.
- The access request requires security team or compliance review (for example, access to sensitive data or privileged systems).

---

## Information to Collect Before Escalating

| Item | Details |
|---|---|
| Full name and employee ID | To identify the account |
| Resource name and path | Full path to folder, application URL, or system name |
| Type of access needed | Read-only, read/write, full control |
| Exact error message | Full text of the access denied message |
| When access was lost | Recently or never had access |
| Whether others are affected | Specific to this user or wider issue |
| Manager name for approval | Required for access provisioning |
| Urgency and business impact | Helps prioritize the request |

---

## Related Articles

- [Password Reset](./password_reset.md)
- [Software Installation](./software_installation.md)
- [Common IT Errors](./common_it_errors.md)
- [VPN Troubleshooting](./vpn_troubleshooting.md)
