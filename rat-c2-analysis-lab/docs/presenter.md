# Twelve-minute presentation

| Time | Presenter's action | What the audience should see |
|---|---|---|
| 0–1 min | Start the launcher, consent to two endpoints and point out STOP in the terminal. Explain which data is synthetic. | Two online aliases. Only loopback addresses appear. |
| 1–3 min | Start A on both agents. Freeze the timeline after the first ping. Select register, heartbeat, play and result. | Fresh session IDs, sanitized registration, periodic heartbeats and a matching request/response pair. Compare ports and elapsed milliseconds. |
| 3–5 min | Resume the view. Start B on one agent. Switch to Defender and select the rejection. | A process fixture and console result followed by a high-severity rejection. Show how the request ID leads back to the protocol events. |
| 5–7 min | Start C on one endpoint. Compare the normal focus summary and character batch. Inspect a camera or desktop sample, then play the synthetic tone. | Input-monitoring alert, watermarked image sequence, audio chunks and a rise in application traffic. |
| 7–9 min | Run D. Expand the startup result and read its value name, data and hive. Explain the difference between a reboot and user logon. | The same fixture is visible before and after the restart sequence. The analyst labels it T1547.001. |
| 9–11 min | Run E. Pause before the next action, then resume. Inspect the uploaded file's final result. Switch between Operator and Defender. | Fresh connection, simulated discovery and surveillance, Run-key indicator and transfers. Upload result has integrity=true. |
| 11–12 min | Export JSON and PCAP. Show request IDs and explain how a real analyst would corroborate process, device and network evidence. Disconnect one endpoint, then use terminal STOP. | The disconnected agent stays offline while its peer continues until the whole lab shuts down. |

## Troubleshooting

- **No browser opened.** Copy the complete terminal URL including the fragment into a current browser on the same computer. Reopening a bookmarked URL without the credential returns a dashboard access error.
- **No online agents.** Answer y at a consent prompt. After an explicit disconnect, restart the launcher and consent again.
- **Fixed port unavailable.** Omit --port to select a free port.
- **Timeline looks stationary.** Use Resume view. Resume scenario playback separately if paused. Heartbeats should continue every two seconds.
- **Interrupted scenario.** Inspect disconnections, select online targets and use Replay. Reset preserves the investigation log.
- **No alerts in A.** Registration, identity, ping and heartbeats provide the baseline. B through E introduce rule-matched fixtures.
- **No sound.** Run Microphone fixture or Camera + audio, then use the media monitor's audio control. The browser requires a user gesture.
- **Certificate failure.** Check certificate dates, IP SAN, trusted PEM and matching key. The default loopback demo starts without any TLS options.
- **Need a clean evidence window.** Restart the lab. Export the current ring first if you need to preserve it.

