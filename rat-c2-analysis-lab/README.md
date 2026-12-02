# Signal Room

A Python malware-analysis classroom lab. Two consented endpoints communicate with a local controller over TCP. A browser dashboard lets a presenter dispatch named demonstrations, inspect framed messages, and investigate fixture-based alerts. Both endpoints run on the presenter’s computer.

## Start on Windows

1. Install Python 3.11 or later with the Python launcher. Open PowerShell in this folder.
2. Run `py demo.py`. On systems with a `python` command, use `python demo.py`.
3. Answer **y** separately for each endpoint you intend to run. Keep the marked terminal visible. A local browser tab opens using a fresh session credential.
4. Select the online endpoints, choose **A · Initial connection**, and click **Start**. Open an event to see its request ID, session, addresses, ports, timestamp, and framed byte count.
5. Choose **C · Surveillance behavior**, then **Defender**. Select an alert for its rule explanation and related event numbers. Return to **Operator** for playback controls.
6. Type **STOP** in the terminal and press Enter, or press **Ctrl+C**, to close the entire lab. **Disconnect selected** stops individual agents until you restart the launcher and consent again.

The runtime uses only the standard library. Use a current Edge, Chrome, or Firefox browser. No package installation, administrator rights, accounts, camera, or microphone are required.

## Presenter controls

| Control | Effect |
|---|---|
| Endpoint checkboxes | Target one endpoint or any selected group. |
| Start / Replay | Begin the selected playbook from its first step. A and E open fresh TCP sessions. |
| Pause / Resume | Hold the next scenario step. The current approved action finishes and heartbeats continue. |
| Reset | Clear playback state. Event history and completed evidence stay available. |
| Freeze view | Hold the traffic graph, timeline, and media preview for inspection while collection continues. |
| Send to selected | Run one named fixture independently of the scenario. |
| Export JSON / PCAP | Save the latest 3,000 events or a sanitized Wireshark application-PDU trace. |

The TCP port and dashboard port are assigned at startup. `py demo.py --agents 3 --port 8765 --no-browser` starts three consent prompts and prints the dashboard link. Treat the full link as a session credential. For optional TLS on the agent connection, supply `--cert lab.pem --key lab-key.pem` with a trusted PEM certificate valid for IP address 127.0.0.1 and its matching private key. The dashboard uses local HTTP. Keys are generated independently per run and endpoint.

## Project layout

| Directory | Contents |
|---|---|
| agent, server, protocol | Visible endpoint lifecycle, asyncio session hub, authenticated HTTP adapter, framing and capture export |
| simulators, fixtures | Fixed action catalog, synthetic images, tone and training evidence packet |
| scenarios, detection | Five playback sequences, request correlation and defender rules |
| dashboard | Responsive operator and defender views, self-hosted JavaScript and CSS |
| tests, docs | Integration tests, protocol reference and presenter guide |

## Verification

Run `py -m unittest discover -s tests -v`. Tests open ephemeral loopback listeners. They exercise simultaneous agents, timeouts, authentication, fragmented framing, replay, emergency disconnect, fixture restrictions, detection rules, exports and file integrity.

See the [architecture and protocol](docs/architecture.md) and [12-minute presenter guide](docs/presenter.md).

For the optional browser rehearsal, install Playwright for Python and Microsoft Edge, then run `py -m tests.browser_smoke`. It runs scenarios A–E with two endpoints and checks the preview, investigation view, downloads and disconnect. The optional TLS regression test uses the cryptography package to generate a temporary certificate.

