# Network Troubleshooting

**Issue Category:** Network Connectivity
**Document Version:** 1.0
**Maintained By:** IT Support Team

---

## Overview

This article covers network connectivity problems commonly experienced by employees, including complete loss of internet access, Wi-Fi connection issues, limited or intermittent connectivity, and DNS-related failures. Network issues can affect a single device, a group of users on the same segment, or the entire office location.

Identifying the scope of the problem early (is it one device or many?) is the most important first diagnostic step, as it determines whether the problem is local to the device or is a wider infrastructure issue that requires IT intervention.

---

## Common Symptoms

- The browser displays "No internet access", "ERR_NAME_NOT_RESOLVED", or "This site can't be reached".
- The Windows network icon shows a yellow warning triangle with "Limited connectivity" or a red X with "No internet".
- Wi-Fi networks are visible but the device cannot connect, or connects but immediately disconnects.
- The device connects to Wi-Fi but has no access to internal applications or the internet.
- Web pages load very slowly, or load partially and then stop.
- Applications that require network access (email, VPN, browser) fail with timeout errors.
- The device connects successfully but DNS lookups fail (websites do not resolve).
- Wired (Ethernet) connection works but Wi-Fi does not, or vice versa.
- The network connection drops at regular intervals or under load.

---

## Possible Causes

- The Wi-Fi or Ethernet cable is physically disconnected or damaged.
- The device's network adapter is disabled.
- The wireless access point or network switch the device is connected to has lost power or has malfunctioned.
- The organization's internet gateway or router is experiencing an outage.
- The DHCP server is not issuing IP addresses, causing the device to receive an APIPA address (`169.254.x.x`), which indicates failure to obtain an IP.
- The DNS server is unreachable or returning incorrect results.
- The device's IP address configuration is incorrect or in conflict with another device on the network.
- A firmware update or restart of a network device (switch, access point, router) is in progress.
- The device's network adapter driver is outdated, corrupt, or in an error state.
- A firewall rule or proxy configuration is blocking specific traffic.
- The device has exceeded its DHCP lease and has not successfully renewed it.

---

## Troubleshooting Steps

### Step 1 — Determine the Scope of the Problem

1. Ask whether other users in the same office, floor, or building are experiencing the same issue.
2. Check the IT status page or the organization's internal communication channel for any announced network outages or maintenance.
3. If multiple users are affected, escalate immediately to the network team — do not continue with device-level troubleshooting as a first step.
4. If only one device is affected, continue to Step 2.

---

### Step 2 — Check the Physical Connection

**For wired (Ethernet) connections:**

1. Confirm the network cable is securely plugged into both the device and the wall socket or docking station.
2. Check whether the port on the network switch has a link light (usually green or amber). No light typically means no physical connection.
3. Try a different Ethernet cable to rule out a cable fault.
4. Try a different network port (wall socket or switch port) if available.

**For Wi-Fi connections:**

1. Confirm that Wi-Fi is enabled on the device. The Wi-Fi toggle should not be switched off.
2. Confirm the device is attempting to connect to the correct network SSID (organization network, not a guest or personal hotspot).
3. Check whether other devices can connect to the same Wi-Fi access point. If they cannot, the access point may be the issue.

---

### Step 3 — Check the Device's IP Address

A device that has failed to obtain a valid IP address from the DHCP server will display an APIPA address (starting with `169.254`), which does not allow normal network communication.

**On Windows:**

1. Open a Command Prompt.
2. Run: `ipconfig`
3. Check the **IPv4 Address** for the relevant adapter (Wi-Fi or Ethernet).
4. A valid organization address will typically start with a private range such as `10.x.x.x`, `172.16.x.x`, or `192.168.x.x`.
5. If the address begins with `169.254.x.x`, the device has not received a valid IP.

To attempt to renew the IP address:

```
ipconfig /release
ipconfig /renew
```

After running both commands, run `ipconfig` again and confirm a valid IP has been assigned.

---

