// SintezLab - interfeys mantig'i
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const F = Charts.fmt;
const pct = (v, d = 1) => F(v * 100, d) + " %";

const MODELS = [
  { key: "GaussianCopula", name: "Gauss kopulasi", short: "Kopula", icon: "zap", color: "#7c4dff", bg: "#f1ecff", tag: ["Tavsiya", "b-ok"],
    note: "Tez va barqaror, har qanday hajmda", m: [3, 3, 2],
    desc: "Har bir ustunning taqsimoti alohida o'rganiladi, ustunlar orasidagi bog'liqlik bitta korrelyatsiya matritsasi bilan ifodalanadi.",
    plus: ["Bir soniyada ishlaydi", "Kam ma'lumotda ham aniq"], minus: ["Faqat chiziqli bog'liqliklar"] },
  { key: "CTGAN", name: "CTGAN", short: "CTGAN", icon: "network", color: "#12a189", bg: "#e3f6f2", tag: ["Sekin", "b-warn"],
    note: "GAN · murakkab bog'liqliklar uchun", m: [1, 2, 3],
    desc: "Generator soxta yozuv yaratadi, diskriminator uni haqiqiysidan ajratishga urinadi. Shart vektori kam uchraydigan toifalarni ham o'rgatadi.",
    plus: ["Nochiziqli bog'liqliklarni o'rganadi", "Yozuvlarni ko'chirmaydi"], minus: ["Ko'p ma'lumot va vaqt talab qiladi"] },
  { key: "TVAE", name: "TVAE", short: "TVAE", icon: "layers", color: "#f59e0b", bg: "#fff4dc", tag: ["Ehtiyot", "b-bad"],
    note: "Variatsion avtoenkoder", m: [2, 2, 1],
    desc: "Yozuv kichik o'lchamli yashirin fazoga siqiladi va qayta tiklanadi; yangi yozuvlar yashirin fazodan tasodifiy nuqtalar olib yaratiladi.",
    plus: ["Barqaror o'qitiladi", "Foydalilik yuqori"], minus: ["Yozuvlarni yodlab olishga moyil"] },
  { key: "DP-Marginal", name: "DP-Marginal", short: "DP", icon: "lock", color: "#e5484d", bg: "#fdecec", tag: ["Kafolat", "b-p"],
    note: "ε-differensial maxfiylik", m: [3, 1, 3],
    desc: "Har bir ustun gistogrammasiga Laplas shovqini qo'shiladi. Maxfiylik matematik isbotlangan, ammo ustunlar orasidagi bog'liqlik yo'qoladi.",
    plus: ["Qat'iy matematik kafolat", "Ustun statistikasi aniq"], minus: ["Bog'liqliklar saqlanmaydi"] },
];
const MD = Object.fromEntries(MODELS.map(m => [m.key, m]));
const PAGES = [
  ["Boshqaruv paneli", "To'rtta generativ model UCI Adult ma'lumotlarida qanday natija berdi"],
  ["Sintetik nusxa yaratish", "Jadval yuklang — tizim tozalaydi, sintetik nusxa yaratadi va sifat hisobotini beradi"],
  ["Tarix", "Veb-ilova va avtomatik papka orqali yaratilgan barcha nusxalar"],
  ["Usullar va baholash mezonlari", "Tizim qanday ishlaydi va natijalar qanday o'lchanadi"],
];
let S = {}, chosen = null, histFilter = "all", HIST = [];

// ---------------- umumiy ----------------
function show(i) {
  $$(".page").forEach((p, k) => p.classList.toggle("on", k == i));
  $$("#menu a").forEach((a, k) => a.classList.toggle("on", k == i));
  $("#title").textContent = PAGES[i][0]; $("#subtitle").textContent = PAGES[i][1];
  history.replaceState(null, "", "#" + i);
  if (i == 2) loadHistory();
}
function toast(msg, ic = "check") {
  const t = $("#toast"); t.innerHTML = icon(ic, 16) + msg; t.classList.add("on");
  clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("on"), 2600);
}
function step(n) {
  $$("#stepper .st").forEach((s, k) => { s.classList.toggle("on", k == n); s.classList.toggle("done", k < n); s.querySelector("span").innerHTML = k < n ? icon("check", 14).replace('<circle cx="12" cy="12" r="9"/>', "") : k + 1; });
}
const safeOf = m => m.exact_copies <= m.exact_holdout * 1.5 + 0.01 && m.dcr_ratio >= 0.8;
const badge = (ok, a = "xavfsiz", b = "xavf bor") => `<span class="badge ${ok ? "b-ok" : "b-bad"}">${icon(ok ? "shield" : "shieldAlert", 12)}${ok ? a : b}</span>`;
const level = (v, g, o) => v >= g ? ["b-ok", "yaxshi"] : v >= o ? ["b-warn", "o'rtacha"] : ["b-bad", "past"];
const bar = (v, c) => `<span class="bar-cell"><i><b style="width:${Math.max(4, Math.min(100, v * 100))}%;background:${c}"></b></i><span class="num">${F(v, 3)}</span></span>`;

