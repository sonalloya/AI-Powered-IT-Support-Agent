# Outlook Troubleshooting

**Issue Category:** Email & Communication Applications
**Document Version:** 1.0
**Maintained By:** IT Support Team

---

## Overview

Microsoft Outlook is the organization's primary email and calendar application. This article covers the most common Outlook problems including failure to open, application crashes, email synchronization issues, and authentication errors. Most issues can be resolved by end users by following the steps below, without requiring a full reinstallation or IT intervention.

---

## Common Symptoms

- Outlook does not open when launched. The splash screen may appear briefly and then disappear.
- Outlook opens but immediately crashes or closes unexpectedly.
- Outlook is open but freezes, becomes unresponsive, or shows "Not Responding" in the title bar.
- Emails are not being sent or received. The mailbox appears to have stopped synchronizing.
- The status bar at the bottom of Outlook shows "Disconnected", "Trying to connect…", or "Working Offline".
- Outlook repeatedly prompts for a username and password, even after entering the correct credentials.
- New emails are not appearing in the inbox, but other users can see their email normally.
- The calendar is not syncing and meetings or appointments are missing.
- Outlook is running very slowly — opening emails, switching folders, or loading the calendar takes an unusually long time.
- Error messages such as "Cannot start Microsoft Outlook", "Cannot open the Outlook window", or "The set of folders cannot be opened."

---

## Possible Causes

- Outlook is running in Offline Mode and is not connecting to the mail server.
- The organization account password has been changed and the cached credentials in Outlook are now incorrect.
- A corrupt Outlook profile is preventing the application from launching or functioning correctly.
- The Outlook data file (`.ost` or `.pst`) has become corrupt or too large.
- A recently installed add-in or update is conflicting with Outlook.
- The device has lost network connectivity, preventing Outlook from reaching the mail server.
- The mailbox is over its storage quota, which can prevent new emails from being received.
- Outlook needs a software update that has not yet been applied.
- Multiple Outlook processes are running simultaneously in the background, causing conflicts.

---

## Troubleshooting Steps

### Step 1 — Confirm Outlook is Not in Offline Mode

The most common cause of emails not being received is Outlook being set to Work Offline.

1. Open Outlook (if it will open).
2. Click the **Send / Receive** tab in the ribbon.
3. Look for the **Work Offline** button. If it appears highlighted or pressed in, Outlook is in offline mode.
4. Click **Work Offline** to toggle it off. The button should no longer appear highlighted.
5. Check the status bar at the bottom of the Outlook window. It should change to "Connected to: Microsoft Exchange" or similar.

---

### Step 2 — Check Network Connectivity

Outlook requires a working network connection to communicate with the mail server.

1. Open a web browser and confirm that a website loads successfully.
2. If there is no internet connectivity, resolve the network issue first. Refer to the **Network Troubleshooting** article.
3. Once network connectivity is confirmed, return to Outlook and check whether it connects automatically.

---

### Step 3 — Restart Outlook Completely

1. Close Outlook if it is open.
2. Open **Task Manager** (press `Ctrl + Shift + Esc`).
3. On the **Processes** tab, look for any processes named `OUTLOOK.EXE`.
4. If any are present, right-click each one and select **End Task**.
5. Reopen Outlook from the Start menu or taskbar.

---

### Step 4 — Update Credentials (If Repeatedly Prompted for Password)

If Outlook keeps asking for a password, this typically means the saved credentials have become outdated — usually after a password change.

1. When the credentials prompt appears, enter the current organization username and current password.
2. If a **Remember my credentials** or **Keep me signed in** option is visible, select it.
3. If the prompt appears again after entering credentials:
   a. Open **Control Panel > Credential Manager**.
   b. Under **Windows Credentials**, find any entries related to Microsoft Office, Outlook, or the organization's mail server.
   c. Click each entry and select **Edit** to update the password, or **Remove** to delete the saved entry so Outlook prompts fresh.
4. Restart Outlook after updating the credentials.

---

### Step 5 — Start Outlook in Safe Mode

Outlook Safe Mode disables add-ins and custom settings, which helps determine whether an add-in is causing the crash or startup failure.

1. Press `Windows + R` to open the Run dialog.
2. Type `outlook.exe /safe` and press Enter.
3. If Outlook opens successfully in Safe Mode, an add-in is likely causing the problem.

**To identify and disable the problematic add-in:**

