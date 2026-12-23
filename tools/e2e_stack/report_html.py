"""Đổ mô hình của một vòng E2E (report.build) ra một file HTML offline: không tải CSS/JS từ mạng, mở được bằng file://."""

import html
import os
import re
from urllib.parse import quote

# Các mẫu cần che trước khi chữ đi vào báo cáo: token, mật khẩu, khoá, credential trong URL, cookie.
SECRET_KEY = r"[\w\-]*(?:password|passwd|pwd|secret|token|api[_-]?key)|apikey|authorization|private[_-]?key"
SECRET_VALUE = r"(\"[^\"]*\"?|'[^']*'?|[^\s,;&\)\]}]+)"
SECRETS = (
    (re.compile(r"(?i)\b(bearer|basic)\s+[A-Za-z0-9._~+/=\-]{8,}"), r"\1 ••••"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{4,}\.[A-Za-z0-9_\-]{4,}\.[A-Za-z0-9_\-]{4,}"), "••••"),
    (re.compile(r"(?i)\b([a-z][a-z0-9+.\-]*://[^/\s:@]+:)([^@\s/]+)@"), r"\1••••@"),
    (re.compile(r"(?i)\b(cookie|set-cookie)\s*:\s*[^\r\n·]+"), r"\1: ••••"),  # dừng ở dấu phân cách ` ·` của câu, không nuốt cả dòng
    (re.compile(r"(?i)\b((?:%s)[\"']?\s*[=:]\s*)%s" % (SECRET_KEY, SECRET_VALUE)), r"\1••••"),
)


PASSWORDISH = re.compile(r"(?i)password|passwd|pwd|passphrase|secret|mật\s+khẩu")
TYPED = re.compile(r"""((?:fill|type|press)\s*\(\s*)("[^"\n]*"|'[^'\n]*')(\s*\))""")


def _mask_typed(text):
    """Giấu giá trị đã gõ vào ô mật khẩu trong call log của runner: `fill("…")` gần một dòng nhắc tới mật khẩu."""

    def mask(line):
        return TYPED.sub(lambda m: '%s"••••"%s' % (m.group(1), m.group(3)), line)

    lines = text.split("\n")
    return "\n".join(
        mask(line) if ("fill(" in line or "type(" in line or "press(" in line) and PASSWORDISH.search("\n".join(lines[max(0, i - 3) : i + 1])) else line
        for i, line in enumerate(lines)
    )


def redact(text, extra=()):
    """Che token, mật khẩu, khoá… trong một chuỗi trước khi đưa vào báo cáo; `extra` là các chuỗi cần che nguyên văn."""
    for value in extra:
        if value and len(str(value)) >= 4:
            text = text.replace(str(value), "••••")
    for pattern, repl in SECRETS:
        text = pattern.sub(repl, text)
    return _mask_typed(text)


# Trạng thái gộp của một kịch bản, và trạng thái của một lượt chạy: (màu, icon, nhãn). Màu luôn đi kèm icon và chữ.
STATUS = {"full": ("good", "check", "Đạt"), "partial": ("serious", "alert", "Đạt một phần"), "failed": ("critical", "cross", "Chưa đạt"), "notrun": ("neutral", "dash", "Chưa chạy")}
STATE = {
    "pass": ("good", "check", ""),
    "fail": ("critical", "cross", "rớt"),
    "flake": ("serious", "alert", "không ổn định"),
    "skip": ("neutral", "dash", "bỏ qua"),
    "blocked": ("warning", "blocked", "bị chặn"),
    "none": ("neutral", "dash", "không chạy"),
}
ICONS = {
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "cross": '<path d="M18 6 6 18M6 6l12 12"/>',
    "dash": '<path d="M5 12h14"/>',
    "alert": '<circle cx="12" cy="12" r="9"/><path d="M12 7.5v5.5m0 3.6h.01"/>',
    "blocked": '<circle cx="12" cy="12" r="9"/><path d="M5.7 5.7l12.6 12.6"/>',
    "shield": '<path d="M12 3 5 6v5.5c0 4.4 3 7.6 7 9.5 4-1.9 7-5.1 7-9.5V6l-7-3z"/><path d="m9 12 2 2 4-4"/>',
}

# Màu là bộ status cố định và bộ mực của palette tham chiếu (đã kiểm chứng); nhãn luôn đi kèm icon nên không phụ thuộc màu.
DARK = "--plane:#0d0d0d;--surface:#1a1a19;--ink:#f0efec;--ink-2:#c3c2b7;--muted:#898781;--hair:#2c2c2a;--ring:rgba(255,255,255,.1);--code-bg:rgba(255,255,255,.08);--accent:#3987e5"
CSS = (
    """
*,*::before,*::after{box-sizing:border-box}
:root{color-scheme:light;--plane:#f9f9f7;--surface:#fcfcfb;--ink:#0b0b0b;--ink-2:#52514e;--muted:#898781;--hair:#e1e0d9;--ring:rgba(11,11,11,.1);--code-bg:rgba(11,11,11,.05);--accent:#2a78d6;
"""
    "--good:#0ca30c;--warning:#fab219;--serious:#ec835a;--critical:#d03b3b;--neutral:#898781;"
    '--sans:system-ui,-apple-system,"Segoe UI",sans-serif;--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}\n'
    '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;' + DARK + "}}\n"
    ':root[data-theme="dark"]{color-scheme:dark;' + DARK + "}\n"
    """
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--plane);color:var(--ink);font:14px/1.55 var(--sans)}
.wrap{max-width:1180px;margin:0 auto;padding:24px 20px 48px}
h1,h2,h3,h4,p{margin:0}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
code{font:12.5px/1.45 var(--mono);background:var(--code-bg);padding:1px 6px;border-radius:6px;overflow-wrap:anywhere}
pre{margin:8px 0 0;padding:10px 12px;max-height:340px;overflow:auto;background:var(--code-bg);border-radius:10px;font:12px/1.55 var(--mono);white-space:pre-wrap;word-break:break-word}
svg{flex:none;vertical-align:-.15em}
[hidden]{display:none!important}
.cid{color:var(--ink-2);font-weight:600}
.head{display:flex;align-items:flex-start;justify-content:space-between;gap:16px;margin:4px 0 18px}
.head .id{display:flex;gap:14px;align-items:flex-start;min-width:0}
.mark{flex:none;width:44px;height:44px;border-radius:12px;background:color-mix(in srgb,var(--accent) 14%,var(--surface));color:var(--accent);display:grid;place-items:center}
h1{font-size:22px;font-weight:650;line-height:1.25}
h2{font-size:17px;font-weight:650}
.sub{color:var(--ink-2);margin-top:4px;display:flex;flex-wrap:wrap;gap:4px 14px;align-items:center}
.acts{display:flex;gap:8px;flex:none}
.btn{font:inherit;font-size:13px;padding:6px 12px;border-radius:10px;border:1px solid var(--hair);background:var(--surface);color:var(--ink-2);cursor:pointer;white-space:nowrap}
.btn:hover{color:var(--ink)}
.card{background:var(--surface);border:1px solid var(--ring);border-radius:16px;padding:20px 22px;margin-bottom:16px;min-width:0}
.eyebrow{font-size:12px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}
.hero{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(290px,1fr);gap:16px}
.headline{display:flex;gap:10px;align-items:flex-start;font-size:19px;font-weight:650;line-height:1.35}
.headline svg{width:20px;height:20px;margin-top:4px;color:var(--st)}
.kpi{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:18px}
.tile{border:1px solid var(--hair);border-radius:12px;padding:12px 14px;min-width:0}
.tile .label{display:flex;align-items:center;gap:7px;font-size:13px;color:var(--ink-2)}
.dot{flex:none;width:8px;height:8px;border-radius:50%;background:var(--st)}
.tile .value{font-size:28px;font-weight:600;line-height:1.15;margin-top:2px}
.tile .more{font-size:12px;color:var(--muted)}
.seg{display:flex;gap:2px;height:8px;margin:16px 0 6px;border-radius:999px}
.seg i{display:block;min-width:4px;border-radius:999px;background:var(--st)}
.under{color:var(--ink-2);font-size:13px}
.runs{margin-top:10px}
.run{display:grid;grid-template-columns:16px 60px minmax(0,1fr);gap:10px;align-items:baseline;padding:9px 0;border-top:1px solid var(--hair)}
.run svg{align-self:center;color:var(--st)}
.run .who{font-weight:600}
.run .meta{color:var(--ink-2)}
.alert{--st:var(--critical);margin-top:14px;border:1px solid color-mix(in srgb,var(--critical) 38%,var(--surface));background:color-mix(in srgb,var(--critical) 8%,var(--surface));border-radius:12px;padding:10px 14px}
.alert svg{color:var(--st)}
.alert .t{display:flex;gap:8px;align-items:center;font-weight:600;text-transform:uppercase;font-size:12px;letter-spacing:.03em}
.alert ul{margin:6px 0 0;padding:0;list-style:none}
.alert li{display:flex;gap:8px;padding:3px 0;flex-wrap:wrap;align-items:baseline}
.alert li svg{align-self:center}
.dl{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:9px 14px;margin-top:12px}
.dl dt{color:var(--ink-2)}.dl dd{margin:0;min-width:0;overflow-wrap:anywhere}
.flow{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:12px}
.flow .step{display:inline-flex;align-items:center;gap:7px;padding:6px 12px;border:1px solid var(--hair);border-radius:999px;color:var(--ink)}
.flow .step a{display:inline-flex;align-items:center;gap:7px;color:inherit}
.flow .step:hover{text-decoration:none;background:var(--code-bg)}
.flow .step svg{color:var(--st)}
.flow .step b{font-weight:600}
.flow .m{color:var(--muted)}
.flow .arr{color:var(--muted)}
details.card>summary{cursor:pointer;list-style:none;display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}
details.card>summary::-webkit-details-marker{display:none}
details.card>summary::after{content:"";width:7px;height:7px;border:solid var(--muted);border-width:0 1.6px 1.6px 0;transform:rotate(-45deg);align-self:center;margin-left:2px}
details.card[open]>summary::after{transform:rotate(45deg)}
.block,.try{margin-top:14px}
details.card h3,details.card h4{margin-top:18px;font-size:15px;font-weight:650}
details.card h4{font-size:13.5px}
.toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:14px 0 10px}
.filters{display:inline-flex;border:1px solid var(--hair);border-radius:10px;overflow:hidden}
.filters button{font:inherit;font-size:13px;padding:6px 11px;border:0;background:transparent;color:var(--ink-2);cursor:pointer}
.filters button+button{border-left:1px solid var(--hair)}
.filters button[aria-pressed="true"]{background:var(--code-bg);color:var(--ink);font-weight:600}
select,input[type="search"]{font:inherit;font-size:13px;padding:6px 10px;border:1px solid var(--hair);border-radius:10px;background:var(--surface);color:var(--ink);max-width:100%}
input[type="search"]{flex:1 1 220px;min-width:180px}
.count{color:var(--muted);font-size:13px;margin-left:auto}
.legend{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:6px 18px;padding:12px 14px;border:1px solid var(--hair);border-radius:12px;font-size:13px;color:var(--ink-2)}
.legend .li{display:flex;gap:8px;align-items:baseline;min-width:0}
.badge{display:inline-flex;align-items:center;padding:1px 8px;border-radius:999px;border:1px solid var(--hair);font-size:11.5px;line-height:1.6;color:var(--ink-2);background:var(--surface);white-space:nowrap;cursor:help;flex:none}
.badge.plain{cursor:inherit;font-style:italic}
.nav{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 4px;font-size:13px}
.nav a{display:inline-flex;gap:8px;align-items:center;padding:4px 10px;border:1px solid var(--hair);border-radius:999px;color:var(--ink-2)}
.nav a:hover{text-decoration:none;background:var(--code-bg)}
.nav a b{font-weight:600;color:var(--ink)}
.group{margin-top:18px}
.gh{display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;margin-bottom:10px}
.gh h3{font-size:16px;font-weight:650}
.gh .meter{flex:0 1 150px;height:6px;border-radius:999px;background:color-mix(in srgb,var(--st) 20%,var(--surface));overflow:hidden}
.gh .meter i{display:block;height:100%;background:var(--st);border-radius:999px}
.gh .m{color:var(--ink-2);font-size:13px;margin-left:auto}
.sc{background:var(--surface);border:1px solid var(--ring);border-left:4px solid var(--st);border-radius:12px;margin-bottom:8px}
.sc>summary{display:grid;grid-template-columns:18px minmax(0,1fr) auto;gap:12px;align-items:center;padding:11px 12px;cursor:pointer;list-style:none}
.sc>summary::-webkit-details-marker{display:none}
.sc>summary:hover{background:color-mix(in srgb,var(--ink) 3%,var(--surface))}
.sc .st-ico{color:var(--st)}
.sc .t{min-width:0}
.sc .line{display:block;font-weight:600;overflow-wrap:anywhere}
.sc .tags{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}
.sc .side{display:flex;align-items:center;gap:6px;flex-wrap:wrap;justify-content:flex-end}
.dur{font-size:12px;color:var(--ink-2);border:1px solid var(--hair);border-radius:999px;padding:2px 8px;white-space:nowrap;font-variant-numeric:tabular-nums}
.chev{width:7px;height:7px;border:solid var(--muted);border-width:0 1.6px 1.6px 0;transform:rotate(-45deg);margin:0 4px 0 2px}
.sc[open] .chev{transform:rotate(45deg)}
.sc .body{padding:4px 16px 16px;border-top:1px solid var(--hair)}
.desc{color:var(--ink-2);margin-top:12px}
.loc{font-size:12px;color:var(--muted);margin-top:4px}
.try .h{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-weight:600}
.try .when{color:var(--muted);font-weight:400;font-size:12px}
.steps{list-style:none;margin:8px 0 0;padding:0 0 0 8px;border-left:1px solid var(--hair)}
.steps li{position:relative;padding:4px 0 4px 16px}
.steps li::before{content:"";position:absolute;left:-3.5px;top:13px;width:6px;height:6px;border-radius:50%;background:var(--muted)}
.steps li.bad::before{background:var(--critical)}
.steps .d{color:var(--muted);font-size:12px;margin-left:8px;font-variant-numeric:tabular-nums}
.analysis{margin-top:14px;border:1px solid var(--hair);border-radius:10px;padding:10px 14px}
.analysis .dl{margin-top:0}
.shots{display:flex;flex-wrap:wrap;gap:10px;margin-top:12px}
.shots img{max-width:100%;width:420px;border:1px solid var(--ring);border-radius:10px;display:block}
.evi{margin-top:10px;display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px}
ul.list{margin:8px 0 0;padding-left:20px}ul.list li{margin:3px 0}
.card ul.list{margin-top:12px}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px;margin-bottom:16px}
.two>.card{margin-bottom:0}
.chip{display:inline-flex;align-items:center;gap:4px;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:500;color:var(--ink-2);background:color-mix(in srgb,var(--st) 13%,var(--surface));white-space:nowrap}
.chip svg{color:var(--st)}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th{text-align:left;font-size:12px;text-transform:uppercase;letter-spacing:.03em;color:var(--muted);font-weight:600;padding:8px 10px;border-bottom:1px solid var(--hair)}
td{padding:8px 10px;border-bottom:1px solid var(--hair);vertical-align:top}
.n{font-variant-numeric:tabular-nums;white-space:nowrap}
.foot{color:var(--muted);font-size:12.5px;text-align:center;padding:8px 0 0}
@media (max-width:900px){.hero{grid-template-columns:1fr}}
@media (max-width:620px){.kpi{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:640px){.sc>summary{grid-template-columns:18px minmax(0,1fr)}.sc .side{grid-column:2;justify-content:flex-start}.count{margin-left:0}.head{flex-direction:column}}
@media print{.acts,.toolbar,.nav{display:none!important}.card,.sc{break-inside:avoid}body{background:#fff}.wrap{padding:0}}
"""
)

JS = """
(function(){
var root=document.documentElement,theme=document.getElementById('theme'),saved=null;
try{saved=localStorage.getItem('e2e-theme')}catch(e){}
if(saved==='light'||saved==='dark')root.setAttribute('data-theme',saved);
if(theme)theme.addEventListener('click',function(){
  var dark=root.getAttribute('data-theme')?root.getAttribute('data-theme')==='dark':window.matchMedia('(prefers-color-scheme: dark)').matches;
  root.setAttribute('data-theme',dark?'light':'dark');
  try{localStorage.setItem('e2e-theme',dark?'light':'dark')}catch(e){}
});
var print=document.getElementById('print');
if(print)print.addEventListener('click',function(){window.print()});
var area=document.getElementById('scenarios');
if(area){
  var cards=[].slice.call(area.querySelectorAll('details.sc')),groups=[].slice.call(area.querySelectorAll('.group'));
  var buttons=[].slice.call(area.querySelectorAll('[data-filter]')),count=document.getElementById('count');
  var sel=document.getElementById('suite'),search=document.getElementById('q'),status='all',suite='',q='';
  function apply(){
    var shown=0;
    cards.forEach(function(el){
      var ok=(status==='all'||el.getAttribute('data-status')===status)&&(!suite||el.getAttribute('data-suite')===suite)&&(!q||el.getAttribute('data-text').indexOf(q)>=0);
      el.hidden=!ok;if(ok)shown++;
    });
    groups.forEach(function(g){g.hidden=![].some.call(g.querySelectorAll('details.sc'),function(el){return !el.hidden})});
    if(count)count.textContent='Hiển thị '+shown+'/'+cards.length+' kịch bản';
  }
  buttons.forEach(function(b){b.addEventListener('click',function(){status=b.getAttribute('data-filter');buttons.forEach(function(x){x.setAttribute('aria-pressed',x===b?'true':'false')});apply()})});
  if(sel)sel.addEventListener('change',function(){suite=sel.value;apply()});
  if(search)search.addEventListener('input',function(){q=search.value.trim().toLowerCase();apply()});
  var expand=document.getElementById('expand'),collapse=document.getElementById('collapse'),clear=document.getElementById('clear');
  if(expand)expand.addEventListener('click',function(){cards.forEach(function(el){if(!el.hidden)el.open=true})});
  if(collapse)collapse.addEventListener('click',function(){cards.forEach(function(el){el.open=false})});
  if(clear)clear.addEventListener('click',function(){
    status='all';suite='';q='';
    if(sel)sel.value='';if(search)search.value='';
    buttons.forEach(function(x){x.setAttribute('aria-pressed',x.getAttribute('data-filter')==='all'?'true':'false')});
    apply();
  });
}
window.addEventListener('beforeprint',function(){[].forEach.call(document.querySelectorAll('details'),function(d){d.setAttribute('data-was',d.open?'1':'0');d.open=true})});
window.addEventListener('afterprint',function(){[].forEach.call(document.querySelectorAll('details[data-was]'),function(d){d.open=d.getAttribute('data-was')==='1';d.removeAttribute('data-was')})});
})();
"""


class Ctx:
    """Tiếng nói của báo cáo: mọi chữ đi qua đây để che secret và escape; mọi link tính từ vị trí của file HTML."""

    def __init__(self, model, base):
        self.base = os.path.abspath(base)
        self.round_dir = model["round"]["dir"]
        self.secrets = model["redactions"]
        self.embed = model["embed"]

    def href(self, rel):
        """Artifact ghi trong mô hình bằng đường dẫn tương đối với thư mục vòng; link phải đúng từ `base`."""
        return quote(os.path.relpath(os.path.join(self.round_dir, str(rel)), self.base).replace(os.sep, "/"), safe="/")

    def t(self, text):
        return html.escape(redact(str(text or ""), self.secrets), quote=True)

    def rich(self, text):
        """Chữ đã escape, cho thêm **đậm** và `code`; xuống dòng thành <br>."""
        return re.sub(r"`([^`\n]+)`", r"<code>\1</code>", re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", self.t(text))).replace("\n", "<br>")

    def paras(self, text):
        """Đoạn văn: dòng `- ` thành gạch đầu dòng, dòng trống ngăn đoạn."""
        out, para, items = [], [], []

        def flush():
            if items:
                out.append("<ul class=\"list\">%s</ul>" % "".join("<li>%s</li>" % item for item in items))
                del items[:]
            if para:
                out.append("<p>%s</p>" % self.rich("\n".join(para)))
                del para[:]

        for line in str(text or "").split("\n"):
            if line.startswith("- "):
                flush()
                items.append(self.rich(line[2:]))
            elif not line.strip():
                flush()
            else:
                if items:
                    flush()
                para.append(line)
        flush()
        return "".join(out)

    def link(self, rel, name=None, title=None):
        return "<a href=\"%s\"%s>%s</a>" % (self.href(rel), ' title="%s"' % self.t(title) if title else "", self.t(name if name is not None else rel))

    def link_raw(self, rel, body):
        """Link với nội dung đã là HTML (đã đi qua `t` hoặc `rich`)."""
        return "<a href=\"%s\">%s</a>" % (self.href(rel), body)


def icon(name, size=14):
    return '<svg viewBox="0 0 24 24" width="%d" height="%d" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>' % (size, size, ICONS[name])


def chip(c, tone_name, name, text="", title=""):
    return '<span class="chip" style="--st:var(--%s)"%s>%s%s</span>' % (tone_name or "neutral", ' title="%s"' % c.t(title) if title else "", icon(name), c.t(text))


def fmt_ms(ms):
    if not ms or ms < 0:
        return "0 ms"
    if ms < 1000:
        return "%d ms" % round(ms)
    seconds = ms / 1000.0
    if seconds < 60:
        return ("%s s" % ("%.1f" % seconds).rstrip("0").rstrip(".")).replace(".", ",")
    return "%d phút %02d s" % (seconds // 60, int(seconds % 60))


def fmt_span(seconds):
    if seconds is None:
        return "—"
    if seconds < 60:
        return fmt_ms(seconds * 1000)
    return "%d phút %02d s" % (seconds // 60, int(seconds % 60))


def fmt_time(dt):
    return dt.strftime("%H:%M:%S %d/%m/%Y") if dt else "—"


def clock(dt):
    return dt.strftime("%H:%M:%S") if dt else "—"


def tone(var):
    return 'style="--st:var(--%s)"' % var


def _span(start, end):
    """Số giây từ `start` tới `end`; None khi thiếu một trong hai hoặc dữ liệu lệch (end trước start)."""
    return (end - start).total_seconds() if start and end and end > start else None


def _cases(model, run, part=None):
    for group in model["groups"]:
        for sc in group["cases"]:
            case = sc["runs"].get(run["label"]) if run else None
            if case and (part is None or case["part"] == part["label"]):
                yield case


# ---------- các khối ----------


def _header(c, model):
    round_ = model["round"]
    bits = [
        "<span>Bắt đầu lúc <b>%s</b></span>" % c.t(fmt_time(round_["started"])),
        "<span>Kéo dài <b>%s</b></span>" % c.t(fmt_span(_span(round_["started"], round_["ended"]))),
    ]
    if model["command"]:
        bits.append("<span>Lệnh <code>%s</code></span>" % c.t(model["command"]))
    bits.append("<span>Vòng <code>%s</code></span>" % c.t(round_["name"]))
    return (
        '<header class="head"><div class="id"><div class="mark">%s</div><div><h1>Báo cáo E2E — %s</h1><div class="sub">%s</div></div></div>'
        '<div class="acts"><button class="btn" id="print" type="button">In / Lưu PDF</button><button class="btn" id="theme" type="button">Chế độ tối</button></div></header>'
        % (icon("shield", 24), c.t(model["stack"]["name"]), "".join(bits))
    )


def _headline(model):
    total, counts, n = model["total"], model["counts"], len(model["runs"])
    if model["verdict"] == "blocked":
        return "warning", "blocked", "Cổng chặn vòng này: không kịch bản nào được chạy"
    if model["verdict"] == "empty":
        return "neutral", "dash", "Chưa có kịch bản nào được chạy trong vòng này"
    if model["verdict"] == "pass":
        return "good", "check", ("%d/%d kịch bản đạt cả %d lần" % (total, total, n)) if n > 1 else ("%d/%d kịch bản đạt" % (total, total))
    parts = []
    if counts["failed"]:
        parts.append("%d chưa đạt" % counts["failed"])
    if counts["partial"]:
        parts.append("%d chỉ đạt %s" % (counts["partial"], "1/2 lần" if n == 2 else "một phần"))
    if counts["notrun"]:
        parts.append("%d không chạy đủ" % counts["notrun"])
    return "critical", "alert", "%s trên %d kịch bản" % (", ".join(parts), total)


def _tile(c, label, value, color, more=""):
    return '<div class="tile" %s><div class="label"><span class="dot"></span>%s</div><div class="value">%d</div>%s</div>' % (
        tone(color),
        c.t(label),
        value,
        '<div class="more">%s</div>' % c.t(more) if more else "",
    )


def _run_line(c, model, run):
    worst = next((case for case in _cases(model, run) if case["state"] != "pass"), None)
    name = "check" if run["ok"] else STATE[worst["state"]][1] if worst else "dash"
    color = "good" if run["ok"] else STATE[worst["state"]][0] if worst else "neutral"
    bits = ["%d/%d kịch bản đạt" % (run["passed"], model["total"])]
    if run["ran"] != run["passed"]:
        bits.append("%d lượt chạy ra kết quả" % run["ran"])
    bits.append("bắt đầu %s · kéo dài %s" % (clock(run["start"]), fmt_span(_span(run["start"], run["end"]))))
    if len(run["parts"]) > 1:
        bits.append("gồm " + ", ".join(part["label"] for part in run["parts"]))
    return '<div class="run" %s>%s<span class="who">%s</span><span class="meta">%s</span></div>' % (tone(color), icon(name), c.t(run["label"]), c.t(" · ".join(bits)))


def _hero(c, model):
    counts, total, n, stats = model["counts"], model["total"], len(model["runs"]), model["stats"]
    color, icon_name, text = _headline(model)
    twice = n > 1
    notrun_color = "warning" if stats["blocked"] else "neutral"
    left = ['<div class="headline" %s>%s<span>%s</span></div>' % (tone(color), icon(icon_name, 20), c.t(text))]
    more = " · ".join("%d %s" % (stats[key], word) for key, word in (("blocked", "bị chặn"), ("skipped", "bỏ qua")) if stats[key])
    segments = [(counts["full"], "good", "Đạt"), (counts["partial"], "serious", "Đạt một phần"), (counts["failed"], "critical", "Chưa đạt"), (counts["notrun"], notrun_color, "Chưa chạy")]
    left.append(
        '<div class="kpi">%s%s%s%s</div>'
        % (
            _tile(c, ("Đạt %d/%d lần" % (n, n)) if twice else "Đạt", counts["full"], "good"),
            _tile(c, "Đạt 1/2 lần" if n == 2 else "Đạt một phần", counts["partial"], "serious"),
            _tile(c, "Chưa đạt", counts["failed"], "critical"),
            _tile(c, "Chưa chạy", counts["notrun"], notrun_color, more),
        )
    )
    if total:
        left.append(
            '<div class="seg" role="img" aria-label="%s">%s</div>'
            % (
                c.t(", ".join("%d %s" % (value, word) for value, _, word in segments)),
                "".join('<i style="--st:var(--%s);flex:%d" title="%s: %d"></i>' % (seg_color, value, c.t(word), value) for value, seg_color, word in segments if value),
            )
        )
    under = []
    if total and n:
        under.append(("%d trên %d kịch bản đạt cả %d lần" % (counts["full"], total, n)) if twice else ("%d trên %d kịch bản đạt" % (counts["full"], total)))
    if stats["setup"]:
        under.append("tách riêng %d bước chuẩn bị" % stats["setup"])
    if stats["flaky"]:
        under.append("%d lượt không ổn định, không tính đạt" % stats["flaky"])
    pre = model["preexisting"]
    if pre["flagged"] or pre["items"]:
        under.append("%d lỗi có sẵn từ trước" % max(pre["flagged"], len(pre["items"])))
    if under:
        left.append('<p class="under">%s</p>' % c.t(" · ".join(under)))
    if model["runs"]:
        left.append('<div class="runs">%s</div>' % "".join(_run_line(c, model, run) for run in model["runs"]))
    flagged = [sc for group in model["groups"] for sc in group["cases"] if sc["status"] in ("failed", "partial")]
    if flagged:
        items = "".join(
            '<li>%s<span class="cid">%s</span><a href="#s%d">%s</a></li>' % (icon(STATUS[sc["status"]][1]), c.t(sc["id"] or "—"), sc["order"], c.t(sc["title"])) for sc in flagged
        )
        left.append('<div class="alert"><div class="t">%sĐi thẳng đến kịch bản chưa đạt (%d)</div><ul>%s</ul></div>' % (icon("alert"), len(flagged), items))
    gate = model["gate"]
    rows = "".join("<dt>%s</dt><dd>%s</dd>" % (c.t(label), c.rich(value)) for label, value in model["core"])
    right = (
        '<aside class="card"><div class="eyebrow">Hồ sơ vòng chạy (run dossier)</div><dl class="dl">%s'
        "<dt>Cổng</dt><dd>%s</dd><dt>Thời lượng</dt><dd>%s</dd><dt>Phạm vi</dt><dd>%s</dd></dl></aside>"
        % (
            rows,
            chip(c, "good" if gate["passed"] else "critical", "check" if gate["passed"] else "blocked", gate["summary"], "Kết quả cổng của stack trước khi chạy test"),
            c.t(("%s cho %d lần chạy" % (fmt_span(_span(model["round"]["started"], model["round"]["ended"])), n)) if n else fmt_span(_span(model["round"]["started"], model["round"]["ended"]))),
            c.rich(model["scope"]),
        )
    )
    return '<div class="hero"><section class="card">%s</section>%s</div>' % ("".join(left), right)


def _pipeline(c, model):
    steps = []
    for i, step in enumerate(model["pipeline"]):
        color = "good" if step["ok"] else "critical"
        body = "<b>%s</b>" % c.t(step["name"]) + ('<span class="m">%s</span>' % c.t(step["detail"]) if step["detail"] else "")
        if step["file"]:
            body = c.link_raw(step["file"], body)
        steps.append('<span class="step" %s>%s%s</span>' % (tone(color), icon("check" if step["ok"] else "cross"), body))
        if i < len(model["pipeline"]) - 1:
            steps.append('<span class="arr" aria-hidden="true">→</span>')
    return '<section class="card"><div class="eyebrow">Chuẩn bị và cổng kiểm tra (setup pipeline)</div><div class="flow">%s</div></section>' % "".join(steps)


def _gate_table(c, model):
    gate, out = model["gate"], []
    if gate["lines"] is not None:
        out.append(
            '<table><thead><tr><th>Dòng</th><th>Kết quả</th><th>Chi tiết</th></tr></thead><tbody>%s</tbody></table>'
            % "".join(
                "<tr><td>%s</td><td>%s</td><td>%s%s</td></tr>"
                % (
                    c.t(line["name"]),
                    chip(c, "good" if line["ok"] else "critical", "check" if line["ok"] else "cross", "đạt" if line["ok"] else ("FAIL" if line["blocking"] else "chưa đạt")),
                    c.rich(line["detail"]),
                    '<div class="loc">%s</div>' % c.rich(line["hint"]) if line["hint"] and not line["ok"] else "",
                )
                for line in gate["lines"]
            )
        )
    links = [c.link(gate["file"], gate["file"], "Output của cổng ở dạng JSON")] if gate["file"] else []
    for again in gate["again"]:
        ok = again["ok"]
        links.append("%s %s" % (chip(c, "good" if ok else "critical" if ok is False else "neutral", "check" if ok else "cross" if ok is False else "dash", "đạt" if ok else "bị chặn" if ok is False else "không rõ"), c.link(again["path"], again["path"])))
    if links:
        out.append('<p class="loc">Các lần chạy cổng trong vòng: %s</p>' % "<br>".join(links))
    return "".join(out)


def _runs_table(c, model):
    rows = "".join(
        "<tr><td>%s</td><td>%s</td><td><code>%s</code>%s</td><td class=\"n\">%s</td><td class=\"n\">%s</td><td class=\"n\">%d/%d</td></tr>"
        % (
            c.t(run["label"]),
            c.t(part["label"]),
            c.t(part["command"] or "—"),
            " " + c.link(part["log"], "log") if part["log"] else "",
            clock(run["start"]) if pi == 0 else "",
            fmt_ms(sum(case["duration_ms"] for case in _cases(model, run, part))),
            len([case for case in _cases(model, run, part) if case["state"] == "pass"]),
            len(list(_cases(model, run, part))),
        )
        for run in model["runs"]
        for pi, part in enumerate(run["parts"])
    )
    setups = [(part["label"], case) for part in model["runs"][0]["parts"] for case in part["setups"]] if model["runs"] else []
    setup_rows = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td><td class=\"n\">%s</td></tr>" % (c.t(label), chip(c, STATE[case["state"]][0], STATE[case["state"]][1], STATE[case["state"]][2] or "đạt"), c.t(case["title"]), fmt_ms(case["duration_ms"]))
        for label, case in setups
    )
    return (
        '<h3>Các lần chạy</h3><table><thead><tr><th>Lần</th><th>Lượt chạy</th><th>Lệnh</th><th>Bắt đầu</th><th>Thời lượng</th><th>Đạt</th></tr></thead><tbody>%s</tbody></table>%s'
        % (
            rows,
            '<h4>Bước chuẩn bị</h4><table><thead><tr><th>Thuộc lượt chạy</th><th>Kết quả</th><th>Bước</th><th>Thời lượng</th></tr></thead><tbody>%s</tbody></table>' % setup_rows
            if setup_rows
            else "",
        )
    )


def _details(c, model):
    data, out = model["data"], []
    out.append(
        '<h3>Dữ liệu test</h3><dl class="dl"><dt>Nguồn</dt><dd>%s</dd><dt>Tạo lại trong vòng</dt><dd>%s</dd></dl>'
        % (
            c.t(data["source"]),
            chip(c, "good" if data["recreated"] else "critical", "check" if data["recreated"] else "cross", "đã tạo lại" if data["recreated"] else "KHÔNG tạo lại: trái luật mỗi vòng một dữ liệu mới"),
        )
    )
    for group in model["dossier"]:
        out.append('<h3>%s</h3><dl class="dl">%s</dl>' % (c.rich(group["title"]), "".join("<dt>%s</dt><dd>%s</dd>" % (c.t(label), c.rich(value)) for label, value in group["rows"])))
    out.append("<h3>Cổng</h3>%s" % _gate_table(c, model))
    if model["runs"]:
        out.append(_runs_table(c, model))
    return '<details class="card" id="details"><summary><h2>Hồ sơ chi tiết</h2><span class="loc">code, dữ liệu, cổng, lệnh của từng lần chạy</span></summary>%s</details>' % "".join(out)


def _analysis(c, sc):
    a = sc["analysis"]
    rows = "".join(
        "<dt>%s</dt><dd>%s</dd>" % (c.t(label), chip(c, "warning" if value else "good", "alert" if value else "check", "có" if value else "không") if isinstance(value, bool) else c.rich(value))
        for label, value in (
            ("Dừng ở bước", a.get("stopped_at", "")),
            ("Kỳ vọng", a.get("expected", "")),
            ("Thực tế", a.get("actual", "")),
            ("Phân loại", a.get("kind", "")),
            ("Có sẵn từ trước", a.get("preexisting", "")),
        )
        if value not in ("", None)
    )
    return '<div class="analysis"><dl class="dl">%s</dl></div>' % rows if rows else ""


def _try(c, model, run, case):
    color, name, word = STATE[case["state"]]
    head = '<div class="h">%s<span>%s</span><span class="when">%s%s</span></div>' % (
        chip(c, color, name, run["label"] + (" · " + word if word else "")),
        c.t(fmt_ms(case["duration_ms"])),
        c.t("thử lại %d lần · " % case["attempts"] if case["attempts"] > 1 else ""),
        c.t("lượt chạy %s" % case["part"] if case["part"] and len(run["parts"]) > 1 else ""),
    )
    if case["reason"]:
        head += '<p class="desc">%s</p>' % c.rich(case["reason"])
    steps = "".join(
        '<li%s style="margin-left:%dpx">%s%s%s</li>'
        % (
            "" if step["ok"] else ' class="bad"',
            16 * step["depth"],
            c.rich(step["title"]),
            '<span class="d">%s</span>' % c.t(fmt_ms(step["duration_ms"])) if step["duration_ms"] else "",
            "<pre>%s</pre>" % c.t(step["error"]) if step["error"] else "",
        )
        for step in case["steps"]
    )
    body = '<ol class="steps">%s</ol>' % steps if steps else '<p class="loc">Runner không ghi bước nào cho lượt chạy này.</p>'
    if case["error"]:
        body += "<pre>%s</pre>" % c.t(case["error"][:6000])
    return '<div class="try">%s%s</div>' % (head, body)


def _evidence(c, model, sc):
    shots, links = [], []
    for rel in sc["evidence"]:
        data = model["embed"].get(rel)
        if data:
            shots.append('<a href="%s"><img src="%s" alt="%s"></a>' % (c.href(rel), data, c.t("Ảnh chụp: " + rel)))
        else:
            links.append(c.link(rel, rel))
    return ('<div class="shots">%s</div>' % "".join(shots) if shots else "") + ('<div class="evi">%s</div>' % "".join(links) if links else "")


def _scenario(c, model, sc):
    color, name, text = STATUS[sc["status"]]
    n = len(model["runs"])
    if n > 1 and sc["status"] in ("full", "partial"):
        text = "Đạt %d/%d lần" % (sc["states"].count("pass"), n)
    chips = []
    for run in model["runs"]:
        state_color, state_icon, word = STATE[(sc["runs"].get(run["label"]) or {}).get("state", "none")]
        chips.append(chip(c, state_color, state_icon, run["label"] + (" · " + word if word else ""), text + (": " + sc["title"] if sc["title"] else "")))
    longest = max([case["duration_ms"] for case in sc["runs"].values()] or [0])
    search = " ".join(
        [sc["id"], sc["title"], " ".join(sc["tags"]), sc["suite_title"]]
        + [step["title"] for case in sc["runs"].values() for step in case["steps"]]
        + [case["error"][:400] for case in sc["runs"].values()]
    ).lower()
    tags = '<span class="tags">%s%s</span>' % (
        chip(c, color, name, text, "Trạng thái gộp của kịch bản qua %s" % ("các lần chạy" if n > 1 else "lượt chạy")),
        "".join('<span class="badge" title="%s">%s</span>' % (c.t(model["badges"].get(tag, "Chưa có chú thích cho tag này")), c.t(tag)) for tag in sc["tags"]),
    )
    body = []
    if sc["description"]:
        body.append('<p class="desc">%s</p>' % c.rich(sc["description"]))
    if sc["file"] or sc["path"]:
        where = sc["file"] + (":%d" % sc["line"] if sc["line"] else "")
        body.append('<p class="loc">%s</p>' % c.t(" · ".join(part for part in (where, sc["path"]) if part)))
    if not sc["runs"] and sc["reason"]:  # bị chặn trước khi có lần chạy nào: lý do nằm ở kịch bản, không ở lượt chạy
        body.append('<p class="desc">%s</p>' % c.rich(sc["reason"]))
    body.append(_analysis(c, sc))
    for run in model["runs"]:
        case = sc["runs"].get(run["label"])
        body.append(_try(c, model, run, case) if case else '<div class="try"><div class="h">%s</div></div>' % chip(c, "neutral", "dash", run["label"] + " · không chạy"))
    body.append(_evidence(c, model, sc))
    return (
        '<details class="sc" id="s%d"%s data-status="%s" data-suite="%s" data-text="%s"><summary><span class="st-ico">%s</span>'
        '<span class="t"><span class="line">%s<span class="title">%s</span></span>%s</span>'
        '<span class="side">%s%s<span class="chev" aria-hidden="true"></span></span></summary><div class="body">%s</div></details>'
        % (
            sc["order"],
            " " + tone(color) + ("" if sc["status"] == "full" else " open"),
            sc["status"],
            c.t(sc["suite"]),
            c.t(search),
            icon(name, 16),
            '<span class="cid">%s</span> ' % c.t(sc["id"]) if sc["id"] else "",
            c.t(sc["title"]),
            tags,
            "".join(chips),
            '<span class="dur">%s</span>' % c.t(fmt_ms(longest)) if longest else "",
            "".join(body),
        )
    )


def _scenarios(c, model):
    counts = model["counts"]
    filters = ['<button type="button" data-filter="all" aria-pressed="true">Tất cả <b>%d</b></button>' % model["total"]]
    for status, label in (("failed", "Chưa đạt"), ("partial", "Đạt một phần"), ("notrun", "Chưa chạy"), ("full", "Đạt")):
        if counts[status]:
            filters.append('<button type="button" data-filter="%s" aria-pressed="false">%s <b>%d</b></button>' % (status, c.t(label), counts[status]))
    options = "".join('<option value="%s">%s</option>' % (c.t(group["key"]), c.t(group["title"])) for group in model["groups"])
    tags = sorted(set(tag for group in model["groups"] for sc in group["cases"] for tag in sc["tags"]), key=lambda tag: (tag not in model["badges"], tag))
    legend = "".join(
        '<div class="li"><span class="badge%s" title="%s">%s</span><span>%s</span></div>'
        % ("" if tag in model["badges"] else " plain", c.t(model["badges"].get(tag, "Chưa có chú thích")), c.t(tag), c.t(model["badges"].get(tag, "Chưa có chú thích trong round.json")))
        for tag in tags
    )
    nav, body = [], []
    for group in model["groups"]:
        good, total = len([sc for sc in group["cases"] if sc["status"] == "full"]), len(group["cases"])
        color = "good" if good == total else "critical" if not good else "serious"
        seconds = sum(max([case["duration_ms"] for case in sc["runs"].values()] or [0]) for sc in group["cases"]) / 1000.0
        nav.append('<a href="#g%d">%s<b>%d/%d</b></a>' % (group["cases"][0]["order"], c.t(group["title"]), good, total))
        body.append(
            '<section class="group" id="g%d"%s><header class="gh"><h3>%s</h3><span class="dur">%d kịch bản</span>'
            '<div class="meter" role="img" aria-label="%d trên %d kịch bản đạt"><i style="width:%d%%"></i></div>'
            '<span class="m">%d/%d đạt · %s</span></header>%s</section>'
            % (
                group["cases"][0]["order"],
                " " + tone(color),
                c.t(group["title"]),
                total,
                good,
                total,
                round(100.0 * good / total),
                good,
                total,
                c.t(fmt_span(seconds) if any(sc["runs"] for sc in group["cases"]) else "không chạy"),
                "".join(_scenario(c, model, sc) for sc in group["cases"]),
            )
        )
    return (
        '<section class="card" id="scenarios"><h2>Danh sách kịch bản</h2>'
        '<div class="toolbar"><div class="filters" role="group" aria-label="Lọc theo trạng thái">%s</div>'
        '<select id="suite" aria-label="Lọc theo nhóm"><option value="">Mọi nhóm</option>%s</select>'
        '<input id="q" type="search" placeholder="Tìm theo tên, ID, bước hoặc lỗi" aria-label="Tìm kịch bản">'
        '<span class="count" id="count">Hiển thị %d/%d kịch bản</span>'
        '<button class="btn" id="expand" type="button">Mở tất cả</button><button class="btn" id="collapse" type="button">Thu gọn</button><button class="btn" id="clear" type="button">Xóa lọc</button></div>'
        '%s<nav class="nav" aria-label="Nhóm kịch bản">%s</nav>%s</section>'
        % ("".join(filters), options, model["total"], model["total"], '<div class="legend">%s</div>' % legend if legend else "", "".join(nav), "".join(body))
    )


def _after(c, model):
    out = []
    if model["residue"]:
        out.append('<section class="card"><h2>Vòng để lại trong dữ liệu test</h2><ul class="list">%s</ul></section>' % "".join("<li>%s</li>" % c.rich(line) for line in model["residue"]))
    after = model["stack_after"]
    if after["where"] or after["return"]:
        out.append(
            '<section class="card"><h2>Stack đang ở đâu</h2><p class="desc">%s%s</p></section>'
            % (c.rich(after["where"]), " · trả lại bằng <code>%s</code>" % c.t(after["return"]) if after["return"] else "")
        )
    if model["preexisting"]["items"]:
        out.append(
            '<section class="card"><h2>Lỗi có sẵn từ trước</h2><p class="desc">Không thuộc thay đổi đang test: báo cáo tách riêng, không sửa trong vòng.</p><ul class="list">%s</ul></section>'
            % "".join("<li>%s</li>" % c.rich(line) for line in model["preexisting"]["items"])
        )
    return '<div class="two">%s</div>' % "".join(out) if out else ""


def _notes(c, model):
    return '<section class="card"><h2>Ghi chú</h2>%s</section>' % "".join('<div class="block"><h3>%s</h3>%s</div>' % (c.rich(note["title"]), c.paras(note["text"])) for note in model["notes"]) if model["notes"] else ""


def _size(n):
    if n < 1024:
        return "%d B" % n
    return "%.1f KB" % (n / 1024.0) if n < 1024 * 1024 else "%.1f MB" % (n / 1024.0 / 1024.0)


def _artifacts(c, model):
    rows = "".join("<tr><td>%s</td><td class=\"n\">%s</td></tr>" % (c.link(a["path"], a["path"]), c.t(_size(a["size"]))) for a in model["artifacts"])
    return (
        '<section class="card"><h2>Artifact của vòng</h2><p class="desc">Thư mục <code>%s</code>, không commit.</p><table><thead><tr><th>File</th><th class="n">Kích thước</th></tr></thead><tbody>%s</tbody></table></section>'
        % (c.t(model["round"]["dir"]), rows)
    )


def render(model, base=""):
    """HTML hoàn chỉnh của báo cáo. `base` là thư mục chứa file HTML: bản lưu ở thư mục vòng, bản mới nhất ở `latest/`."""
    c = Ctx(model, base or model["round"]["dir"])
    started = model["round"]["started"]
    title = "Báo cáo E2E — %s · %s" % (model["stack"]["name"], started.strftime("%Y-%m-%d %H:%M") if started else model["round"]["name"])
    parts = [_header(c, model), _hero(c, model), _pipeline(c, model), _details(c, model), _scenarios(c, model), _after(c, model), _notes(c, model), _artifacts(c, model)]
    foot = "Tệp HTML độc lập, dựng bằng <code>%s</code>. Không tải CSS/JS từ mạng; mở trực tiếp bằng file://." % c.t("tools/stack %s report" % model["stack"]["name"])
    return '<!DOCTYPE html>\n<html lang="vi">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>%s</title>\n<style>%s</style>\n</head>\n<body>\n<div class="wrap">\n%s\n<p class="foot">%s</p>\n</div>\n<script>%s</script>\n</body>\n</html>\n' % (
        c.t(title),
        CSS,
        "\n".join(parts),
        foot,
        JS,
    )