// ---------------- 1. Boshqaruv paneli ----------------
function dashboard() {
  const m = S.metrics, names = MODELS.map(x => x.key).filter(k => m[k]);
  const real = m.Real.utility.roc_auc;
  const safe = names.filter(n => safeOf(m[n].privacy));
  const best = safe.reduce((a, b) => m[a].utility.roc_auc >= m[b].utility.roc_auc ? a : b);
  $("#kpis").innerHTML = [
    ["database", "t-p", F(S.dataset.rows || 48842, 0), "yozuv · UCI Adult (15 ustun)"],
    ["cpu", "t-k", names.length, "generativ model taqqoslandi"],
    ["trophy", "t-o", MD[best].name, `tavsiya etiladi · AUC ${F(m[best].utility.roc_auc, 3)}`],
    ["shield", "t-g", `${safe.length} / ${names.length}`, "model maxfiylik testidan o'tdi"],
  ].map(([i, c, b, s]) => `<div class="kpi"><div class="t ${c}">${icon(i, 21)}</div><div><b>${b}</b><span>${s}</span></div></div>`).join("");
  Charts.bars($("#cQuality"), {
    labels: names.map(n => MD[n].name),
    series: [
      { name: "Ustunlar o'xshashligi", data: names.map(n => m[n].column_similarity), color: "#7c4dff" },
      { name: "Bog'liqlik o'xshashligi", data: names.map(n => m[n].correlation_similarity), color: "#ec407a" },
      { name: "Foydalilik (TSTR / haqiqiy)", data: names.map(n => m[n].utility.roc_auc / real), color: "#26a69a" },
    ], vfmt: v => F(v, 3), yfmt: v => F(v, 1),
    note: i => `O'qitish vaqti: ${F(m[names[i]].seconds, 1)} s · bosing — usul haqida`,
    onClick: () => show(3),
  });
  Charts.bars($("#cPrivacy"), {
    horizontal: true, padL: 120, labels: names.map(n => MD[n].name),
    series: [{ name: "DCR nisbati", data: names.map(n => m[n].privacy.dcr_ratio), colors: names.map(n => safeOf(m[n].privacy) ? MD[n].color : "#e5484d") }],
    vfmt: v => F(v, 2),
    note: i => { const p = m[names[i]].privacy; return `Aniq nusxalar: ${pct(p.exact_copies)} (tabiiy daraja ${pct(p.exact_holdout)}). ${safeOf(p) ? "Yozuvlar ko'chirilmagan." : "Model o'qitish yozuvlarini yodlab olgan!"}`; },
  });
  $("#tMetrics").innerHTML = `<thead><tr><th>Model</th><th>Vaqt</th><th>Ustunlar</th><th>Bog'liqlik</th><th>TSTR AUC</th><th>Maxfiylik</th></tr></thead>
    <tbody><tr><td><span class="mdot" style="background:#455a64"></span>Haqiqiy ma'lumot</td><td>—</td><td class="num">1,000</td><td class="num">1,000</td><td class="num"><b>${F(real, 3)}</b></td><td><span class="badge b-n">asos</span></td></tr>
    ${names.map(n => { const x = m[n]; return `<tr><td><span class="mdot" style="background:${MD[n].color}"></span>${MD[n].name}</td><td class="num">${F(x.seconds, 1)} s</td>
      <td>${bar(x.column_similarity, MD[n].color)}</td><td class="num">${F(x.correlation_similarity, 3)}</td><td class="num">${F(x.utility.roc_auc, 3)}</td>
      <td title="Aniq nusxalar: ${pct(x.privacy.exact_copies)}">${badge(safeOf(x.privacy))}</td></tr>`; }).join("")}</tbody>`;
}

// jonli tarix va avtomatik rejim holati
async function live() {
  try {
    const h = await (await fetch("/api/history?limit=7")).json();
    $("#status").classList.remove("off"); $("#status").lastChild.textContent = "Server faol";
    $("#histCount").textContent = h.jami;
    $("#liveSub").textContent = `Jami ${h.jami} ta nusxa · har 10 soniyada yangilanadi`;
    $("#autoQueue").textContent = `Navbat: ${h.kutilmoqda}`;
    const j = h.jurnal[0]; $("#autoLast").textContent = j ? `oxirgisi ${j.vaqt.slice(11, 16)}` : "hali fayl yo'q";
    $("#tLive").innerHTML = h.tarix.length ? `<thead><tr><th>Vaqt</th><th>Jadval</th><th>Model</th><th>Maxfiylik</th><th></th></tr></thead><tbody>` +
      h.tarix.map(r => `<tr><td class="num">${r.vaqt.slice(11, 16)}</td><td title="${r.fayl}">${cut(r.fayl.replace(".csv", ""), 18)}${r.avtomatik ? ' <span class="badge b-p">avto</span>' : ""}</td>
        <td title="Ustunlar o'xshashligi ${F(r.ustun, 3)}"><span class="mdot" style="background:${MD[r.model].color}"></span>${MD[r.model].short}</td>
        <td>${badge(r.xavfsiz, "xavfsiz", "xavf")}</td><td><a class="icon-btn" title="Hisobotni ko'rish" onclick="openReport('${r.id}')">${icon("eye", 15)}</a></td></tr>`).join("") + "</tbody>"
      : `<tbody><tr><td style="color:var(--muted);white-space:normal">Hali nusxa yaratilmagan. "Sintetik yaratish" bo'limidan foydalaning yoki CSV faylni Kod/data/yangi papkasiga tashlang.</td></tr></tbody>`;
    if (h.jurnal[0] && live.lastAuto && h.jurnal[0].vaqt != live.lastAuto) toast(`Avtomatik rejim: ${h.jurnal[0].fayl} ishlandi`, "folder");
    live.lastAuto = h.jurnal[0] && h.jurnal[0].vaqt;
  } catch (e) { $("#status").classList.add("off"); $("#status").lastChild.textContent = "Server o'chiq"; }
}
const cut = (s, n) => s.length > n ? s.slice(0, n - 1) + "…" : s;

