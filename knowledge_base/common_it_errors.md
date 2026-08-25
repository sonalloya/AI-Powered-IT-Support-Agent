# Common IT Errors

**Issue Category:** General / Cross-System
**Document Version:** 1.0
**Maintained By:** IT Support Team

---

## Overview

This article is a reference guide for the most common error messages that employees encounter when using organization systems, applications, and network services. For each error, the article explains what the message generally means, the most likely causes in an organizational IT context, and the recommended troubleshooting steps.

Use this article as a first reference when a user reports an error message and the specific system article does not immediately resolve the issue.

---

## Error Reference

---

### Error: Authentication Failed

**What it means:**
The system could not verify the user's identity. The username, password, or authentication token provided was rejected.

**Common causes:**
- Incorrect password entered (including case sensitivity errors).
- The organization account password has expired and must be changed before access is granted.
- The account is locked after multiple failed login attempts.
- A multi-factor authentication (MFA) code has expired or was entered incorrectly.
- Cached credentials stored on the device are using an old password.
- The account does not exist in the system being accessed, or has not been provisioned.

**Troubleshooting actions:**
1. Confirm the username is correct, including the domain prefix if required (for example, `domain\username` or `username@organization.com`).
2. Verify the password is being entered correctly. Check for Caps Lock being on.
3. Attempt to log in to the company portal to confirm whether the credentials are valid generally.
4. If the password may have expired, use the self-service password reset tool.
5. If the account may be locked, refer to the **Password Reset** article.
6. If using MFA, generate a fresh code and enter it within the validity window.
7. Clear any saved credentials from **Credential Manager** (Windows) that may be supplying an outdated password.

**When to escalate:**
- The password is correct, the account is not locked, and authentication continues to fail — this may indicate an account provisioning issue or a service-side problem.
- MFA is not functioning and the user cannot authenticate without IT assistance.
- The account does not appear to exist in the target system and needs to be provisioned.

---

### Error: Access Denied

**What it means:**
The user's account has been authenticated (the system knows who they are) but the account does not have the required permissions to access the requested resource, page, or function.

**Common causes:**
- The user's account is not a member of the required security group for the resource.
- The resource's permissions have been changed, removing the user's access.
- The user's role has changed and access provisioning has not been updated.
- The user is trying to perform an action (such as editing or deleting) that requires a higher level of access than they have been granted.
- A folder or file has individual permissions set that conflict with the inherited group permissions.

**Troubleshooting actions:**
1. Confirm the user is attempting to access the correct resource (correct URL, correct folder path).
2. Confirm whether they ever had access, or if this is a new access requirement.
3. Ask a colleague with the same role to test access — if they have access, the issue is specific to this user's account.
4. If the user recently changed roles, their access profile may need to be updated.
5. Refer to the **Access Issues** article for the access request process.

**When to escalate:**
- The user should have access based on their role and the access was not intentionally removed.
- Multiple users are receiving Access Denied errors on the same resource simultaneously.
- The access request has been approved but the error persists after provisioning.

---

### Error: Connection Timeout

**What it means:**
The device or application attempted to reach a server or network resource but did not receive a response within the allotted time period. The connection attempt was abandoned.

**Common causes:**
- The target server is offline, overloaded, or unreachable.
- The user's network connection is unstable or has too much latency.
- A firewall rule is silently dropping the connection attempt rather than actively refusing it.
- The VPN is disconnected and the target resource is only accessible via VPN.
- The DNS lookup failed silently, causing the application to time out while waiting for address resolution.
- The target service (web server, application server, database) is not running.

**Troubleshooting actions:**
1. Confirm the device has network connectivity by loading an external website in a browser.
2. If VPN is required for the resource, confirm the VPN is connected.
3. Check the IT status page for any known outages affecting the target service.
4. Try accessing the resource from a different device or location to determine if the issue is device-specific.
5. Flush the DNS cache (`ipconfig /flushdns` on Windows) and retry.
6. Try accessing the resource by its IP address rather than its hostname to rule out a DNS issue.
7. Refer to the **Network Troubleshooting** article for further network diagnostics.

**When to escalate:**
- The timeout affects multiple users simultaneously, indicating a server-side or network infrastructure problem.
- The resource is confirmed to be running but the timeout persists from all locations.
- The firewall may need a rule update to allow the connection.

---

### Error: Network Unavailable

**What it means:**
The device cannot communicate with the local network or the internet. This is a general network connectivity failure rather than a specific server or permission problem.

**Common causes:**
- The Wi-Fi is disconnected or the Ethernet cable is unplugged.
- The Wi-Fi adapter or Ethernet adapter is disabled on the device.
- The wireless access point or network switch has lost power or failed.
- The device has received an invalid or expired IP address from the DHCP server.
- The DHCP server is unavailable and the device has fallen back to an APIPA address (`169.254.x.x`).
- A VPN split-tunnel configuration issue is preventing local traffic from routing correctly.

**Troubleshooting actions:**
1. Check the network status icon in the system tray. Click it to see the current connection status.
2. Confirm the Wi-Fi is enabled and connected to the correct network SSID, or confirm the Ethernet cable is plugged in and the port link light is on.
3. Run `ipconfig` and check whether the device has a valid IP address.
4. If the IP starts with `169.254`, run `ipconfig /release` then `ipconfig /renew`.
5. Restart the device to force a fresh network connection attempt.
6. Refer to the **Network Troubleshooting** article for detailed diagnostic steps.

