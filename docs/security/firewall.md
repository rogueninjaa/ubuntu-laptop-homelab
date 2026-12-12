# Host firewall review

I haven’t intentionally configured a host firewall. The collector received a permission error from UFW. The effective policy is unknown.

## Follow a packet

A client opening the Samba share initiates an inbound TCP connection to port 445 on the server. A port identifies an endpoint within a transport protocol. TCP provides an ordered, reliable byte stream. UDP sends individual datagrams without built-in delivery guarantees. DNS commonly starts with UDP and can also use TCP, so allowing just one transport on port 53 can cause intermittent failures.

When Pi-hole asks Quad9 for an answer, that request is outbound from the server. A stateful firewall can allow replies to existing requests while denying unsolicited inbound connections by default. A listening socket shows a local endpoint. A client test checks whether the whole path works.

The router can filter traffic crossing network boundaries. Two devices on the same LAN can communicate without traversing its Internet firewall. A host firewall filters traffic at the server. Linux provides packet processing hooks through Netfilter. nftables supplies a rules framework managed with `nft`. UFW is an Ubuntu frontend that can use iptables compatibility tools backed by nftables. Several tools can affect the same packet. Docker may forward published traffic to containers before ordinary host input rules apply. Tailscale may install its own rules for tunnel traffic.

## Read-only firewall review on the server

```sh
sudo ufw status verbose
sudo ufw show added
if command -v nft >/dev/null; then sudo nft list ruleset; fi
if command -v iptables-save >/dev/null; then sudo iptables-save; fi
if command -v ip6tables-save >/dev/null; then sudo ip6tables-save; fi
```

Keep the output local. The first command shows whether UFW is active and the second shows saved user rules. A permission error leaves the state unknown. Inspect input and forwarding hooks, policies, ordering and any Tailscale or Docker chains. The iptables tools can show the same rules as nftables. An inactive UFW can coexist with active kernel filtering. A missing tool limits what this check establishes. Also check `ip -brief address` and `sudo ss -lntup` locally to verify interfaces, address families, listeners and port owners.

## Proposed UFW policy for a separate maintenance window

This is a design for review. Start with allow outgoing and deny unsolicited incoming traffic after adding exceptions. Preserve existing forwarding behavior until you have checked for routing, exit-node and container dependencies. Confirm the actual administrator addresses, LAN ranges, IPv6 usage and interface names before selecting sources.

| Source and interface | Proposed inbound traffic | Reason |
| --- | --- | --- |
| Trusted administrator on wired LAN and authorized Tailscale peer on tailscale0 | TCP 22 | Keep both SSH paths available. |
| Home clients on wired LAN | UDP and TCP 53 | Pi-hole serves DNS over both transports. Add authorized tailnet clients only if they use this resolver. |
| Administrator on wired LAN | TCP 80 and 443 where used | Preserve the Pi-hole web interface and redirects after confirming the listeners. |
| Trusted file clients on wired LAN and authorized Tailscale peer on tailscale0 | TCP 445 | Modern Samba access by direct share address. Check for legacy NetBIOS use before restricting TCP 139 or UDP 137–138. |

Apply equivalent source restrictions to any required IPv6 traffic. Keep Tailscale’s own netfilter integration and review tailnet grants because an earlier accept rule may bypass UFW restrictions. Outbound connectivity generally suffices for Tailscale. An exception for its UDP listening port can help direct connections if testing shows a need. Docker port publishing can also bypass UFW. Revisit the policy before deploying containers.

For a syntax preview only, in an SSH session from the intended LAN admin computer, verify the current client, replace `LAN_INTERFACE` with the actual interface and confirm SSH uses TCP 22 before previewing a single rule.

```sh
printf '%s\n' "$SSH_CONNECTION"
sudo ufw --dry-run allow in on LAN_INTERFACE proto tcp from "${SSH_CONNECTION%% *}" to any port 22
```

Only use the preview after confirming the client address belongs to the trusted administrator and the session is a direct LAN connection. The preview does not activate any rules or prove reachability. Before eventual activation, arrange local console recovery, record existing policy and stage both admin paths first. Test fresh SSH sessions from LAN and Tailscale, DNS, web administration and Samba after activation. If newly enabled UFW blocks access, use the local console to restore the prior policy. Keep this work separate from the Ubuntu upgrade so the comparison has a clear cause.

[Ubuntu firewall guide](https://ubuntu.com/server/docs/firewalls/) · [Tailscale firewall modes](https://tailscale.com/docs/features/firewall-mode) · [Tailscale connectivity](https://tailscale.com/docs/reference/faq/firewall-ports) · [Docker firewall behavior](https://docs.docker.com/engine/network/packet-filtering-firewalls/)

A remote mistake can lock me out. An established SSH connection can survive while the next one fails. I will test from a second terminal with console access available and check both allowed and denied paths from devices I control.

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