// ---------------- 2. Sintetik yaratish ----------------
function setupGen() {
  const meta = {
    "aholi_royxati_namuna.csv": ["Aholi ro'yxati", "3 000 kishi · daromad (2 qiymat)", "users"],
    "bank_mijozlari_namuna.csv": ["Bank mijozlari", "3 000 mijoz · omonat ochdi (2 qiymat)", "database"],
    "bemorlar_diabet_namuna.csv": ["Bemorlar (tibbiy)", "3 000 yotqizish · qayta yotqizildi (3 qiymat)", "activity"],
    "talabalar_baholari.csv": ["Talabalar baholari", "649 talaba · yakuniy baho (son)", "book"],
    "telekom_abonentlar_namuna.csv": ["Telekom abonentlari", "3 000 abonent · ketib qoldi (2 qiymat)", "network"] };
  $("#demo").innerHTML = (S.demo || []).map(d => { const t = meta[d] || [d, "namuna jadval"];
    return `<button data-d="${d}"><span class="fi">${icon(t[2] || "table", 17)}</span><span><b>${t[0]}</b><small>${t[1]}</small></span></button>`; }).join("");
  $$("#demo button").forEach(b => b.onclick = () => { chosen = { demo: b.dataset.d }; markSource(b); runPreview(); });
  const drop = $("#drop"), inp = $("#file");
  drop.onclick = () => inp.click();
  drop.ondragover = e => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = e => { e.preventDefault(); drop.classList.remove("over"); if (e.dataTransfer.files[0]) pickFile(e.dataTransfer.files[0]); };
  inp.onchange = () => inp.files[0] && pickFile(inp.files[0]);
  const lv = n => [1, 2, 3].map(k => `<i class="${k <= n ? "f" : ""}"></i>`).join("");
  $("#models").innerHTML = MODELS.map((m, i) => `<label title="${m.desc}"><input type="radio" name="m" value="${m.key}" ${i ? "" : "checked"}>
    <span class="tag badge ${m.tag[1]}">${m.tag[0]}</span><span class="mi" style="background:${m.bg};color:${m.color}">${icon(m.icon, 16)}</span>
    <b>${m.name}</b><small>${m.note}</small><span class="meter" title="tezlik">${lv(m.m[0])}</span></label>`).join("");
  $$("input[name=m]").forEach(r => r.onchange = () => $("#epsBox").classList.toggle("hidden", $("input[name=m]:checked").value != "DP-Marginal"));
  $("#eps").oninput = () => $("#epsV").textContent = F($("#eps").value, 1);
  $("#go").onclick = run;
  $$("#rowsSeg button").forEach(b => b.onclick = () => setRows(b.dataset.r));
  $("#rows").oninput = () => { $$("#rowsSeg button").forEach(x => x.classList.remove("on")); const v = +$("#rows").value;
    $("#rowsV").textContent = v ? `${F(Math.min(v, 50000), 0)} qator` : "asl hajmda"; };
  emptyState(); step(0);
}
function markSource(btn) {
  $$("#demo button").forEach(x => x.classList.toggle("on", x == btn));
  const d = $("#drop");
  if (chosen.file) { d.classList.add("has"); d.querySelector("b").textContent = chosen.file.name; d.querySelector("span:last-of-type").textContent = `${F(chosen.file.size / 1024, 0)} KB · boshqasini tanlash uchun bosing`; }
  else { d.classList.remove("has"); d.querySelector("b").textContent = "CSV faylni shu yerga tashlang"; d.querySelector("span:last-of-type").textContent = "yoki bosib kompyuterdan tanlang"; }
}
function pickFile(f) { chosen = { file: f }; markSource(null); runPreview(); }

function emptyState() {
  $("#res").innerHTML = `<div class="card empty"><div class="big">${icon("sparkles", 34)}</div><h3>Maxfiy jadvalning xavfsiz nusxasini yarating</h3>
    <p>Tizim sizning jadvalingiz statistik xususiyatlarini o'rganadi va haqiqiy odamlarga tegishli bo'lmagan yangi yozuvlar yaratadi. Ma'lumotlar kompyuteringizdan tashqariga chiqmaydi.</p>
    <div class="steps3"><div>${icon("upload", 20)}<b>1. Jadval tanlang</b>CSV faylni yuklang yoki namuna jadvalni tanlang</div>
    <div>${icon("sliders", 20)}<b>2. Tekshiring</b>Ustunlar va avtomatik tozalash natijasini ko'ring, model tanlang</div>
    <div>${icon("shield", 20)}<b>3. Hisobot oling</b>Sintetik CSV va sifat hamda maxfiylik hisobotini yuklab oling</div></div></div>`;
}

let PV = null;   // oldindan ko'rish holati: ustunlar bo'yicha foydalanuvchi tanlovi
async function runPreview() {
  $("#res").innerHTML = `<div class="card loading"><div class="spinner"></div><b>Jadval o'qilmoqda...</b></div>`;
  let p;
  try {
    p = chosen.demo ? await (await fetch(`/api/preview_demo?name=${encodeURIComponent(chosen.demo)}`, { method: "POST" })).json()
                    : await (await fetch(`/api/preview?name=${encodeURIComponent(chosen.file.name)}`, { method: "POST", body: chosen.file })).json();
    if (p.xato) throw new Error(p.xato);
  } catch (e) { $("#res").innerHTML = errorCard(e.message); return; }
  PV = { p, cols: Object.fromEntries(p.ustunlar.map(c => [c.nom, { keep: c.turi != "identifikator" && c.turi != "bo'sh", name: "", type: c.turi }])) };
  const guess = p.ustunlar.find(c => /income|churn|target|class|label|daromad|readmitted|omonat|^y$|^g3$/i.test(c.nom) && c.turi != "identifikator");
  PV.target = guess ? guess.nom : "";
  $("#go").disabled = false; step(1); setRows(0);
  const t = p.tozalash, ids = t.olib_tashlangan_id;
  $("#res").innerHTML = `<div class="card"><div class="card-h"><div><h3>Jadval tuzilishi: ${p.fayl}</h3><p class="sub">Tizim har bir ustunni qanday tushungani. Keraksiz ustunlarni olib tashlashingiz, ularga yangi nom berishingiz va turini o'zgartirishingiz mumkin.</p></div></div>
    <div class="pv-chips">
      <div class="pv-chip">${icon("users")}<span><b>${F(p.qatorlar, 0)}</b> qator</span></div>
      <div class="pv-chip">${icon("table")}<span><b id="pvKeep"></b> / ${p.ustunlar.length} ustun tanlangan</span></div>
      <div class="pv-chip">${icon("chart")}<span id="pvTypes"></span></div>
      <div class="pv-chip">${icon("wand")}<span><b>${F(t.nan, 0)}</b> bo'sh qiymat to'ldiriladi</span></div>
      <div class="pv-chip ${ids.length ? "alert" : ""}">${icon("fingerprint")}<span>${ids.length ? `<b>${ids.length}</b> ta ID ustun o'chiriladi` : "ID ustun topilmadi"}</span></div>
    </div>
    ${p.katta ? `<p class="hint">${icon("info", 14)}<span>Jadval katta: tezlik uchun 20 000 qatorli tasodifiy namuna ishlatiladi.</span></p>` : ""}
    <div class="pv-tools"><button class="btn line sm" id="pvAll">${icon("check", 15)}Hammasini tanlash</button>
      <button class="btn line sm" id="pvReset">${icon("refresh", 15)}Nomlarni tiklash</button>
      <p class="sub">${icon("info", 13)} Yangi nom sintetik CSV va hisobotda ishlatiladi</p></div>
    <div class="scroll" style="max-height:56vh"><table id="pvTable"></table></div></div>`;
  $("#pvAll").onclick = () => { Object.values(PV.cols).forEach(c => { if (c.type != "identifikator" && c.type != "bo'sh") c.keep = true; }); drawPreview(); };
  $("#pvReset").onclick = () => { Object.values(PV.cols).forEach(c => c.name = ""); drawPreview(); };
  drawPreview();
}

function drawPreview() {
  const p = PV.p, C = PV.cols;
  $("#pvTable").innerHTML = `<thead><tr><th></th><th>Ustun</th><th>Yangi nom (ixtiyoriy)</th><th>Turi</th><th>Bo'sh</th><th>Turli qiymat</th><th>Namuna qiymatlar</th></tr></thead><tbody>` +
    p.ustunlar.map(c => { const s = C[c.nom], locked = s.type == "identifikator" || s.type == "bo'sh";
      return `<tr class="${s.keep ? "" : "off"}"><td><input type="checkbox" class="cbox" data-k="${c.nom}" ${s.keep ? "checked" : ""} ${locked ? "disabled title='Shaxsni aniqlovchi yoki bo&#39;sh ustun sintezga berilmaydi'" : ""}></td>
        <td><b>${c.nom}</b></td>
        <td>${locked ? "—" : `<input class="cin" data-n="${c.nom}" value="${s.name}" placeholder="${c.nom}">`}</td>
        <td>${locked ? `<span class="badge ${s.type == "identifikator" ? "b-bad" : "b-warn"}">${s.type == "identifikator" ? "ID — o'chiriladi" : "bo'sh — o'chiriladi"}</span>`
          : `<select class="csel" data-t="${c.nom}"><option value="sonli" ${s.type == "sonli" ? "selected" : ""}>sonli</option><option value="toifali" ${s.type == "toifali" ? "selected" : ""}>toifali</option></select>`}</td>
        <td class="num">${c.bosh ? F(c.bosh, 0) : "—"}</td><td class="num">${F(c.noyob, 0)}</td><td class="samples">${c.namuna.join(", ")}</td></tr>`; }).join("") + "</tbody>";
  $$("#pvTable .cbox").forEach(b => b.onchange = () => { C[b.dataset.k].keep = b.checked; drawPreview(); });
  $$("#pvTable .cin").forEach(b => b.oninput = () => { C[b.dataset.n].name = b.value.trim(); fillTargets(); });
  $$("#pvTable .csel").forEach(b => b.onchange = () => { C[b.dataset.t].type = b.value; drawPreview(); });
  const kept = p.ustunlar.filter(c => C[c.nom].keep);
  $("#pvKeep").textContent = kept.length;
  $("#pvTypes").innerHTML = `<b>${kept.filter(c => C[c.nom].type == "sonli").length}</b> sonli · <b>${kept.filter(c => C[c.nom].type == "toifali").length}</b> toifali`;
  $("#go").disabled = kept.length < 2;
  fillTargets();
}