1. In Outlook (opened normally), go to **File > Options > Add-ins**.
2. At the bottom, change the **Manage** dropdown to **COM Add-ins** and click **Go**.
3. Uncheck all add-ins and click **OK**.
4. Restart Outlook. If it opens correctly, re-enable add-ins one at a time to identify which one is causing the issue.
5. Leave the problematic add-in disabled. If it is a required business add-in, escalate to the IT support team.

---

### Step 6 — Repair the Outlook Profile

A corrupt Outlook profile can cause a range of problems including startup failures and synchronization errors.

1. Close Outlook completely (including from Task Manager, as described in Step 3).
2. Open **Control Panel > Mail** (search for "Mail" in the Control Panel search box).
3. Click **Show Profiles**.
4. Select the current profile and click **Properties > Email Accounts**.
5. Alternatively, create a new profile:
   a. In the **Mail** dialog, click **Add** to create a new profile.
   b. Enter a name for the profile and follow the wizard to add the organization email account.
   c. Set the new profile as the default.
   d. Open Outlook and allow it to synchronize.

---

### Step 7 — Run the Outlook Inbox Repair Tool (ScanPST / ScanOST)

If the Outlook data file is corrupt, the built-in repair tool can fix it.

1. Close Outlook completely.
2. Navigate to the location of the Outlook data file. Common locations:
   - `C:\Users\<username>\AppData\Local\Microsoft\Outlook\`
3. Look for files with the extension `.ost` (for Exchange/Microsoft 365 accounts) or `.pst` (for local or IMAP accounts).
4. Open File Explorer and navigate to the Office installation folder. The repair tool is typically found at a path similar to:
   - `C:\Program Files\Microsoft Office\root\Office16\SCANPST.EXE`
5. Run `SCANPST.EXE`, click **Browse**, and select the data file.
6. Click **Start** to begin the scan. If errors are found, click **Repair**.
7. Reopen Outlook after the repair completes.

> **Note:** For `.ost` files linked to an Exchange or Microsoft 365 account, deleting the `.ost` file (after closing Outlook) is often simpler than repairing it. Outlook will recreate the file and resynchronize the mailbox from the server automatically.

---

### Step 8 — Check Mailbox Quota

If the mailbox is over its storage limit, new emails may not be received.

1. In Outlook, go to **File > Info**.
2. The mailbox size is displayed under **Mailbox Settings** or **Cleanup Tools > Mailbox Cleanup**.
3. If the mailbox is near or over its quota, delete or archive old emails and empty the Deleted Items folder.
4. Contact the IT support team if a mailbox quota increase is required.

---

### Step 9 — Check for and Apply Pending Updates

1. In Outlook, go to **File > Office Account > Update Options > Update Now**.
2. Allow any available updates to install.
3. Restart Outlook after updates are applied.

---

## Verification Steps

After completing troubleshooting:

1. Confirm that the Outlook status bar shows "Connected" or "All folders are up to date."
2. Send a test email to a colleague and confirm it is received.
3. Ask a colleague to send a test email and confirm it appears in the inbox.
4. Open the Calendar and confirm that meeting invitations and appointments are visible.
5. Confirm that Outlook does not prompt for credentials again after reopening.

---

## When to Escalate

Escalate to the IT support team if:

- Outlook cannot be opened at all, even in Safe Mode, and profile repair has not resolved the issue.
- The organization email account cannot be re-added to a new Outlook profile.
- Multiple users in the same team or organization are experiencing synchronization failures simultaneously (this may indicate a mail server issue).
- An error message references the mail server, certificate, or Exchange connection that the user cannot resolve.
- The mailbox has been deleted, migrated, or is inaccessible for administrative reasons.
- The Outlook installation requires a full repair or reinstallation and the user does not have administrative rights on the device.
- A licensed version of Microsoft Office is needed and the user does not have access to the company portal to install it.

---

## Information to Collect Before Escalating

| Item | Details |
|---|---|
| Full name and email address | To identify the mailbox |
| Outlook version | Found in File > Office Account |
| Windows version | Windows 10, Windows 11, etc. |
| Exact error message | Full text of any error dialogs |
| Whether issue is new or recurring | Helps identify recent trigger |
| Steps already attempted | Avoid repeating troubleshooting |
| Whether other users are affected | Indicates scope |
| Whether the issue occurs in Outlook Web App | Helps isolate client vs. server |

---

## Related Articles

- [Password Reset](./password_reset.md)
- [Network Troubleshooting](./network_troubleshooting.md)
- [Access Issues](./access_issues.md)
- [Common IT Errors](./common_it_errors.md)
