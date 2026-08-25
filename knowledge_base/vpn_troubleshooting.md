# VPN Troubleshooting

**Issue Category:** Network Connectivity / Remote Access
**Document Version:** 1.0
**Maintained By:** IT Support Team

---

## Overview

The organization's Virtual Private Network (VPN) allows employees to securely connect to internal systems and resources from remote locations. This article covers the most common VPN connection problems, their likely causes, and the recommended troubleshooting steps for end users and IT support staff.

VPN issues generally fall into three categories:

1. The VPN client fails to establish a connection at all.
2. The connection is established but drops intermittently.
3. Authentication errors prevent the user from logging in.

---

## Common Symptoms

- The approved VPN client displays a "Connection failed" or "Unable to connect" message.
- The user receives an "Authentication failed" or "Invalid credentials" error during VPN login.
- The VPN appears to connect successfully, but internal resources remain inaccessible.
- The VPN connection drops repeatedly after a short period.
- The VPN client freezes or crashes when attempting to connect.
- The user is prompted to re-authenticate more frequently than expected.
- A "Certificate error" or "Server certificate could not be verified" message appears.
- The VPN client shows a "Connecting…" state indefinitely without completing.

---

## Possible Causes

- Incorrect username or password entered by the user.
- Expired account password — the organization account password must be changed before VPN access is restored.
- Account lockout due to multiple failed login attempts.
- The approved VPN client is outdated or corrupt.
- A local firewall, antivirus application, or security software is blocking the VPN connection.
- The user's internet connection is unavailable or unstable.
- The device's date and time settings are incorrect, causing certificate validation failures.
- VPN server-side maintenance or outage.
- Multi-factor authentication (MFA) token has expired or is being entered incorrectly.
- A network change (for example, switching from home Wi-Fi to a mobile hotspot) has disrupted the session.

---

## Troubleshooting Steps

### Step 1 — Verify the Internet Connection

Before troubleshooting the VPN itself, confirm that the device has a working internet connection.

1. Open a web browser and navigate to a public website (for example, `www.google.com`).
2. If the page does not load, resolve the internet connectivity issue first. Refer to the **Network Troubleshooting** article.
3. If the page loads successfully, proceed to Step 2.

---

### Step 2 — Check Account Credentials

1. Confirm that the username being entered matches the organization account username exactly (check for typos, extra spaces, or incorrect domain prefix).
2. Ensure the correct password is being used.
3. If the user is unsure whether their password is correct, direct them to the **Password Reset** article before attempting further VPN troubleshooting.
4. If the account may be locked out, refer to the **Password Reset** article for account lockout resolution.

---

### Step 3 — Verify Multi-Factor Authentication (MFA)

If the organization uses MFA for VPN access:

1. Confirm that the user has access to their registered MFA device (mobile phone, hardware token, or authenticator app).
2. Ask the user to check that the time-based one-time password (TOTP) code has not expired before entering it. TOTP codes are typically valid for 30 seconds.
3. If using a push notification, confirm the user approved the correct notification and did not accidentally deny it.
4. If the MFA device is unavailable or lost, the user must contact the IT support team directly — MFA bypass cannot be performed through self-service.

---

### Step 4 — Restart the VPN Client

1. Fully close the approved VPN client — do not minimize it; exit the application entirely.
2. On Windows: check the system tray to ensure the VPN process is not still running in the background. If it is, right-click the icon and select Exit.
3. Reopen the VPN client and attempt to connect again.

---

### Step 5 — Restart the Device

1. Perform a full restart of the computer (not a sleep or hibernate).
2. After the restart, open the VPN client and attempt to connect before opening any other applications.

---

### Step 6 — Check Device Date and Time Settings

Incorrect system time can cause certificate validation errors.

1. On Windows: right-click the clock in the taskbar and select **Adjust date/time**.
2. Ensure **Set time automatically** is enabled.
3. Confirm the correct time zone is selected.
4. If the time was incorrect and has been corrected, restart the VPN client and attempt to reconnect.

---

### Step 7 — Temporarily Disable Third-Party Security Software

Some antivirus or host-based firewall applications can interfere with VPN connections.

1. Temporarily disable any third-party antivirus or firewall software.
2. Attempt the VPN connection again.
3. If the connection succeeds, the security software is likely causing the conflict. Add the approved VPN client to the software's exclusion list. Do not permanently disable security software.
4. Re-enable the security software after testing.

> **Note:** Do not disable the operating system's built-in firewall or any organization-managed endpoint protection software. Only third-party software installed by the user should be tested in this way.

---

### Step 8 — Reinstall the Approved VPN Client

If previous steps have not resolved the issue:

1. Uninstall the current VPN client using **Control Panel > Programs and Features** (Windows) or the Applications folder (macOS).
2. Restart the device.
3. Download the latest approved version of the VPN client from the company portal.
4. Install the VPN client and attempt to connect.

> **Important:** Only install VPN software obtained from the official company portal. Do not use third-party or consumer VPN applications on organization devices.

---

### Step 9 — Check for VPN Server Outage

1. Check the organization's IT status page or internal communication channels for any announced VPN maintenance or outage.
2. If a known outage is in progress, advise the user to wait for the service to be restored and monitor the status page for updates.

---

## Verification Steps

After completing troubleshooting:

1. Confirm the VPN client shows a "Connected" status.
2. Test access to an internal resource, such as an internal website or a shared folder, to verify that the tunnel is functioning correctly.
3. Confirm that normal internet access still works while connected (split-tunnel) or that internal resources are accessible (full-tunnel), depending on the organization's VPN configuration.

---

## When to Escalate

Escalate to the IT support team or network administrator if:

- The user's account is locked and cannot be unlocked through self-service.
- The MFA device is lost, broken, or inaccessible.
- A certificate error persists after correcting the date and time.
- The VPN client reinstallation does not resolve the issue.
- Multiple users in the same location or department are affected simultaneously (this may indicate a server-side or network infrastructure problem).
- The VPN server appears to be down and no status communication has been issued.
- The user's VPN access has been revoked and requires IT authorization to restore.

---

## Information to Collect Before Escalating

When raising a ticket or contacting the IT support team, gather the following:

| Item | Details |
|---|---|
| Full name and employee ID | To locate the user's account |
| Organization username | Used for VPN login |
| Device operating system and version | Windows 11, macOS 14, etc. |
| VPN client name and version number | Found in the client's About screen |
| Exact error message | Copy the full error text |
| Steps already attempted | To avoid repeating troubleshooting |
| Date and time the issue started | Helps correlate with system events |
| Whether other users are affected | Indicates scope of the problem |
| Network being used | Office Wi-Fi, home broadband, mobile hotspot |

---

## Related Articles

- [Password Reset](./password_reset.md)
- [Network Troubleshooting](./network_troubleshooting.md)
- [Common IT Errors](./common_it_errors.md)
- [Access Issues](./access_issues.md)