// maqsad ustunlari: 2 qiymatli (ROC-AUC), 3-20 qiymatli (aniqlik), sonli (R²)
function targetKind(c) {
  const s = PV.cols[c.nom];
  if (s.type == "sonli") return ["regressiya", "R²"];
  return c.noyob == 2 ? ["binar", "ROC-AUC"] : c.noyob <= 20 ? ["ko'p sinfli", "aniqlik"] : null;
}
function fillTargets() {
  const opts = PV.p.ustunlar.filter(c => PV.cols[c.nom].keep && targetKind(c));
  if (PV.target && !opts.find(c => c.nom == PV.target)) PV.target = "";
  const label = c => { const [k, m] = targetKind(c), n = PV.cols[c.nom].name || c.nom;
    return `${n} — ${k == "regressiya" ? "sonli" : c.noyob + " qiymat"} (${m})`; };
  $("#target").innerHTML = `<option value="">— tanlanmagan —</option>` + opts.map(c => `<option value="${c.nom}" ${c.nom == PV.target ? "selected" : ""}>${label(c)}</option>`).join("");
  $("#target").onchange = () => { PV.target = $("#target").value; showKind(); };
  showKind();
}
function showKind() {
  const c = PV && PV.p.ustunlar.find(x => x.nom == PV.target);
  $("#targetKind").textContent = c ? targetKind(c)[0] : "";
}
function setRows(v) {
  $$("#rowsSeg button").forEach(b => b.classList.toggle("on", b.dataset.r == String(v)));
  const n = PV ? PV.p.qatorlar : 0;
  const val = v == "x2" ? Math.min(2 * Math.min(n, 20000), 50000) : +v;
  $("#rows").value = val || "";
  $("#rowsV").textContent = val ? `${F(val, 0)} qator` : `asl hajmda${n ? ` (${F(Math.min(n, 20000), 0)})` : ""}`;
}

const errorCard = m => `<div class="card empty"><div class="big" style="color:var(--bad)">${icon("alert", 32)}</div><h3>Xatolik yuz berdi</h3><p>${m}</p></div>`;

async function run() {
  const model = $("input[name=m]:checked").value;
  const C = PV ? PV.cols : {};
  // ID va bo'sh ustunlar ham yuboriladi - server ularni o'zi o'chiradi va hisobotda ko'rsatadi
  const keep = Object.keys(C).filter(k => C[k].keep || C[k].type == "identifikator" || C[k].type == "bo'sh"), rename = {}, types = {};
  keep.forEach(k => { if (C[k].name && C[k].name != k) rename[k] = C[k].name; if (C[k].type == "sonli" || C[k].type == "toifali") types[k] = C[k].type; });
  const q = new URLSearchParams({ model, rows: $("#rows").value || 0, epsilon: $("#eps").value, target: $("#target").value,
    keep: JSON.stringify(keep), rename: JSON.stringify(rename), types: JSON.stringify(types) });
  $("#go").disabled = true; step(2);
  const long = model == "CTGAN" || model == "TVAE";
  const steps = ["Jadvalni tozalash", `${MD[model].name} modelini o'qitish`, "Sintetik yozuvlar yaratish", "O'xshashlik, foydalilik va maxfiylikni baholash"];
  $("#res").innerHTML = `<div class="card loading"><div class="spinner"></div><b style="font-size:1.05rem">Sintetik nusxa tayyorlanmoqda</b>
    <span class="sub">${long ? "Neyron tarmoq o'qitilmoqda — bu 1–2 daqiqa davom etishi mumkin" : "Odatda bir necha soniya"}</span>
    <div class="lsteps">${steps.map((s, i) => `<div data-k="${i}"><span></span>${s}</div>`).join("")}</div><div class="elapsed" id="elapsed">0 s</div></div>`;
  const t0 = Date.now(), marks = [0, 600, long ? 99e9 : 1400, long ? 99e9 : 2200];
  const tick = setInterval(() => {
    const el = Date.now() - t0; $("#elapsed") && ($("#elapsed").textContent = `${F(el / 1000, 0)} s`);
    $$(".lsteps div").forEach((d, i) => { const on = el >= marks[i] && (i == 3 || el < marks[i + 1]); d.className = on ? "on" : el >= marks[i] ? "ok" : ""; });
  }, 250);
  try {
    let r;
    if (chosen.demo) { q.set("name", chosen.demo); r = await fetch("/api/demo?" + q, { method: "POST" }); }
    else { q.set("name", chosen.file.name); r = await fetch("/api/generate?" + q, { method: "POST", body: chosen.file }); }
    const d = await r.json();
    if (d.xato) throw new Error(d.xato);
    clearInterval(tick); report(d); live(); toast("Sintetik nusxa tayyor");
  } catch (e) { clearInterval(tick); $("#res").innerHTML = errorCard(e.message); }
  $("#go").disabled = false;
}

