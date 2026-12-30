"""Compile explicitly marked troubleshooting branches into an offline app."""
from __future__ import annotations
import argparse,json,re
from graphlib import TopologicalSorter,CycleError
from pathlib import Path
from bs4 import BeautifulSoup
from capture import load_pages,one_text,output_dir,dump,script_json,capture_one
ROOT=Path(__file__).parent
def parse(html,url,sha):
    soup=BeautifulSoup(html,'html.parser');mains=soup.select('main[data-start]')
    if len(mains)!=1:raise ValueError('exactly one marked guide is required')
    main=mains[0];elements=main.select('section[data-node-id]')
    if not 1<=len(elements)<=50:raise ValueError('guide needs 1 to 50 nodes')
    nodes={}
    for section in elements:
        key=section.get('data-node-id');kind=section.get('data-kind')
        if not isinstance(key,str) or not re.fullmatch(r'[a-z][a-z0-9-]{0,39}',key) or key in nodes:raise ValueError('invalid or duplicate node ID')
        if kind not in {'question','outcome'}:raise ValueError('unknown node kind')
        node={'id':key,'kind':kind,'label':one_text(section,'[data-label]')}
        options=section.select('[data-next]')
        if kind=='question':
            if not 2<=len(options)<=6:raise ValueError('question needs 2 to 6 explicit options')
            node['options']=[{'label':x.get_text(' ',strip=True),'next':x.get('data-next')} for x in options]
            labels=[x['label'] for x in node['options']]
            if any(not x or len(x)>200 for x in labels) or len(set(labels))!=len(labels):raise ValueError('invalid or duplicate option label')
        else:
            if options:raise ValueError('outcome cannot contain next options')
            node['result']=one_text(section,'[data-result]')
        nodes[key]=node
    start=main.get('data-start');validate(nodes,start)
    return {'start':start,'nodes':nodes,'source_url':url,'source_html_sha256':sha}
def validate(nodes,start):
    if start not in nodes:raise ValueError('unknown start node')
    edges={k:[o['next'] for o in n.get('options',[])] for k,n in nodes.items()}
    if any(target not in nodes for targets in edges.values() for target in targets):raise ValueError('dangling option target')
    try:tuple(TopologicalSorter(edges).static_order())
    except CycleError:raise ValueError('guide contains a cycle') from None
    visited=set();stack=[start]
    while stack:
        key=stack.pop()
        if key in visited:continue
        visited.add(key);stack.extend(edges[key])
    if visited!=set(nodes):raise ValueError('guide has unreachable nodes')
def app(tree):
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Offline fixture troubleshooter</title>
<style>body{font:18px system-ui;max-width:48rem;margin:3rem auto;padding:1rem;background:#f2f7fa;color:#193244}main{padding:2rem;background:white;border-radius:1rem}button{padding:.7rem 1.2rem;margin:.3rem;border:1px solid #648491;background:#edf9f6}pre{white-space:pre-wrap;font-size:.85rem}</style>
<h1>Offline fixture troubleshooter</h1><p>Uses explicit guide branches. No model requests, telemetry or storage.</p><main><h2 id="question"></h2><p id="result"></p><div id="options"></div><button id="back">Back</button><button id="reset">Restart</button><h3>Path record</h3><pre id="path"></pre></main>
<script type="application/json" id="guide">TREE</script><script>
const guide=JSON.parse(document.querySelector('#guide').textContent),history=[guide.start];
function render(){const key=history[history.length-1],node=guide.nodes[key];document.querySelector('#question').textContent=node.label;document.querySelector('#result').textContent=node.result||'';const area=document.querySelector('#options');area.replaceChildren();for(const option of node.options||[]){const b=document.createElement('button');b.textContent=option.label;b.addEventListener('click',()=>{history.push(option.next);render();});area.append(b);}document.querySelector('#back').disabled=history.length===1;document.querySelector('#path').textContent=JSON.stringify({node_ids:history.slice(),source:guide.source_url},null,2);document.body.dataset.node=key;}
document.querySelector('#back').addEventListener('click',()=>{if(history.length>1)history.pop();render();});document.querySelector('#reset').addEventListener('click',()=>{history.splice(0,history.length,guide.start);render();});render();
</script></html>""".replace('TREE',script_json(tree))
def run(manifest,out):
    origin,pages,withheld=load_pages(manifest)
    if len(pages)!=1 or withheld:raise ValueError('compile requires exactly one accepted complete guide observation')
    page=pages[0];tree=parse(page['html'],page['url'],page['sha256'])
    report={'origin':origin,'status':'pass','summary':{'nodes':len(tree['nodes']),'questions':sum(n['kind']=='question' for n in tree['nodes'].values()),'outcomes':sum(n['kind']=='outcome' for n in tree['nodes'].values()),'edges':sum(len(n.get('options',[])) for n in tree['nodes'].values())},'scope':'explicit marked branches only; no inferred troubleshooting guidance'}
    out=output_dir(out);dump(out/'tree.json',tree);dump(out/'report.json',report);(out/'app.html').write_text(app(tree),encoding='utf-8');(out/'report.md').write_text('# Guide compilation\n\n'+json.dumps(report['summary'],sort_keys=True)+'\n\nOpen the [offline troubleshooter](app.html). The bundled demo guide is original fictional material; review the provenance of other inputs.\n');return report
def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    for name in ['demo','build']:
        q=s.add_parser(name);q.add_argument('--manifest',default=str(ROOT/'fixtures/manifest.json'));q.add_argument('--out',required=True)
    q=s.add_parser('collect');q.add_argument('--url',required=True);q.add_argument('--out',required=True);a=p.parse_args()
    if a.command=='collect':r=capture_one(a.url,a.out);print(r['status']);return 0 if r['status']=='accepted-observation' else 2
    try:r=run(a.manifest,a.out)
    except (ValueError,OSError) as exc:p.exit(1,type(exc).__name__+': guide was not compiled\n')
    print(json.dumps(r['summary'],sort_keys=True));return 0
if __name__=='__main__':raise SystemExit(main())
