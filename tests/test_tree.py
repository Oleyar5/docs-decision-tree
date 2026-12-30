import copy,json,tempfile,unittest
from pathlib import Path
from tree import parse,validate,run,app
from capture import load_pages,script_json
ROOT=Path(__file__).resolve().parents[1]
class TreeTests(unittest.TestCase):
 def setUp(self):self.page=load_pages(ROOT/'fixtures/manifest.json')[1][0];self.tree=parse(self.page['html'],self.page['url'],self.page['sha256'])
 def test_original_graph(self):self.assertEqual(len(self.tree['nodes']),5);self.assertEqual(self.tree['start'],'start')
 def test_dangling_choice_rejected(self):
  self.tree['nodes']['start']['options'][0]['next']='absent'
  with self.assertRaisesRegex(ValueError,'dangling'):validate(self.tree['nodes'],'start')
 def test_cycle_rejected(self):
  self.tree['nodes']['preview']['options'][0]['next']='start'
  with self.assertRaisesRegex(ValueError,'cycle'):validate(self.tree['nodes'],'start')
 def test_unreachable_node_rejected(self):
  self.tree['nodes']['orphan']={'id':'orphan','kind':'outcome','label':'Orphan','result':'unused'}
  with self.assertRaisesRegex(ValueError,'unreachable'):validate(self.tree['nodes'],'start')
 def test_unknown_start_rejected(self):
  with self.assertRaisesRegex(ValueError,'start'):validate(self.tree['nodes'],'missing')
 def test_duplicate_id_rejected(self):
  html=self.page['html'].replace('data-node-id="load"','data-node-id="start"')
  with self.assertRaisesRegex(ValueError,'duplicate'):parse(html,'https://example.test/guide','hash')
 def test_unsupported_kind_rejected(self):
  with self.assertRaisesRegex(ValueError,'kind'):parse(self.page['html'].replace('data-kind="outcome"','data-kind="generated"'),'https://example.test/guide','hash')
 def test_duplicate_choice_labels_rejected(self):
  with self.assertRaisesRegex(ValueError,'option label'):parse(self.page['html'].replace('>No</button>','>Yes</button>'),'https://example.test/guide','hash')
 def test_safe_script_and_text_renderer(self):
  self.tree['nodes']['start']['label']='</script><img src=x onerror=alert(1)>';html=app(self.tree);self.assertNotIn('</script><img',html);self.assertIn('.textContent=',html)
 def test_unknown_capture_refuses_compile(self):
  with tempfile.TemporaryDirectory() as tmp:
   m=Path(tmp)/'manifest.json';m.write_text(json.dumps({'pages':[{'url':'https://example.test/guide','task_status':'completed','success':True,'http_status':200,'truncated':None}]}))
   with self.assertRaisesRegex(ValueError,'accepted'):run(m,Path(tmp)/'out')
 def test_output_and_no_overwrite(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'out';r=run(ROOT/'fixtures/manifest.json',out);self.assertEqual(r['summary'],{'nodes':5,'questions':2,'outcomes':3,'edges':4});self.assertTrue((out/'app.html').exists())
   with self.assertRaises(FileExistsError):run(ROOT/'fixtures/manifest.json',out)
if __name__=='__main__':unittest.main()