### Step 4 — Test Basic Connectivity

1. Open a Command Prompt.
2. Ping the default gateway (the router address shown by `ipconfig` under **Default Gateway**):

```
ping <default-gateway-address>
```

3. If the ping fails, the device cannot communicate with the local network. Check the physical connection and IP address (Steps 2–3).
4. If the ping succeeds, test internet connectivity by pinging a public IP address (this tests routing but not DNS):

```
ping 8.8.8.8
```

5. If the public IP ping succeeds but websites do not load, the issue is likely DNS — proceed to Step 5.
6. If the public IP ping also fails, the problem is with routing or the internet gateway — escalate.

---

### Step 5 — Test DNS Resolution

1. In a Command Prompt, run a DNS lookup:

```
nslookup google.com
```

2. If the command returns "Server: Unknown" or "Request to server timed out", the DNS server is unreachable or not responding correctly.
3. Try flushing the DNS cache:

```
ipconfig /flushdns
```

4. Retry the browser after flushing.
5. If DNS continues to fail, escalate to the network team. Do not manually reconfigure DNS servers on organization devices without IT authorization.

---

### Step 6 — Restart Network Components

Restart in the following order, waiting approximately 60 seconds between each:

1. **Device** — Perform a full restart of the affected computer.
2. **Wi-Fi access point** — If the user has physical access to the access point and it is a personal or desk device (rather than a managed ceiling-mounted unit), restart it by disconnecting and reconnecting power.
3. **Network switch** — Do not restart managed switches without IT authorization, as this will affect all connected users.

> **Important:** Do not restart shared or managed network infrastructure (core switches, routers, firewalls) without explicit authorization from the network team.

---

### Step 7 — Update or Reset the Network Adapter Driver (Windows)

If basic connectivity tests fail and no network infrastructure issue has been identified:

1. Open **Device Manager** (right-click the Start button and select Device Manager).
2. Expand **Network Adapters**.
3. Right-click the relevant adapter (Wi-Fi or Ethernet) and select **Update driver**.
4. Select **Search automatically for drivers** and apply any available update.
5. If no update is found, try selecting **Uninstall device**, then restarting the computer — Windows will reinstall the driver automatically on restart.

---

## Verification Steps

After troubleshooting:

1. Confirm the IP address shown by `ipconfig` is a valid organization address (not `169.254.x.x`).
2. Confirm that `ping <default-gateway>` succeeds.
3. Open a browser and navigate to an internal application and an external website to confirm both internal and internet connectivity are working.
4. If VPN access is required, attempt to connect the VPN after confirming basic network connectivity.

---

## When to Escalate

Escalate to the IT support team or network administrator if:

- More than one user or device is affected by the same connectivity problem.
- A managed network device (access point, switch, or router) appears to be down.
- The device cannot obtain a valid IP address even after `ipconfig /release` and `ipconfig /renew`.
- DNS problems persist after flushing the cache.
- The issue appears to be caused by a firewall rule or proxy configuration that the user cannot change.
- A specific internal application is unreachable but general internet access works (may indicate a firewall or routing issue for that application).
- The user's device is managed and driver changes or network configuration changes require administrator privileges.

---

## Information to Collect Before Escalating

| Item | Details |
|---|---|
| Number of affected users | One device or multiple? |
| Device type and OS | Windows laptop, macOS, desktop, etc. |
| Connection type | Wi-Fi or wired Ethernet |
| IP address shown by ipconfig | Confirm if it is a valid or APIPA address |
| Default gateway address | From ipconfig output |
| Result of pinging the gateway | Success or failure |
| Result of pinging 8.8.8.8 | Success or failure |
| Result of nslookup | DNS working or failing |
| Office location or building | Helps identify affected network segment |
| Time the issue started | To correlate with network events |

---

## Related Articles

- [VPN Troubleshooting](./vpn_troubleshooting.md)
- [Common IT Errors](./common_it_errors.md)
- [Outlook Troubleshooting](./outlook_troubleshooting.md)
