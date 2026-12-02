"use strict";
const el = id => document.getElementById(id);
const token = location.hash.slice(1) || sessionStorage.getItem("labToken");
sessionStorage.setItem("labToken", token || "");
history.replaceState(null, "", location.pathname);
let events = [], cursor = 0, frozen = null, defense = false, agentSignature = "", online = {};
let lastMedia = 0, lastAudio = 0, current = null;
const selected = () => [...document.querySelectorAll("#agents input:checked:enabled")].map(n => n.value);

async function api(path, data) {
  const options = {headers: {Authorization: "Bearer " + token}};
  if (data) Object.assign(options, {method:"POST", body:JSON.stringify(data)});
  const response = await fetch(path, options);
  const value = await response.json();
  if (!response.ok) throw Error(value.error || response.statusText);
  return value;
}
function addOptions(id, items) {
  if (!el(id).options.length) for (const [key, name] of Object.entries(items))
    el(id).add(new Option(id === "scenario" ? key + " · " + name : name, key));
}
function inspect(row) {
  current = row;
  const related = (frozen || events).filter(e => e.session === row.session &&
    (row.frame.id ? e.frame.id === row.frame.id : e.frame.type === row.frame.type));
  const detail = {...row, source:row.direction.startsWith("hub") ? row.hub : row.peer,
    destination:row.direction.startsWith("hub") ? row.peer : row.hub,
    related_events:related.map(e => e.seq)};
  if (defense) detail.investigation = (frozen || events).filter(e => e.session === row.session &&
    e.action === "processes" && e.frame.type === "result" && e.seq <= row.seq).slice(-1).map(e => e.frame.output);
  el("inspect").textContent = JSON.stringify(detail, (k,v) => ["png","wav"].includes(k) ?
    "[fixture media, " + v.length + " base64 characters]" : v, 2);
}
function render() {
  const stream = frozen || events;
  for (const node of document.querySelectorAll("#agents .power")) {
    const state = stream.findLast(e => e.agent === node.dataset.name &&
      (e.frame.simulated_state || e.frame.type === "register"));
    node.textContent = state?.frame.simulated_state ? " · simulated: " + state.frame.simulated_state : "";
  }
  const alerts = stream.filter(e => e.alert);
  const normal = stream.findLast(e => e.action === "normal" && e.frame.output);
  const keys = stream.findLast(e => e.action === "keys" && e.frame.events);
  if (normal) el("baseline").textContent = normal.agent + " · 1 focus change · 0 characters";
  if (keys) el("buffer").textContent = keys.agent + " · latest batch · " + keys.frame.events.map(k => k.key).join("");
  el("alerts").textContent = alerts.length;
  el("count").textContent = stream.at(-1)?.seq || 0;
  const subset = (defense ? alerts : stream).slice(-70).reverse();
  const body = document.createDocumentFragment();
  for (const e of subset) {
    const tr = document.createElement("tr");
    const title = [e.frame.type, e.action || e.frame.action, e.alert?.technique].filter(Boolean).join(" · ");
    for (const value of [e.time.slice(11,23), e.agent, title, e.bytes]) {
      const td = tr.insertCell(); td.textContent = value;
    }
    tr.className = e.alert?.severity || ""; tr.tabIndex = 0;
    tr.onclick = () => inspect(e);
    tr.onkeydown = ev => { if (ev.key === "Enter") inspect(e); };
    body.append(tr);
  }
  el("rows").replaceChildren(body);
  const end = frozen && stream.length ? Date.parse(stream.at(-1).time) : Date.now();
  const bins = Array(30).fill(0);
  for (const e of stream) {
    const slot = 29-Math.floor((end-Date.parse(e.time))/1000);
    if (slot >= 0 && slot < 30) bins[slot] += e.bytes;
  }
  const peak = Math.max(1,...bins);
  el("traffic").replaceChildren(...bins.map(bytes => {
    const bar = document.createElement("b"); bar.style.height = (2+32*bytes/peak)+"px";
    bar.title = bytes+" bytes/s"; return bar;
  }));
  const picture = stream.findLast(e => e.frame.png);
  if (picture && picture.seq !== lastMedia) {
    lastMedia = picture.seq; el("picture").src = "data:image/png;base64,"+picture.frame.png;
    el("picture").hidden = false; el("media").textContent = picture.agent+" · "+picture.action+" · frame "+picture.frame.sequence;
  }
  const sound = stream.findLast(e => e.frame.wav);
  if (sound && sound.seq !== lastAudio) {
    lastAudio = sound.seq; el("audio").src = "data:audio/wav;base64,"+sound.frame.wav; el("audio").hidden = false;
  }
}
async function poll() {
  try {
    const s = await api("/state?after="+cursor);
    addOptions("scenario", s.scenarios); addOptions("action",s.actions);
    online = s.online;
    const signature = JSON.stringify([online,s.agents]);
    if (signature !== agentSignature) {
      const previous = [...document.querySelectorAll("#agents input:checked")].map(n => n.value);
      const first = !agentSignature;
      el("agents").replaceChildren(...s.agents.map(name => {
        const label = document.createElement("label"); label.className = "agent";
        const box = document.createElement("input"); box.type="checkbox"; box.value=name;
        box.disabled = !online[name]; box.checked = first || previous.includes(name);
        const power=document.createElement("span"); power.className="power"; power.dataset.name=name;
        label.append(box, " "+name+" · "+(online[name] ? "online" : "offline"), power); return label;
      }));
      agentSignature=signature;
    }
    el("active").textContent=Object.keys(online).length+" / "+s.agents.length;
    el("port").textContent=s.port;
    el("status").textContent=[s.state.status,s.state.action,s.state.reason].filter(Boolean).join(" · ");
    el("pause").textContent=s.state.status==="paused" ? "Resume" : "Pause";
    if (s.events.length) {
      events=events.concat(s.events).slice(-3000); cursor=events.at(-1).seq;
      if (!frozen) {
        render();
        const flow=document.querySelector(".flow"); flow.classList.remove("pulse");
        void flow.offsetWidth; flow.classList.add("pulse");
      }
    }
    el("indicator").textContent="CYBERSECURITY DEMO AGENT · CONNECTED";
  } catch (e) {el("indicator").textContent="DASHBOARD OFFLINE"; el("notice").textContent=e.message;}
  setTimeout(poll,350);
}
for (const [id,op] of Object.entries({start:"start",replay:"start",reset:"reset",pause:"pause",dispatch:"action",stop:"stop"})) {
  el(id).onclick=async () => {
    try { await api("/control",{op,targets:selected(),scenario:el("scenario").value,action:el("action").value});
      el("notice").textContent="";
    } catch(e) {el("notice").textContent=e.message;}
  };
}
for (const id of ["operator","defender"]) el(id).onclick=() => {
  defense=id==="defender";
  el("comparison").hidden=!defense;
  for (const tab of ["operator","defender"]) el(tab).setAttribute("aria-pressed",tab===id);
  document.querySelector("aside").hidden=defense;
  document.querySelector(".layout").classList.toggle("investigation",defense);
  el("timeline").textContent=defense ? "Detection timeline" : "Protocol timeline";
  render();
  const row=defense ? (frozen || events).findLast(e=>e.alert) : current;
  if(row) inspect(row); else el("inspect").textContent="Awaiting detection evidence.";
};
el("freeze").onclick=() => { frozen=frozen ? null : events.slice(); el("freeze").textContent=frozen ? "Resume view" : "Freeze view"; render(); };
for (const id of ["export","pcap"]) el(id).onclick=async () => {
  try {
    let blob;
    if (id === "export") {
      blob=new Blob([JSON.stringify(await api("/export"),null,2)],{type:"application/json"});
    } else {
      const response=await fetch("/pcap",{headers:{Authorization:"Bearer "+token}});
      if (!response.ok) throw Error("Capture export failed");
      blob=await response.blob();
    }
    const a=document.createElement("a");
    a.href=URL.createObjectURL(blob);
    a.download=id==="export" ? "signal-room-events.json" : "signal-room.pcap";
    a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),2000);
  } catch(e) {el("notice").textContent=e.message;}
};
poll();

