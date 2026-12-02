# Architecture and protocol

The launcher asks for consent per logical endpoint before opening listeners. Each endpoint lives in its own asyncio task. Agent and controller sockets use IPv4 loopback exclusively. The controller binds a second loopback listener for a threaded HTTP dashboard. HTTP control calls enter the asyncio loop and acquire a control lock. The browser polls for incremental events every 350 ms. Each call returns up to 100 new events. A 3,000-event ring bounds memory and defines the export window.

## Wire format

One unsigned 32-bit big-endian length precedes one UTF-8 JSON object of 1–32,768 bytes. The length excludes the four-byte header. Every object has a string `type`. TCP may split any frame across reads. The decoder reads each part to its declared length.

| Direction | Type | Fields and behavior |
|---|---|---|
| Agent → hub | register | Synthetic agent alias and ephemeral token. The hub checks the alias, token and uniqueness. It omits the token from recorded events. |
| Hub → agent | welcome | Fresh session ID, also recorded on every session event. |
| Agent → hub → agent | heartbeat / ack | A pulse every two seconds and an immediate reply. An eight-second hub read timeout closes an idle session. |
| Hub → agent | play | Request ID and fixed action name. Download also contains the one permitted file fixture. |
| Agent → hub | sample | Request ID and ordered input batch, media frame or transfer chunk/progress. |
| Agent → hub | result | Request ID, completion status and fixture-specific evidence. Closing the request ends correlation. |
| Local | disconnected | Session closed. A running endpoint retries after one second. Cancelling the endpoint task stops retries. |

Example exchange after registration

```json
{"type":"play","id":"example01","action":"ping"}
{"type":"result","id":"example01","status":"completed","mode":"live transport","output":"Agent acknowledged this TCP request"}
```

Each active session owns a bounded 32-entry request queue. The endpoint processes each request sequentially. A scenario waits for all selected targets to respond before advancing. Requests and responses share an ID. The inspector shows elapsed time since dispatch including queueing on the endpoint and fixture processing. Use **TCP round trip** for a latency demonstration. Timeline times are UTC. Framed bytes count the application header and JSON payload. TLS and TCP overhead are outside this measurement.

## Capability and detection guide

| Demonstration | Evidence on screen | Defender interpretation |
|---|---|---|
| Registration / beacon | Session alias, changing ephemeral port, heartbeat and ack | Repeated timing on one flow can prompt investigation. Periodicity alone also occurs in monitoring software. |
| System identity / process fixture / console | Fixed LabOS identity, PID 407 fixture, console string, rejected instruction | Process discovery T1057 and command interpreter T1059 model the intended behavior. Correlate real process ancestry with network timing. |
| Input collection | Focus-only baseline, then two timestamped batches spelling DEMO ONLY | T1056.001. Inspect character events, request ID and batch timing. |
| Camera / microphone | Synthetic test animation, 250 ms WAV tone chunks, matching offsets for combined playback | T1125 video capture and T1123 audio capture. Seek device-access records during a real investigation. |
| Desktop / recording | Watermarked preview, one screenshot or five buffered frames | T1113 screen capture. Correlate repeated frames with process activity. |
| Startup | Mock HKCU Run artifact before and after simulated restart | T1547.001. Windows normally processes applicable Run entries at interactive logon. Inspect the owning process and startup value. |
| File movement | Base64 chunks, part count, byte length and SHA-256 | T1041 models an outbound transfer on the control channel. T1105 models inbound transfer. Filename and bytes are fixed. The hub validates uploaded chunks and digest. The endpoint compares the complete download manifest with its bundled fixture. |
| Shutdown / restart / session end | Ordered status labels in the result | T1529 applies to shutdown and reboot. Inspect the request origin. Session-end is a separate visual fixture. |

The comparison view and detections read synthetic inputs. A high-severity classroom rule describes the portrayed action. It does not establish real compromise. The process correlation in the inspector links the most recent process-list fixture in the same TCP session. Registration metadata, process IDs, input, media, startup entries and command outputs are synthetic. Socket endpoints, dispatch timing, reconnects, byte transfers and checksums are real.

## Data handling

The endpoint dispatcher accepts a fixed catalog. No interpreter, shell, device hook, registry call, remote path, file destination or power-control API participates. Transfer bytes come from a constant bundled path and remain in memory on receipt. Tokens exist in process memory and the dashboard link. The browser keeps its credential in tab session storage and removes it from the address bar. Static assets are public on loopback. State, controls and exports require the bearer credential. The launcher terminal provides the independent all-stop control.

PCAP export uses Wireshark Upper PDU encapsulation (link type 252), recorded timestamps, local addresses, ports and sanitized JSON. It reconstructs application messages. It cannot show TCP retransmissions, TLS records or packet-level timing. Export JSON preserves the original framed byte counts, analyst findings, session and request IDs.

Technique definitions can be checked in the [MITRE ATT&CK Enterprise technique catalog](https://attack.mitre.org/techniques/enterprise/).