// foydalilik: maqsad turiga qarab metrika (eski hisobotlarda faqat roc_auc bor)
const uv = o => o.asosiy ?? o.roc_auc;
const metr = fo => fo.metrika || "ROC-AUC";
function utilRatio(fo) {
  const s = uv(fo.synth), r = uv(fo.real), m = metr(fo);
  const v = m == "ROC-AUC" ? (s - 0.5) / Math.max(r - 0.5, 1e-6) : m == "R²" ? Math.max(0, s) / Math.max(r, 0.01) : s / Math.max(r, 1e-6);
  return Math.min(1, Math.max(0, v));
}

// umumiy baho: o'xshashlik, foydalilik va maxfiylik
function score(d) {
  const mx = d.maxfiylik, fid = (d.ustun_oxshashligi + d.korrelyatsiya_oxshashligi) / 2;
  const util = d.foydalilik ? utilRatio(d.foydalilik) : null;
  const priv = Math.min(1, mx.dcr_ratio) * (1 - Math.min(1, Math.max(0, mx.exact_copies - mx.exact_holdout) / 0.3));
  const s = util == null ? 0.5 * fid + 0.5 * priv : 0.35 * fid + 0.35 * util + 0.3 * priv;
  return { total: Math.round(100 * s), fid, util, priv, safe: safeOf(mx) };
}

