from server.hub import Hub
from simulators.catalog import download_fixture

# Rule IDs describe the behavior portrayed by the fixture.
RULES = {
    "console": ("medium", "T1059", "Console output followed an operator request. Check process creation and parentage."),
    "denied": ("high", None, "The endpoint rejected an instruction outside its demonstration allowlist."),
    "keys": ("high", "T1056.001", "Character batches followed an input-monitoring request. Compare with the normal focus summary."),
    "camera": ("medium", "T1125", "A camera request was followed by repeated image frames."),
    "av": ("high", "T1125", "Paired video and audio chunks followed a combined capture request. Audio also models T1123."),
    "mic": ("medium", "T1123", "An audio request produced consecutive timed waveform chunks."),
    "screen": ("medium", "T1113", "A screenshot request returned a synthetic desktop image."),
    "record": ("high", "T1113", "Repeated desktop frames followed a screen-recording request."),
    "startup": ("high", "T1547.001", "A fixture contains a user Run entry. Compare startup inventory before and after simulated logon."),
    "upload": ("medium", "T1041", "The endpoint sent a fixture over the existing control connection."),
    "download": ("medium", "T1105", "The controller delivered a named fixture to the endpoint."),
    "processes": ("info", "T1057", "The endpoint returned a process-list fixture."),
    "shutdown": ("medium", "T1529", "The simulated endpoint changed its power state."),
    "restart": ("medium", "T1529", "The simulated endpoint replayed a restart sequence."),
}


class AnalysisHub(Hub):
    def analyze(self, row):
        action = row["action"]
        frame = row["frame"]
        if frame["type"] != "result":
            return
        if action == "upload":
            chunks = [e["frame"].get("data") for e in self.events if e["session"] == row["session"]
                      and e["frame"]["type"] == "sample" and e["frame"].get("id") == frame["id"]]
            fixture = download_fixture()
            row["integrity"] = chunks == fixture["chunks"] and frame.get("sha256") == fixture["sha256"]
        if action in RULES:
            severity, technique, reason = RULES[action]
            row["alert"] = dict(severity=severity, technique=technique, reason=reason)

