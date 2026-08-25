# Software Installation

**Issue Category:** Software & Application Management
**Document Version:** 1.0
**Maintained By:** IT Support Team

---

## Overview

This article covers the process for requesting, installing, and troubleshooting software on organization-managed devices. All software installed on organization devices must be approved and obtained through the official company portal or deployed by the IT support team. Unauthorized software installation is a policy violation and may pose a security risk to the organization.

IT support staff use this article to handle software installation requests, installation failures, and permission-related issues.

---

## Common Symptoms

- The user receives an "Access Denied" or "You don't have permission to install software" error when attempting to install an application.
- A software installation starts but fails partway through with a generic error code or message.
- An application that was recently installed does not launch, crashes on startup, or is missing features.
- The user reports that a specific software tool they need is not available on their device.
- The installer displays "This software is not compatible with your operating system or hardware."
- The user downloaded an installer from the internet and it is being blocked by endpoint security software.
- A previously installed application is no longer working after a Windows update.

---

## Possible Causes

- The user's account does not have local administrator privileges, which are required to install most software on Windows.
- The software has not been approved for use in the organization's managed software catalogue.
- The installer file is corrupt, incomplete, or was obtained from an untrusted source.
- The device does not meet the minimum system requirements for the application.
- A conflicting application or an existing version of the same software is already installed.
- The installer requires a specific version of a framework (such as .NET or Visual C++ Redistributable) that is not installed.
- Endpoint security or application whitelisting software is blocking the installer because it has not been approved.
- The device requires a restart to complete a previous installation or update before a new one can proceed.

---

## Troubleshooting Steps

### Step 1 — Confirm the Software is on the Approved Software List

Before attempting to install any software, confirm that it is approved for use in the organization.

1. Log in to the company portal.
2. Navigate to the **Software Catalogue** or **Approved Applications** section.
3. Search for the application by name.
4. If the software is listed in the approved catalogue, proceed to Step 2.
5. If the software is **not** listed, a formal software request must be submitted before it can be installed. Do not attempt to install unapproved software. Refer to the **Software Request Process** section below.

> **Important:** Do not install software downloaded from the public internet, file-sharing sites, or personal email attachments on organization devices. Only use software obtained from the company portal or directly deployed by the IT support team.

---

### Step 2 — Install from the Company Portal (Self-Service)

Many approved applications can be installed by the user directly from the company portal without requiring IT assistance.

1. Log in to the company portal.
2. Navigate to the **Software Catalogue**.
3. Find the required application and click **Install** or **Request Install**.
4. Follow any on-screen prompts.
5. Wait for the installation to complete. Depending on the application size and network speed, this may take several minutes.
6. Once complete, the application should appear in the Start menu or Applications folder.

If the company portal self-service installation fails, proceed to Step 3.

---

### Step 3 — Check for Pending Restarts

Some installations cannot proceed if the device has a pending restart from a previous update or installation.

1. Check whether Windows has prompted for a restart or whether Windows Update shows a "Restart required" status.
2. Save all open work and restart the device.
3. After restarting, attempt the installation again through the company portal.

---

### Step 4 — Verify Disk Space

An installation may fail silently if there is insufficient disk space.

1. Open **File Explorer** and right-click on the **C:** drive.
2. Select **Properties** and check the **Free space** value.
3. If free space is low (typically less than 5–10 GB), disk space must be freed before proceeding.
4. Delete unnecessary temporary files using the built-in **Disk Cleanup** tool (search for "Disk Cleanup" in the Start menu).
5. If a large amount of disk space is consumed by organization data or profile data, contact the IT support team for assistance.

---

### Step 5 — Handle "Access Denied" or Permission Errors

Standard user accounts do not have local administrator privileges, which means they cannot install software outside of the approved self-service portal.

**If the user needs to install an approved application that requires administrator rights:**

1. The user should not attempt to enter administrator credentials they have been given verbally or by another user. Sharing administrator credentials is a security policy violation.
2. Submit an IT support request for the software to be installed by the IT support team remotely or on-site.
3. An IT support agent with the appropriate privileges will install the software using managed deployment tools.

**If the company portal install is failing with a permission error:**

1. Log out of the company portal and log back in.
2. Ensure the portal session has not expired.
3. Try a different browser.
4. If the problem persists, contact the IT support team — the device's portal enrollment may need to be refreshed.

---

### Step 6 — Check for Conflicting Existing Software

Some applications conflict with existing software or older versions of themselves.

1. Open **Control Panel > Programs and Features** (or **Settings > Apps** on Windows 11).
2. Check whether an older version of the same application is already installed.
3. If an older version is present, uninstall it before installing the new version.
4. Restart the device after uninstalling, then attempt the new installation.

---

## Software Request Process

If the required software is not in the approved catalogue:

1. Log in to the company portal.
2. Navigate to the **Software Request** or **New Application Request** section.
3. Complete the request form with:
   - Application name and version.
   - Business justification for why the software is needed.
   - The number of users who require the software.
   - A link to the vendor's website or product page.
4. Submit the request. The IT support team and (if required) the security team will review the request.
5. The requesting user will be notified of the outcome — approval, approval with conditions, or denial with a reason.
6. If approved, the IT team will add the software to the catalogue or deploy it directly to the user's device.

> **Note:** Software approval timelines vary depending on the complexity of the security review. Do not use alternatives (such as browser-based versions or personal devices) for organization work without IT authorization.

---

## Verification Steps

After a software installation is complete:

1. Launch the application from the Start menu or desktop.
2. Confirm that the application opens without errors.
3. If the application requires a licence or login, verify that the user can authenticate successfully.
4. Test the core functionality of the application to confirm it is working as expected.
5. Confirm that no other applications on the device have been affected by the installation.

---

## When to Escalate

Escalate to the IT support team if:

- The company portal self-service installation fails and restarting the device does not resolve the issue.
- The software requires local administrator privileges to install and cannot be deployed through the portal.
- A new software request has been submitted and the user needs IT guidance on the review timeline.
- The installed application is not functioning correctly and the issue is likely related to the installation rather than user configuration.
- Endpoint security software is blocking an approved application and requires an exclusion or policy update.
- The device does not have enough disk space and the user cannot free sufficient space independently.
- A required software framework or dependency is missing and needs to be installed by IT.

---

## Information to Collect Before Escalating

| Item | Details |
|---|---|
| Application name and version | The exact software being installed |
| Device name and operating system | Hostname, Windows 10/11, etc. |
| Error message or code | Full text of any error during installation |
| Source of the installer | Company portal, IT deployment, other |
| Whether a previous version was installed | May cause conflicts |
| Free disk space on C: | In gigabytes |
| Whether a restart was attempted | Yes / No |
| Business justification (if new software) | Why the software is needed |

---

## Related Articles

- [Access Issues](./access_issues.md)
- [Common IT Errors](./common_it_errors.md)
- [Network Troubleshooting](./network_troubleshooting.md)