function report(d) {
  const t = d.tozalash, mx = d.maxfiylik, sc = score(d), fo = d.foydalilik, M = MD[d.model];
  const col = sc.safe ? (sc.total >= 85 ? "#12a189" : sc.total >= 70 ? "#7c4dff" : "#f59e0b") : "#e5484d";
  const title = !sc.safe ? ["shieldAlert", "Maxfiylik xavfi — bu nusxani tashqariga bermang"] : sc.total >= 85 ? ["check", "A'lo — nusxani ulashish mumkin"]
    : sc.total >= 70 ? ["check", "Yaxshi — ko'p vazifalar uchun yaroqli"] : ["alert", "Sifat past — boshqa modelni sinab ko'ring"];
  const li = (ok, txt) => `<li><span class="${ok == 1 ? "ok" : ok == 0 ? "wr" : "bd"}">${icon(ok == 1 ? "check" : "alert", 16)}</span><span>${txt}</span></li>`;
  const sum = [
    li(t.olib_tashlangan_id.length ? 1 : 1, t.olib_tashlangan_id.length ? `Shaxsni bevosita aniqlovchi ustun olib tashlandi: <b>${t.olib_tashlangan_id.join(", ")}</b>` : "Jadvalda identifikator ustun topilmadi"),
    li(d.ustun_oxshashligi >= .9 ? 1 : d.ustun_oxshashligi >= .8 ? 0 : -1, `Ustunlar taqsimoti haqiqiysiga <b>${pct(d.ustun_oxshashligi)}</b> mos keladi`),
    fo ? li(sc.util >= .85 ? 1 : sc.util >= .6 ? 0 : -1, `«${fo.maqsad}» ni bashorat qilish: sintetik ma'lumotda o'qitilgan model ${metr(fo) == "Aniqlik" ? "aniqligi" : metr(fo)} <b>${F(uv(fo.synth), 3)}</b> (haqiqiy ma'lumotda ${F(uv(fo.real), 3)})`)
       : li(0, "Foydalilik tekshirilmadi — maqsad ustuni tanlanmagan"),
    ...(d.ustun_nomlari && Object.keys(d.ustun_nomlari).length ? [li(1, `${Object.keys(d.ustun_nomlari).length} ta ustun qayta nomlandi: ${Object.entries(d.ustun_nomlari).slice(0, 3).map(([a, b]) => `${a} → <b>${b}</b>`).join(", ")}${Object.keys(d.ustun_nomlari).length > 3 ? " ..." : ""}`)] : []),
    li(sc.safe ? 1 : -1, sc.safe ? `Sintetik yozuvlar haqiqiylaridan yetarlicha uzoq (DCR nisbati ${F(mx.dcr_ratio, 2)}), yozuvlar ko'chirilmagan`
                                 : `Sintetik yozuvlar haqiqiylariga juda yaqin (DCR nisbati ${F(mx.dcr_ratio, 2)}) — model yozuvlarni yodlab olgan`),
  ].join("");
  const R = 60, C = 2 * Math.PI * R;
  const lvC = level(d.ustun_oxshashligi, .9, .8), lvK = level(d.korrelyatsiya_oxshashligi, .9, .8);
  $("#res").innerHTML = `
    <div class="card"><div class="rep-head">
      <div class="ring"><svg width="140" height="140"><circle cx="70" cy="70" r="${R}" fill="none" stroke="var(--track)" stroke-width="12"/>
        <circle cx="70" cy="70" r="${R}" fill="none" stroke="${col}" stroke-width="12" stroke-linecap="round" stroke-dasharray="${C}" stroke-dashoffset="${C * (1 - sc.total / 100)}"/></svg>
        <div><span><b style="color:${col}">${sc.total}</b><small>umumiy baho</small></span></div></div>
      <div><p class="verdict-t" style="color:${col}">${icon(title[0], 20)}${title[1]}</p>
        <span class="sub">${d.fayl} · <span style="color:${M.color};font-weight:700">${M.name}</span>${d.epsilon ? ` · ε = ${F(d.epsilon, 1)}` : ""} · ${F(d.qatorlar, 0)} qator · ${F(d.soniya, 1)} s${d.vaqt ? " · " + d.vaqt : ""}</span>
        <ul class="sumlist">${sum}</ul></div>
      <div class="actions">
        <a class="btn primary" href="/api/download/${d.id}">${icon("download", 16)}Sintetik CSV</a>
        <button class="btn line" onclick="window.print()">${icon("printer", 16)}Hisobotni chop etish</button>
        <a class="btn ghost" href="/api/report/${d.id}" download="hisobot_${d.id}.json">${icon("file", 16)}Hisobot (JSON)</a>
      </div></div></div>
    <div class="mets">
      <div class="met"><div class="h"><span class="t-p">${icon("chart", 15)}</span>Ustunlar</div><b>${F(d.ustun_oxshashligi, 3)}</b><span class="badge ${lvC[0]}">${lvC[1]}</span></div>
      <div class="met"><div class="h"><span class="t-k">${icon("network", 15)}</span>Bog'liqliklar</div><b>${F(d.korrelyatsiya_oxshashligi, 3)}</b><span class="badge ${lvK[0]}">${lvK[1]}</span></div>
      <div class="met"><div class="h"><span class="t-g">${icon("target", 15)}</span>Foydalilik${fo ? ` (${metr(fo)})` : ""}</div><b>${fo ? F(uv(fo.synth), 3) : "—"}</b><small>${fo ? `haqiqiyda ${F(uv(fo.real), 3)} · ${fo.maqsad}${fo.turi ? " · " + fo.turi : ""}` : "maqsad ustuni tanlanmagan"}</small></div>
      <div class="met"><div class="h"><span class="t-o">${icon("shield", 15)}</span>Maxfiylik (DCR)</div><b>${F(mx.dcr_ratio, 2)}</b>${badge(sc.safe)}</div>
    </div>
    <div class="tabs" id="tabs">${[["chart", "Ustunlar"], ["network", "Bog'liqliklar"], ["shield", "Maxfiylik"], ["table", "Namuna yozuvlar"], ["wand", "Tozalash"]]
      .map(([i, n], k) => `<button data-t="${k}" class="${k ? "" : "on"}">${icon(i, 15)}${n}</button>`).join("")}</div>
    <div class="tab g2 on" data-t="0">
      <div class="card"><h3>Har bir ustun o'xshashligi</h3><p class="sub">Ustunni bosing — uning taqsimoti o'ngda chiqadi</p><div class="chart" id="cCols"></div></div>
      <div class="card"><h3 id="distT">Taqsimot</h3><div class="legend" style="margin:4px 0 6px"><span><b style="background:#455a64"></b>haqiqiy</span><span><b style="background:#ec407a"></b>sintetik</span></div><div class="chart h280" id="cDist"></div></div>
    </div>
    <div class="tab" data-t="1"><div class="card"><h3>Ustunlar orasidagi bog'liqlik (Spirmen)</h3><p class="sub">Chapda haqiqiy, o'ngda sintetik jadval. Katakka sichqonchani olib boring. Ikkala rasm o'xshash bo'lsa — bog'liqliklar saqlangan.</p><div id="heat"></div></div></div>
    <div class="tab g2" data-t="2">
      <div class="card"><h3>Eng yaqin haqiqiy yozuvgacha masofa (DCR)</h3><p class="sub">Sintetik egri kulrang (yangi haqiqiy odamlar) egrisidan chapga surilmasa — yozuvlar ko'chirilmagan</p><div class="chart h280" id="cDcr"></div></div>
      <div class="card"><h3>Maxfiylik ko'rsatkichlari</h3><p class="sub">Sintetik nusxa haqiqiy shaxslarni qanchalik oshkor qilishi mumkin</p>
        <table style="margin-top:8px"><tbody>
          <tr><td>O'rtacha DCR: sintetik → haqiqiy</td><td class="num"><b>${F(mx.dcr_mean, 3)}</b></td></tr>
          <tr><td>O'rtacha DCR: yangi haqiqiy odamlar (holdout)</td><td class="num">${F(mx.dcr_holdout_mean, 3)}</td></tr>
          <tr><td>DCR nisbati (≥ 1 — xavfsiz)</td><td class="num"><b>${F(mx.dcr_ratio, 2)}</b></td></tr>
          <tr><td>Haqiqiy yozuvning aniq nusxalari</td><td class="num"><b>${pct(mx.exact_copies, 2)}</b></td></tr>
          <tr><td>Tabiiy moslik (bir xil xususiyatli turli odamlar)</td><td class="num">${pct(mx.exact_holdout, 2)}</td></tr>
          <tr><td>Xulosa</td><td>${badge(sc.safe)}</td></tr></tbody></table>
        <p class="hint">${icon("info", 14)}<span>Aniq nusxalar ulushi tabiiy darajadan sezilarli yuqori bo'lsa yoki DCR nisbati 0,8 dan kichik bo'lsa, tizim "xavf bor" deb baholaydi.</span></p></div>
    </div>
    <div class="tab" data-t="3"><div class="card"><h3>Haqiqiy va sintetik yozuvlar</h3><p class="sub">Sintetik yozuvlar real ko'rinadi, lekin hech bir haqiqiy odamga tegishli emas</p><div class="scroll" id="sample"></div></div></div>
    <div class="tab" data-t="4"><div class="card"><h3>Avtomatik tozalash natijasi</h3><p class="sub">Sintezdan oldin jadvalga qo'llangan amallar</p>
      <div class="clean-l" style="margin-top:10px">
        <div><b>${F(t.qatorlar, 0)}</b>qator, ${t.ustunlar} ustun</div><div><b>${F(t.nan, 0)}</b>bo'sh qiymat to'ldirildi</div><div><b>${F(t.takrorlar, 0)}</b>takroriy yozuv</div>
        <div><b>${t.olib_tashlangan_id.length}</b>ID ustun o'chirildi${t.olib_tashlangan_id.length ? ": " + t.olib_tashlangan_id.join(", ") : ""}</div>
        <div><b>${t.sonli.length}</b>sonli: ${t.sonli.join(", ") || "—"}</div><div><b>${t.toifali.length}</b>toifali ustun</div></div></div></div>`;

  $$("#tabs button").forEach(b => b.onclick = () => { $$("#tabs button").forEach(x => x.classList.toggle("on", x == b)); $$(".tab").forEach(x => x.classList.toggle("on", x.dataset.t == b.dataset.t)); });
  const cols = Object.keys(d.har_ustun).sort((a, b) => d.har_ustun[a] - d.har_ustun[b]);
  $("#cCols").style.cssText = `height:${Math.max(260, cols.length * 26)}px;flex:none`;
  const dist = c => {
    const p = d.taqsimot[c]; $("#distT").textContent = `Taqsimot: ${c}`;
    Charts.bars($("#cDist"), { labels: p.labels.map(l => cut(l, 10)), series: [{ name: "Haqiqiy", data: p.real, color: "#455a64" }, { name: "Sintetik", data: p.synth, color: "#ec407a" }],
      vfmt: v => pct(v), yfmt: v => F(v * 100, 0) + "%" });
  };
  Charts.bars($("#cCols"), { horizontal: true, padL: 130, labels: cols,
    series: [{ name: "O'xshashlik", data: cols.map(c => d.har_ustun[c]), colors: cols.map(c => d.har_ustun[c] >= .9 ? "#12a189" : d.har_ustun[c] >= .8 ? "#f59e0b" : "#e5484d") }],
    vfmt: v => F(v, 3), note: i => `${d.taqsimot[cols[i]].turi} ustun · bosing`, onClick: i => dist(cols[i]) });
  dist(cols[0]);
  heat(d.korrelyatsiya);
  const all = d.dcr.synth.concat(d.dcr.holdout), hi = Math.max(...all) || 1, B = 30;
  const hist = a => { const h = Array(B).fill(0); a.forEach(v => h[Math.min(B - 1, Math.floor(v / hi * B))]++); return h.map(x => x / a.length); };
  Charts.line($("#cDcr"), { labels: [...Array(B)].map((_, i) => F(hi * (i + .5) / B, 2)),
    series: [{ name: "Yangi haqiqiy odamlar", data: hist(d.dcr.holdout), color: "#90a4ae", fill: true, width: 2 },
             { name: "Sintetik yozuvlar", data: hist(d.dcr.synth), color: M.color, fill: true, width: 2.4 }],
    vfmt: v => pct(v), yfmt: v => F(v * 100, 0) + "%", tfmt: l => "Masofa ≈ " + l });
  const keys = Object.keys(d.namuna_real[0] || {});
  const rows = (rs, tag, cls) => rs.map(r => `<tr><td><span class="badge ${cls}">${tag}</span></td>${keys.map(k => `<td>${r[k] ?? ""}</td>`).join("")}</tr>`).join("");
  $("#sample").innerHTML = `<table><thead><tr><th></th>${keys.map(k => `<th>${k}</th>`).join("")}</tr></thead>
    <tbody>${rows(d.namuna_real.slice(0, 4), "haqiqiy", "b-n")}${rows(d.namuna_synth.slice(0, 6), "sintetik", "b-p")}</tbody></table>`;
}