**When to escalate:**
- Multiple devices or users in the same area are reporting the same network unavailable error.
- The device cannot obtain a valid IP address even after release and renew.
- The physical network infrastructure (access point, switch) appears to be offline.

---

### Error: Application Not Responding

**What it means:**
A running application has stopped responding to user input. Windows displays the title bar as greyed out and may append "(Not Responding)" to the application name.

**Common causes:**
- The application is performing a resource-intensive operation in the background (such as loading a large file or processing data) and will recover on its own.
- The application has encountered an internal error and has frozen permanently.
- The device does not have enough available RAM or CPU to run the application at the current load.
- A network call within the application is waiting for a response that has timed out, causing the application to freeze.
- A corrupt file being opened by the application is causing it to hang.
- A software bug or incompatibility introduced by a recent update is causing the freeze.

**Troubleshooting actions:**
1. Wait 60–90 seconds. Some operations cause temporary "not responding" states that resolve automatically.
2. If the application does not recover, close it using **Task Manager** (`Ctrl + Shift + Esc > End Task`).
3. Reopen the application without opening the last file that was in use (in case a specific file is causing the hang).
4. Restart the device to clear memory and background processes.
5. If the problem happens consistently with a specific file, test with a different file to isolate whether the file is the cause.
6. Check for application or Windows updates and apply any that are pending.
7. For Outlook specifically, refer to the **Outlook Troubleshooting** article.

**When to escalate:**
- The application freezes immediately on every launch.
- The application not responding is blocking critical business work and the issue cannot be resolved quickly.
- The device's performance is consistently poor and may require a hardware review.
- A software update introduced the problem and needs to be investigated or rolled back by IT.

---

### Error: Service Unavailable (HTTP 503)

**What it means:**
A web application or internal service is temporarily unable to handle requests. The server is running but is overloaded, under maintenance, or a backend component it depends on has failed.

**Common causes:**
- The service is undergoing planned or emergency maintenance.
- The server is overloaded due to unusually high traffic.
- A backend service or database that the application depends on has failed or is unreachable.
- The service has been restarted and is still warming up.
- A deployment is in progress.

**Troubleshooting actions:**
1. Check the IT status page for any announced maintenance windows or known outages.
2. Refresh the page and wait 2–5 minutes before retrying. Temporary overloads often resolve quickly.
3. Try accessing the service from a different browser or a different device to rule out a local browser cache issue.
4. Clear the browser cache and cookies, then try again.
5. If the service is business-critical and the outage has not been announced, report it to the IT support team immediately.

**When to escalate:**
- The service has been unavailable for more than 15–20 minutes with no announced maintenance.
- The service unavailability is affecting a significant number of users or a business-critical process.
- The IT status page does not show a known incident and the outage appears unannounced.

---

### Error: Permission Denied

**What it means:**
Similar to Access Denied, this error typically occurs at the operating system or file system level when a user or process attempts an operation that their account or role is not authorized to perform.

**Common causes:**
- The user's account does not have write, modify, or delete permissions on the target file or folder.
- The user is attempting to perform an administrative action (such as installing software or modifying system settings) that requires elevated privileges.
- The file or folder is marked as read-only at the file system level.
- The file is locked by another process or another user who has it open.
- An endpoint security policy is preventing the action (for example, blocking execution of unsigned scripts).

**Troubleshooting actions:**
1. Confirm the action being attempted and whether it requires permissions the user's standard account does not have.
2. If the file is shared and may be open by another user, ask the user to wait a few minutes and try again — the other user may have the file locked.
3. If the user needs to install software or change system settings, this must be done by an IT support agent with elevated privileges. Refer to the **Software Installation** article.
4. If the user requires write access to a specific folder they previously had write access to, submit an access request via the company portal. Refer to the **Access Issues** article.
5. Check if the file itself is set to read-only: right-click the file > Properties > confirm **Read-only** is not checked.

**When to escalate:**
- The user needs permissions that require IT provisioning or manager approval.
- A file appears to be permanently locked by a process that cannot be identified.
- Endpoint security software is blocking a legitimate business operation and requires a policy exception.

---

## General Troubleshooting Checklist

When an error cannot be matched to one of the above categories, use this general checklist as a starting point:

1. **Reproduce the error** — confirm the exact steps that cause it and the exact wording of the message.
2. **Check the scope** — is it one user, one device, or multiple users?
3. **Check the IT status page** — is there a known outage?
4. **Restart the application** — close and reopen before escalating.
5. **Restart the device** — resolves the majority of transient errors.
6. **Check for pending updates** — Windows Update and application updates.
7. **Check network connectivity** — many errors are caused by underlying network problems.
8. **Document before escalating** — collect the full error text, screenshots, and steps already taken.

---

## Related Articles

- [VPN Troubleshooting](./vpn_troubleshooting.md)
- [Password Reset](./password_reset.md)
- [Network Troubleshooting](./network_troubleshooting.md)
- [Outlook Troubleshooting](./outlook_troubleshooting.md)
- [Access Issues](./access_issues.md)
- [Software Installation](./software_installation.md)
