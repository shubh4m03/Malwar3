"""One-command launcher for the loopback classroom lab."""
import argparse
import asyncio
import ssl
import sys
from threading import Thread
import webbrowser

from agent.endpoint import Endpoint
from detection.rules import AnalysisHub
from scenarios.playbook import Player, SCENARIOS
from server.web import serve
from simulators.catalog import ACTIONS, playback


class Lab:
    def __init__(self, names, client_tls=None):
        self.hub = AnalysisHub(names)
        self.player = Player(self.hub)
        self.client_tls = client_tls
        self.tasks = {}
        self.control_lock = asyncio.Lock()

    def launch(self, name):
        endpoint = Endpoint(name, self.hub.keys[name], self.hub.port, playback, self.client_tls)
        self.tasks[name] = asyncio.create_task(endpoint.run())

    async def stop(self, names):
        for name in list(names):
            task = self.tasks.pop(name, None)
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def control(self, data):
        async with self.control_lock:
            return await self.apply_control(data)

    async def apply_control(self, data):
        op = data.get("op")
        if op == "reset":
            await self.player.reset()
        elif op == "pause":
            self.player.pause()
        else:
            names = data.get("targets")
            if (not isinstance(names, list) or not names or len(set(names)) != len(names)
                    or any(n not in self.hub.sessions for n in names)):
                raise ValueError("Select connected endpoints")
            if op == "stop":
                await self.stop(names)
            elif op == "action" and data.get("action") in ACTIONS:
                for name in names:
                    self.player.issue(name, data["action"])
            elif op == "start" and data.get("scenario") in SCENARIOS:
                code = data["scenario"]
                if code in ("A", "E"):
                    await self.player.reset()
                    previous = {name:self.hub.sessions[name].sid for name in names}
                    for name in names:
                        self.hub.sessions[name].writer.close()
                    async with asyncio.timeout(5):
                        while any(n not in self.hub.sessions or self.hub.sessions[n].sid == previous[n] for n in names):
                            await asyncio.sleep(.05)
                await self.player.start(code, names)
            else:
                raise ValueError("Unknown control")
        return {"ok": True}

    async def snapshot(self, after, export):
        rows = [e for e in self.hub.events if e["seq"] > after]
        if export:
            return dict(format="lab-events-v1", events=rows)
        return dict(events=rows[:100], online={n:s.sid for n,s in self.hub.sessions.items()},
                    agents=list(self.hub.keys), port=self.hub.port, state=self.player.state,
                    scenarios={k:v[0] for k,v in SCENARIOS.items()}, actions=ACTIONS)


async def main(args):
    names = []
    for i in range(1, args.agents+1):
        name = f"station-{i:02}"
        answer = input(f"Start visible CYBERSECURITY DEMO AGENT {name} on this computer? [y/N] ")
        if answer.strip().lower() in ("y", "yes"):
            names.append(name)
    if not names:
        return
    server_tls = client_tls = None
    if args.cert:
        server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server_tls.load_cert_chain(args.cert, args.key)
        client_tls = ssl.create_default_context(cafile=args.cert)
    lab = Lab(names, client_tls)
    await lab.hub.start(server_tls)
    http = None
    try:
        http, url = serve(lab, args.port)
        for name in names:
            lab.launch(name)
        print("CYBERSECURITY DEMO AGENT | " + ", ".join(names), flush=True)
        print("Emergency stop: Ctrl+C or type STOP and press Enter. Dashboard:", url, flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        loop = asyncio.get_running_loop()
        halt = asyncio.Event()

        def terminal():
            for line in sys.stdin:
                if line.strip().upper() == "STOP":
                    loop.call_soon_threadsafe(halt.set)
                    return

        Thread(target=terminal, daemon=True).start()
        await halt.wait()
    finally:
        await lab.player.reset()
        await lab.stop(list(lab.tasks))
        lab.hub.listener.close()
        await lab.hub.listener.wait_closed()
        if http:
            await asyncio.to_thread(http.shutdown)
            http.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--agents", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--cert", help="Trusted PEM server certificate with IP SAN 127.0.0.1")
    parser.add_argument("--key", help="PEM private key for the server certificate")
    args = parser.parse_args()
    if bool(args.cert) != bool(args.key):
        parser.error("Supply both --cert and --key")
    try:
        asyncio.run(main(args))
    except KeyboardInterrupt:
        pass

