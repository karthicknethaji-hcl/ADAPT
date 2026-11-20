# Change request: M3 outcome, the network path the two live smoke calls used

**Date:** 21 Nov 2026 | **Milestone:** M0 (decision for M3) | **Raised by:** Claude Code | **Specs affected:** 02 (section 4.9 and the readiness gates in spec 00 section 9)
**Status:** Diagnosis done with no live call and no change to `.env`. The gateway now builds its HTTP client from explicit settings (commit `bd582b3`). Nothing here is a spec edit.

## 1. What was diagnosed

Run from a process of the same kind as the one that ran the first smoke call (the Claude Code PowerShell tool), using this project's Python 3.14.2 and `anthropic` 2.12.0. Names are listed; proxy values are reduced to host and port.

| Check | Result |
|---|---|
| `HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY`, `NO_PROXY`, `SSL_CERT_FILE`, `SSL_CERT_DIR`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS` | None of the nine is set |
| Windows registry (current user): proxy enabled, proxy server, PAC file (`AutoConfigURL`), auto-detect | `ProxyEnable` 0, no proxy server, no PAC file, no auto-detect. `proxy_bypass("api.anthropic.com")` is false |
| `urllib` proxy settings, environment plus registry | None |
| The HTTP client the first version of the gateway used (the SDK's default client) | It chose a direct `HTTPTransport`. No proxy mount was registered |
| TLS trust of that client | A `truststore` SSL context, which is the **Windows certificate store**, with certificates required and hostname checking on. It was not the bundled `certifi` file |

## 2. How the default trust works (read from the installed library)

`httpx2` calls `httpcore2.default_ssl_context`. If `SSL_CERT_FILE` is set it uses that file; else if `SSL_CERT_DIR` is set it uses that folder; else on Windows and macOS it uses `truststore`, the operating system store. `trust_env=False` switches off only the two variables, so the default stays the OS store.

## 3. What can and cannot be established

- **First call** (the build session, via the PowerShell tool): no proxy and no certificate variable was set in a process like that one, and the client chose a direct connection with the OS store. This was established by building the same client in that kind of process, not by observing the call itself, which predates the network lines in the smoke output.
- **Second call** (Nethaji, in his own terminal): the registry settings are per user and so are the same. The shell's environment variables there cannot be seen from here. This command, run in that terminal, prints the names that are set and no values:

```powershell
'HTTPS_PROXY','HTTP_PROXY','ALL_PROXY','NO_PROXY','SSL_CERT_FILE','SSL_CERT_DIR','REQUESTS_CA_BUNDLE','CURL_CA_BUNDLE','NODE_EXTRA_CA_CERTS' | Where-Object { [Environment]::GetEnvironmentVariable($_) }
```

- **Would an allow-list that ignores ambient settings have failed those calls?** On the evidence above, no for the first call: nothing ambient was in play, so ignoring the shell changes nothing, **provided the default trust stays the Windows certificate store**. An allow-list that built its own context from `certifi` instead would have dropped the OS store, and on a network that inspects TLS with a root certificate installed in Windows it could have failed. The gateway therefore keeps the library default for trust, and a test pins it. For the second call it is unknown only if his terminal had a proxy or certificate variable set.

## 4. What the gateway does now

| Setting | Meaning |
|---|---|
| `ANTHROPIC_PROXY` unset (default) | A direct connection, as the two calls used |
| `ANTHROPIC_PROXY=http://host:port` | Use that proxy. The URL may carry a user and password, so it is a secret: it is never printed, and only host and port are shown |
| `ANTHROPIC_CA_BUNDLE` unset (default) | Trust the operating system certificate store, as the two calls used |
| `ANTHROPIC_CA_BUNDLE=path` | Trust only that PEM file. It **replaces** the OS store, so it must hold the public roots as well as any corporate root |
| Anything in the shell | Ignored: proxy variables, `SSL_CERT_FILE`, `SSL_CERT_DIR`, netrc. Also ignored: the Windows registry proxy, which `trust_env` would otherwise have followed |

**Values Nethaji must put in `.env` for this laptop and network: none.** Both settings stay unset and reproduce what worked. They matter only on a network that differs, such as the venue on Monday: a required proxy goes in `ANTHROPIC_PROXY`; a TLS-inspection root that is not in the Windows store goes in a bundle for `ANTHROPIC_CA_BUNDLE`. A PAC file is not supported by this library and would need its proxy address set explicitly.

The smoke script prints "Proxy in use", "Certificate trust" and "Certificate verification", read back from the client the gateway built, and prints a line only when it could be confirmed.

## 5. The Agent SDK compared with the plain SDK

- **Established here:** the plain Python SDK path on this laptop is a direct connection that trusts the Windows certificate store, with no ambient proxy.
- **Not established:** how Product Studio reaches the API. As general knowledge, not verified: the Claude Agent SDK drives the Claude Code runtime, a separate Node program with its own proxy and certificate handling, which reads variables such as `HTTPS_PROXY` and `NODE_EXTRA_CA_CERTS`. None of those is set in the shell that was inspected, so if Product Studio relies on a proxy or an extra certificate, it is configured inside its own launcher or code. I have not read that code. If it is needed, tell me the path and why, and Nethaji decides.

## 6. Needs your decision
- Confirm that the default (direct connection, OS certificate store) is the right default for Monday's venue, or run the one-liner above on that network first.
- Whether the Product Studio launcher should be read to settle section 5.