function heat(k) {
  const n = k.ustunlar.length, w = $("#heat").clientWidth || 700, sz = Math.max(8, Math.min(26, Math.floor((w - 60) / 2 / n) - 1));
  const col = v => { const a = Math.min(1, Math.abs(v)); return v >= 0 ? `rgba(108,60,240,${0.06 + a * .94})` : `rgba(236,64,122,${0.06 + a * .94})`; };
  const grid = (m, title) => `<div><div class="heat-t">${title}</div><div class="heat" style="grid-template-columns:repeat(${n},${sz}px)">
    ${m.flatMap((r, i) => r.map((v, j) => `<div title="${k.ustunlar[i]} × ${k.ustunlar[j]}: ${F(v, 2)}" style="width:${sz}px;height:${sz}px;background:${col(v)}"></div>`)).join("")}</div></div>`;
  $("#heat").innerHTML = `<div class="heatw">${grid(k.real, "Haqiqiy jadval")}${grid(k.synth, "Sintetik jadval")}</div>
    <div class="scale"><span>−1 manfiy</span><i></i><span>+1 musbat</span></div>`;
}

async function openReport(id) {
  const d = await (await fetch(`/api/report/${id}`)).json();
  if (d.xato) return toast(d.xato, "alert");
  show(1); step(2); report(d);
}

