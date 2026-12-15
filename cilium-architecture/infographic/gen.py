"""AntV Infographic 문법(.txt) → 단일 HTML (라이브러리 인라인, 노션 임베드용).
usage: python3 gen.py <infographic.min.js> <src_dir> <out_dir>
"""
import sys, os, json, html
JS, SRC, OUT = sys.argv[1:4]
lib = open(JS, encoding="utf-8").read().replace("</script>", "<\\/script>")
os.makedirs(OUT, exist_ok=True)
for f in sorted(os.listdir(SRC)):
    if not f.endswith(".txt"): continue
    syn = open(os.path.join(SRC, f), encoding="utf-8").read()
    name = f[:-4]
    title = next((l.strip()[6:] for l in syn.splitlines() if l.strip().startswith("title ")), name)
    page = f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>{html.escape(title)} - Infographic</title>
<style>html,body{{margin:0;height:100%;background:transparent;font-family:'Pretendard','Noto Sans KR','Apple SD Gothic Neo',sans-serif}}
#container{{width:100%;height:100%}}#container svg{{width:100%;height:100%}}</style></head>
<body><div id="container"></div>
<script>{lib}</script>
<script>
const SYNTAX = {json.dumps(syn, ensure_ascii=False)};
const ig = new AntVInfographic.Infographic({{container:'#container',width:'100%',height:'100%'}});
ig.render(SYNTAX);
document.fonts && document.fonts.ready.then(()=>ig.render(SYNTAX)).catch(e=>console.error(e));
</script></body></html>"""
    open(os.path.join(OUT, name + ".html"), "w", encoding="utf-8").write(page)
    print("OK", name)
