# Password Reset

**Issue Category:** Identity & Access Management
**Document Version:** 1.0
**Maintained By:** IT Support Team

---

## Overview

This article describes the standard process for resetting an organization account password, resolving account lockouts, and handling expired passwords. Organization account credentials are used to access workstations, email, internal applications, VPN, and the company portal.

Password-related problems are among the most common IT support requests. Many can be resolved by the user through the self-service password reset tool available on the company portal, without needing to contact the IT support team directly.

---

## Common Symptoms

- The user cannot log in to their workstation, and receives a "The user name or password is incorrect" message.
- The user receives a "Your password has expired. You must change your password before signing in." notification.
- The user's account is locked after multiple failed login attempts, and they see a "Your account has been locked out. Contact your administrator." message.
- The user receives a "Password does not meet complexity requirements" error when attempting to set a new password.
- The user successfully changes their password but continues to be prompted for credentials on some devices or applications (cached credentials problem).
- The user cannot access the company email or VPN after a password change, even though they have updated their local device login.

---

## Possible Causes

- The user has forgotten their password.
- The organization's password policy requires periodic password changes, and the password has passed its expiry date.
- Too many consecutive failed login attempts have triggered an automatic account lockout (the lockout threshold is determined by the organization's security policy).
- The new password chosen by the user does not meet the organization's complexity requirements (minimum length, uppercase, lowercase, numbers, special characters).
- The user changed their password on one device but has not updated saved credentials on other devices or applications, causing those devices to repeatedly send the old password and triggering a lockout.
- The user's account has been disabled or suspended by an administrator for a reason unrelated to password issues.

---

## Troubleshooting Steps

### Step 1 — Determine the Exact Problem

Before attempting a reset, identify which specific issue the user is experiencing:

- **Forgotten password:** The user does not know their current password.
- **Expired password:** The user knows their current password, but the system is requiring a change.
- **Account lockout:** The user's account is temporarily locked and cannot be accessed even with the correct password.
- **Complexity rejection:** The user is trying to set a new password, but it is being rejected.

---

### Step 2 — Self-Service Password Reset (Preferred Method)

The organization's self-service password reset (SSPR) tool allows users to reset their own password without IT involvement, provided they have registered their account for self-service.

**To use SSPR:**

1. Navigate to the company portal login page.
2. Click **"Forgot my password"** or **"Reset password"** on the login screen.
3. Enter the organization username or registered email address.
4. Complete the identity verification step. This may involve:
   - Approving a push notification sent to a registered mobile device.
   - Entering a verification code sent to a registered backup email address or mobile number.
   - Answering pre-configured security questions.
5. Enter and confirm the new password.
6. Wait for the confirmation message, then attempt to log in with the new password.

> **Note:** Self-service password reset is only available to users who have previously registered their account for SSPR. Users who have not registered must contact the IT support team for a manual reset.

---

### Step 3 — Resolving an Account Lockout

If the account is locked, the password reset process will also unlock the account once identity verification is completed.

1. Follow the SSPR steps in Step 2 above.
2. If SSPR is unavailable or the user has not registered, contact the IT support team. A support agent will unlock the account after verifying the user's identity.

**To prevent future lockouts:**

1. After regaining access, check all devices and applications (mobile phone, tablet, personal laptop, shared workstations) for saved or cached credentials using the old password.
2. Update or remove saved passwords on those devices.
3. Update any application that uses stored credentials to connect to organization services.

---

### Step 4 — Resolving an Expired Password

If the password has expired, the user may be able to change it at the Windows login screen without logging in:

**On Windows:**

1. On the login screen, enter the username and the expired password.
2. The system will display a prompt: "Your password has expired and must be changed."
3. Enter the expired password in the **Old password** field.
4. Enter and confirm the new password.
5. Press Enter or click the arrow button.

If the above does not work (for example, the user is logging in remotely and the expired password blocks access completely), use the SSPR tool described in Step 2.

---

### Step 5 — Password Complexity Requirements

When setting a new password, it must meet the organization's password policy. While the specific policy is defined by the organization, common requirements include:

- Minimum of 12 characters in length.
- At least one uppercase letter (A–Z).
- At least one lowercase letter (a–z).
- At least one number (0–9).
- At least one special character (for example: `!`, `@`, `#`, `$`, `%`, `^`, `&`, `*`).
- The new password must not match any of the user's recent previous passwords.
- The new password must not contain the user's username or display name.

If the password is being rejected, review these requirements and choose a more complex passphrase.

---

### Step 6 — Updating Cached Credentials After a Password Reset

After changing a password, some devices or applications may continue to use the old cached password.

**On Windows (updating cached credentials):**

1. Open **Control Panel > Credential Manager**.
2. Under **Windows Credentials**, locate any entries related to organization services (email, SharePoint, VPN, etc.).
3. Click each relevant entry and select **Edit** or **Remove**.
4. If editing, enter the new password. If removing, the application will prompt for credentials the next time it is opened.

**On mobile devices:**

1. Go to the device's **Settings > Accounts** (or **Mail / Accounts**).
2. Find the organization account.
3. Update the password for the account, or remove and re-add the account using the new password.

---

## Verification Steps

After completing the password reset:

1. Attempt to log in to the primary workstation with the new password.
2. Log in to the company email (Outlook or web mail) with the new password.
3. Attempt to connect to the VPN if remote access is used.
4. Log in to the company portal with the new password.
5. Confirm that no lockout occurs within the next few minutes (which would indicate a device or application is still sending the old password).

---

## When to Escalate

Contact the IT support team if:

- The self-service password reset tool is unavailable or not working.
- The user has not registered for SSPR and requires a manual password reset.
- The account remains locked after a successful password reset (this may indicate repeated failed login attempts from a device still using the old password, or a more serious security concern).
- The user suspects their account may have been compromised or accessed by an unauthorized party.
- The account is disabled rather than locked and requires administrator intervention to re-enable.
- The user requires an urgent reset outside of normal business hours and SSPR is not an option.

---

## Information to Collect Before Escalating

| Item | Details |
|---|---|
| Full name and employee ID | To identify the account |
| Organization username | The account to be reset |
| Nature of the problem | Forgotten, expired, locked, disabled |
| Whether SSPR was attempted | Yes / No, and what happened |
| Location of the user | On-site or remote |
| Urgency of access | Is work being blocked? |
| Date and time issue started | Helps identify the cause |

---

## Related Articles

- [VPN Troubleshooting](./vpn_troubleshooting.md)
- [Access Issues](./access_issues.md)
- [Common IT Errors](./common_it_errors.md)