// ---------------- 3. Tarix ----------------
async function loadHistory() {
  const h = await (await fetch("/api/history?limit=300")).json();
  HIST = h.tarix; renderHistory();
}
function renderHistory() {
  const opts = [["all", "Barchasi"], ...MODELS.map(m => [m.key, m.name]), ["auto", "Avtomatik"]];
  $("#histFilter").innerHTML = opts.map(([k, n]) => `<button data-f="${k}" class="${histFilter == k ? "on" : ""}">${n}</button>`).join("");
  $$("#histFilter button").forEach(b => b.onclick = () => { histFilter = b.dataset.f; renderHistory(); });
  const list = HIST.filter(r => histFilter == "all" || (histFilter == "auto" ? r.avtomatik : r.model == histFilter));
  const safe = HIST.filter(r => r.xavfsiz).length;
  $("#histSub").textContent = `${HIST.length} ta nusxa · ${safe} tasi xavfsiz · ${HIST.filter(r => r.avtomatik).length} tasi avtomatik rejimda`;
  $("#tHist").innerHTML = list.length ? `<thead><tr><th>Vaqt</th><th>Jadval</th><th>Manba</th><th>Model</th><th>Qatorlar</th><th>Ustunlar</th><th>Bog'liqlik</th><th>Foydalilik</th><th>Maxfiylik</th><th></th></tr></thead><tbody>` +
    list.map(r => `<tr><td class="num">${r.vaqt.slice(5, 16)}</td><td title="${r.fayl}"><b>${cut(r.fayl, 30)}</b></td>
      <td>${r.avtomatik ? `<span class="badge b-p">${icon("folder", 12)}avto</span>` : `<span class="badge b-n">${icon("upload", 12)}qo'lda</span>`}</td>
      <td><span class="mdot" style="background:${MD[r.model].color}"></span>${MD[r.model].name}</td><td class="num">${F(r.qatorlar, 0)}</td>
      <td>${bar(r.ustun, MD[r.model].color)}</td><td class="num">${F(r.korr, 3)}</td><td class="num">${r.foydalilik != null ? `${F(r.foydalilik, 3)} <span class="sub">${r.metrika || ""}</span>` : "—"}</td>
      <td title="${F(r.soniya, 1)} s">${badge(r.xavfsiz)}</td>
      <td><div class="acts"><a class="icon-btn" title="Hisobotni ko'rish" onclick="openReport('${r.id}')">${icon("eye", 15)}</a>
        <a class="icon-btn" title="CSV yuklab olish" href="/api/download/${r.id}">${icon("download", 15)}</a>
        <a class="icon-btn del" title="O'chirish" onclick="delReport('${r.id}')">${icon("trash", 15)}</a></div></td></tr>`).join("") + "</tbody>"
    : `<tbody><tr><td style="color:var(--muted)">Bu turdagi nusxalar yo'q.</td></tr></tbody>`;
}
async function delReport(id) {
  if (!confirm("Bu sintetik nusxa va uning hisoboti o'chirilsinmi?")) return;
  await fetch(`/api/report/${id}`, { method: "DELETE" }); toast("Nusxa o'chirildi", "trash"); loadHistory(); live();
}

// ---------------- 4. Usullar ----------------
function methods() {
  const fl = [["upload", "t-p", "Yuklash", "CSV jadval brauzer orqali yoki avtomatik papka orqali olinadi"],
    ["wand", "t-o", "Tozalash", "ID ustunlar o'chiriladi, bo'sh qiymatlar to'ldiriladi, kam toifalar birlashtiriladi"],
    ["cpu", "t-k", "O'qitish", "Generativ model jadval taqsimoti va bog'liqliklarini o'rganadi"],
    ["sparkles", "t-p", "Sintez", "Modeldan haqiqiy odamlarga tegishli bo'lmagan yangi yozuvlar olinadi"],
    ["shield", "t-g", "Baholash", "O'xshashlik, foydalilik va maxfiylik o'lchanadi, hisobot tuziladi"]];
  $("#flow").innerHTML = fl.map(([i, c, b, t]) => `<div><span class="${c}">${icon(i, 18)}</span><b>${b}</b>${t}</div>`).join("");
  const m = S.metrics || {};
  $("#mcards").innerHTML = MODELS.map(x => { const r = m[x.key];
    return `<div class="card mcard"><span class="mi" style="background:${x.bg};color:${x.color}">${icon(x.icon, 20)}</span><h3>${x.name}</h3><p>${x.desc}</p>
      <ul>${x.plus.map(p => `<li><span style="color:var(--ok)">${icon("check", 14)}</span>${p}</li>`).join("")}${x.minus.map(p => `<li><span style="color:var(--warn)">${icon("alert", 14)}</span>${p}</li>`).join("")}</ul>
      ${r ? `<div class="mres"><div><b>${F(r.column_similarity, 3)}</b>o'xshashlik</div><div><b>${F(r.utility.roc_auc, 3)}</b>foydalilik</div><div><b style="color:${safeOf(r.privacy) ? "var(--ok)" : "var(--bad)"}">${F(r.privacy.dcr_ratio, 2)}</b>DCR</div></div>` : ""}</div>`; }).join("");
  const cr = [["chart", "t-p", "Ustunlar o'xshashligi", "Har bir ustunning haqiqiy va sintetik taqsimoti solishtiriladi: sonli ustunlarda Kolmogorov–Smirnov, toifali ustunlarda umumiy variatsiya masofasi.", "1 − KS,  1 − ½·Σ|pₖ − qₖ|"],
    ["network", "t-k", "Bog'liqlik o'xshashligi", "Barcha ustunlar uchun Spirmen korrelyatsiya matritsalari tuziladi va ularning farqi o'lchanadi.", "1 − ½·mean|Rᵣₑₐₗ − Rₛᵧₙ|"],
    ["target", "t-g", "Foydalilik (TSTR)", "Model sintetik ma'lumotda o'qitiladi va haqiqiy, ko'rilmagan yozuvlarda tekshiriladi. Maqsad 2 qiymatli bo'lsa ROC-AUC, ko'p qiymatli bo'lsa aniqlik, sonli bo'lsa R² ishlatiladi.", "metrika(sintetik) / metrika(haqiqiy)"],
    ["shield", "t-o", "Maxfiylik (DCR)", "Har bir sintetik yozuvdan eng yaqin haqiqiy yozuvgacha masofa yangi haqiqiy odamlarning masofasi bilan solishtiriladi.", "DCR nisbati = DCRₛ / DCRₕ ≥ 1"]];
  $("#crit").innerHTML = cr.map(([i, c, h, p, f]) => `<div class="card"><span class="mi ${c}" style="width:38px;height:38px;border-radius:11px;display:grid;place-items:center;margin-bottom:8px">${icon(i, 18)}</span><h3>${h}</h3><p>${p}</p><div class="formula">${f}</div></div>`).join("");
}

// ---------------- ishga tushirish ----------------
(async () => {
  paintIcons();
  $$("#menu a").forEach(a => a.onclick = () => show(+a.dataset.p));
  $("#newBtn").onclick = () => show(1);
  S = await (await fetch("/api/summary")).json();
  setupGen();
  if (S.metrics && S.metrics.Real) dashboard();
  methods();
  // havola orqali ochish: #1?d=jadval.csv (jadvalni tanlash), #1?r=<id>&t=2 (hisobot va uning bo'limi)
  const [pg, qs] = location.hash.slice(1).split("?"), hp = new URLSearchParams(qs || "");
  show(+(pg || 0));
  if (hp.get("d")) { const b = $(`#demo button[data-d="${hp.get("d")}"]`); if (b) b.click(); }
  if (hp.get("m")) { const r = $(`input[name=m][value="${hp.get("m")}"]`); if (r) { r.checked = true; r.onchange(); } }
  if (hp.get("r")) {
    await openReport(hp.get("r"));
    if (hp.get("t")) $(`#tabs button[data-t="${hp.get("t")}"]`).click();
    if (hp.get("s")) setTimeout(() => $("#res").scrollTop = +hp.get("s"), 300);
  }
  live(); setInterval(live, 10000);
})();
