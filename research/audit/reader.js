"use strict";
(() => {
  const byId = id => document.getElementById(id);
  const data = JSON.parse(byId("study-data").textContent);
  const node = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    if (cls) el.className = cls;
    return el;
  };
  const list = (root, query) => Array.from(root.querySelectorAll(query));
  const link = (href, text) => {
    const a = node("a", text);
    if (href.startsWith("https://")) {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.append(" ↗");
    } else if (!href.startsWith("#")) throw Error("Unexpected reference");
    a.href = href;
    return a;
  };
  const active = (root, chosen) => {
    list(root, "button").forEach(b => b.setAttribute("aria-pressed", String(b === chosen)));
  };
  const covers = [487, 700, 1084];
  const comparisons = {
    487: ["The cut inside a clip", "The camera changes from the specimen to a close view of the fibres. The original clip counter missed it. The caption continues across the change.", "The small visual interruption is a distinct camera view. Its source is still the same clip."],
    700: ["A match at 29.17 seconds", "The roof ridge is about 98% of the apparent length of the deck line. The picture, the answer caption and the aligned first word arrive on the same frame.", "The two lines are hand marks in the image plane. The physical objects differ radically in scale."],
    1084: ["The cost outlasts the desk", "The spoken word “expensive” begins 113 ms before the picture changes. The line continues for about 572 ms and the card stays for 17 more frames.", "Review the association with the new chart. A deliberate sound bridge can still give the wrong impression."],
  };
  const pictures = Object.keys(data.pictures).length === 6;
  byId("fallback").hidden = pictures;
  const measure = points => {
    const ns = "http://www.w3.org/2000/svg";
    const el = (name, attrs) => {
      const shape = document.createElementNS(ns, name);
      Object.entries(attrs).forEach(([k, v]) => shape.setAttribute(k, v));
      return shape;
    };
    const svg = el("svg", {viewBox: "0 0 432 768", "aria-hidden": "true"});
    const [[x1, y1], [x2, y2]] = points;
    const shape = {x1, y1, x2, y2, "stroke-linecap": "round"};
    svg.append(el("line", {...shape, stroke:"#112e34", "stroke-width":"8"}));
    svg.append(el("line", {...shape, stroke:"#ffcf85", "stroke-width":"4"}));
    points.forEach(([cx,cy]) => svg.append(el("circle",{cx,cy,r:8,fill:"#fff6d9",stroke:"#112e34","stroke-width":3})));
    return svg;
  };
  let frame = 700;
  function showCut(f) {
    if (!covers.includes(f)) return;
    frame = f;
    const [title, body, label] = comparisons[f];
    active(byId("pick"), byId("pick").querySelector('[data-f="'+f+'"]'));
    byId("inspect").replaceChildren(node("h3", title), node("p", body));
    byId("figlabel").textContent = label;
    byId("trace").hidden = !pictures || f !== 700;
    byId("stills").replaceChildren();
    if (!pictures) return;
    [f-1,f].forEach((n,i) => {
      const fig = node("figure"), image = node("img");
      image.src = "data:image/jpeg;base64,"+data.pictures[n];
      const subject = {486:"Specimen",487:"Close-up of fibres",699:"Proposed runway at sea",700:"Test model roof on the lake",1083:"Brass dividers on an illustrative plan",1084:"Plane and ship over the Atlantic chart"};
      image.alt = "F"+n+" · "+subject[n];
      image.width = 432;
      image.height = 768;
      fig.append(image);
      if (f===700 && byId("axes").checked) fig.append(measure(i ? data.line.incoming : data.line.outgoing));
      fig.append(node("span", "F"+n,"f"));
      byId("stills").append(fig);
    });
  }
  byId("axes").onchange = () => showCut(frame);
  list(byId("pick"), "button").forEach(btn => btn.onclick = () => showCut(Number(btn.dataset.f)));
  showCut(frame);
  const names = ["Runway","Deck","Archive print","Convoy","Chart","Ice","Specimen","Fibres","Proposal","Model","Lake","Pipes","Summer","Cost","Range","Flight","Return to the lake","Wreck"];
  function view(key, i) {
    const v = data.sequence[key][i];
    const row = byId(key);
    active(byId("final"),row.children[i]);
    active(byId("sutro"),row.children[i]);
    const which = key === "final" ? "Habakkuk · "+names[i] : "Sutro Baths · View "+(i+1);
    const when = (v.first/24).toFixed(2)+"–"+(v.exclusive/24).toFixed(2)+" s";
    const amount = (v.frames/24).toFixed(2)+" s";
    const body = node("p", "F"+v.first+"–"+(v.exclusive-1)+" · "+amount+" long · Median image change over ½ second "+v.half_second_median.toFixed(2)+" on a 0–255 luma scale.");
    byId("view-read").replaceChildren(node("strong", which+" · "+when),body);
  }
  ["final","sutro"].forEach(key => {
    data.sequence[key].forEach((v, i) => {
      const btn = node("button");
      btn.style.flex = v.frames+" 1 0px";
      btn.title = (key === "final" ? names[i] : "Sutro "+(i+1))+" · "+(v.frames/24).toFixed(2)+" s";
      btn.setAttribute("aria-label",btn.title);
      btn.onclick = () => view(key,i);
      byId(key).append(btn);
    });
  });
  view("final",1);
  let seconds = 60;
  function calc() {
    const inputs = [byId("read"),byId("rest")];
    const [read, rest] = inputs.map(el => el.valueAsNumber);
    const valid = inputs.every(el => el.checkValidity()) && Number.isFinite(read+rest);
    const total = Math.max(read+rest,seconds);
    const balance = Number((seconds - read - rest).toFixed(2));
    byId("remaining").classList.toggle("warn",!valid || balance<0);
    byId("remaining").textContent = !valid ? "Check the two time entries." :
      balance === 0 ? "The timing fits exactly." :
      Math.abs(balance).toFixed(2)+(balance > 0 ? " seconds available" : " seconds over");
    byId("spoken").style.width = valid ? 100*read/total+"%" : "0%";
    byId("silence").style.width = valid ? 100*rest/total+"%" : "0%";
    byId("claim").textContent = !valid ? "Use a positive read and nonnegative pause time. Enter at most two decimals." :
      balance<0 ? "Remove a secondary point or move to a longer slot. The bar shows the entire overlong reading." :
      seconds>60 ? "This version crosses one minute. Check for active claims before scheduling the release." :
      "The chosen slot ends at the one-minute threshold. Confirm the encoded duration.";
    active(byId("slots"),byId("slots").querySelector('[data-duration="'+seconds+'"]'));
  }
  list(byId("slots"), "button").forEach(btn => btn.onclick = () => {seconds=Number(btn.dataset.duration);calc()});
  byId("read").oninput = byId("rest").oninput = calc;
  byId("reset-time").onclick = () => {
    seconds=60;
    byId("read").value = data.pilot.reading.reading_seconds[0];
    byId("rest").value = data.pilot.reading.pause_seconds;
    calc();
  };
  calc();

  const pretty = {Direct:"Direct links",Cyril:"Cyril",Marcelo:"Marcelo",Avery:"Avery", "Avery essay":"Avery essay",Wluha:"Wluha",Sammy:"Sammy",Stopslop:"Stopslop"};
  for (const [k,title] of Object.entries(pretty)) byId("where").add(new Option(title,k));
  let source = "entries",limit = 10;
  const query = byId("query"),choice=byId("choice"),where=byId("where");
  const normalize = s => s.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g,"");
  const words = s => normalize(s).trim().split(/\s+/).filter(Boolean);
  const terms = r => normalize(JSON.stringify(r)+" "+(r.mentions||[]).map(m => pretty[m.source]).join(" "));
  const record = row => {
    const root = node("details");
    const summary=node("summary");
    const project = !!row.name;
    const tag = row.decision || row.category;
    summary.append(node("span",tag,"tag "+(row.decision||"").toLowerCase()));
    summary.append(node("strong",row.name||"@"+row.author+" · "+row.title));
    summary.append(node("span",row.action,"explain"));
    const content = node("div",undefined,"record");
    const actions=node("div",undefined,"actions");
    if (project) {
      if (row.decision) {
        const license = row.license && row.license !== "NOASSERTION" ? row.license : "not identified";
        content.append(node("p","Index revision "+row.commit.slice(0,10)+" · Repository licence "+license+". Check code, models and assets separately."));
        const sources=node("ul");
        row.mentions.forEach(m => {
          const li = node("li");
          li.append(link(m.target,pretty[m.source]+" · "+m.slot+" · pinned path"));
          if (m.status) li.append(" · ",link(m.status,"post"));
          sources.append(li);
        });
        content.append(sources);
      }
      const details = node("details");
      details.append(node("summary","Reviewed files · "+row.files.length));
      const files=node("ul");
      row.files.forEach(f => {
        const li = node("li");
        li.append(link("https://github.com/"+f.repo+"/blob/"+f.commit+"/"+f.path, f.commit.slice(0,8)+" · "+f.path));
        files.append(li);
      });
      details.append(files);
      content.append(details);
    } else {
      content.append(node("p",row.evidence+" · "+row.date+" UTC"), node("p",row.observation),node("p",row.limit));
      actions.append(link(row.url,"Original post"));
      actions.append(link("#read-audit-posts","Post study"));
    }
    actions.append(link(row.study,project ? "Read the comparison" : "Related chapter"));
    content.append(actions);
    root.append(summary,content);
    return root;
  };
  const order = ["krillinai/OpenCreator","OpenMontageInc/OpenMontage","alchaincyf/huashu-motion","CharlieDreemur/Anyone3D"];
  const rank = row => order.indexOf(row.name)===-1 ? 100 : order.indexOf(row.name);
  data.entries.sort((a,b)=>rank(a)-rank(b)||a.name.localeCompare(b.name,"en"));
  const cached = new Map([...data.entries,...data.posts,...data.other].map(v => [v,terms(v)]));
  function refresh(reset=true) {
    if(reset)limit=10;
    const first=source==="entries";
    byId("status-filter").hidden=byId("from-filter").hidden=!first;
    active(byId("groups"),byId("groups").querySelector('[data-show="'+source+'"]'));
    const filter=words(query.value);
    const matched=data[source].filter(row =>
      (!first || ((!choice.value || choice.value===row.decision) && (!where.value || row.mentions.some(m=>m.source===where.value)))) &&
      filter.every(t=>cached.get(row).includes(t)));
    if (first && where.value) matched.sort((a,b)=>a.mentions.find(m=>m.source===where.value).slot-b.mentions.find(m=>m.source===where.value).slot);
    const shown=matched.slice(0,limit);
    const slots = first && where.value ? matched.reduce((n,r)=>n+r.mentions.filter(m=>m.source===where.value).length,0) : null;
    byId("count").textContent = "Showing "+shown.length+" of "+matched.length+(source==="posts"?" posts":" projects")+(slots===null?"":" · "+slots+" list entries");
    byId("results").replaceChildren(...shown.map(record));
    if(!matched.length)byId("results").append(node("p","No match. Try a shorter term or reset the filters."));
    byId("more").hidden=shown.length===matched.length;
    byId("more").textContent="Show all "+matched.length;
  }
  function resetFilters() {query.value=where.value=choice.value="";refresh()}
  list(document,"[data-show]").forEach(btn=>btn.addEventListener("click",()=>{source=btn.dataset.show;resetFilters()}));
  byId("clear").onclick=resetFilters;
  byId("more").onclick=()=>{limit=200;refresh(false)};
  query.oninput=choice.onchange=where.onchange=()=>refresh();
  refresh();

  const filters=byId("collection"),find=byId("find");
  const books=list(byId("library"),"a.paperlink").map(a => [a,normalize(byId(a.hash.slice(1)).textContent)]);
  function searchLibrary() {
    const filter=words(find.value);
    let count=0;
    books.forEach(([a,text])=>{
      a.hidden=!!((filters.value && filters.value!==a.dataset.group)||filter.some(t=>!text.includes(t)));
      if (!a.hidden) count+=1;
    });
    byId("matches").textContent=count+" of "+books.length+" chapters";
  }
  filters.onchange=find.oninput=searchLibrary;
  byId("clear-library").onclick=()=>{filters.value=find.value="";searchLibrary()};
  searchLibrary();
  const reader=byId("reader"),front=byId("front");
  const originalTitle=document.title;
  let lastScroll=0,lastLink=null,previous="#library",returning=false;
  document.addEventListener("click",e=>{
    const a=e.target.closest("a");
    if (!a || !a.getAttribute("href").startsWith("#read-") || front.hidden) return;
    lastScroll=window.scrollY;
    lastLink=a;
    previous=location.hash || "#top";
  });
  function route() {
    let id=location.hash.slice(1);
    try { id=decodeURIComponent(id) } catch { id="top" }
    const target=byId(id || "top");
    const chosen=target && target.closest("article.paper");
    front.hidden=!!chosen;
    reader.hidden=!chosen;
    list(reader,"article.paper").forEach(el=>el.hidden=el!==chosen);
    document.title=chosen?chosen.querySelector("h1").textContent+" · Pika Studio":originalTitle;
    if (returning && !chosen) {
      window.scrollTo(0,lastScroll);
      if (lastLink && lastLink.isConnected) lastLink.focus({preventScroll:true});
    } else if(chosen && chosen===target) {
      window.scrollTo(0,0);
      byId("return").focus({preventScroll:true});
    } else if (target) target.scrollIntoView({block:"start"});
    returning=false;
  }
  byId("return").onclick=()=>{returning=!!lastLink;location.hash=previous};
  window.addEventListener("hashchange",route);
  route();
})();
