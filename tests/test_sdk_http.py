"""Actual installed SDK requests against original loopback responses."""
import json,tempfile,threading,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from nstdata_ai_crawl import NstDataClient
from capture import capture_one,accepted_state
class SdkHttpTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.requests=[];cls.payload={};cls.storage=b'';cls.fail=False
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*args):pass
   def do_POST(self):
    body=json.loads(self.rfile.read(int(self.headers['Content-Length'])));cls.requests.append(('POST',self.path,body,self.headers.get('x-api-key')))
    data=json.dumps({'code':200,'err':False,'data':cls.payload}).encode();self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
   def do_GET(self):
    cls.requests.append(('GET',self.path,None,self.headers.get('x-api-key')))
    if cls.fail:self.send_response(503);self.end_headers();return
    self.send_response(200);self.send_header('Content-Length',str(len(cls.storage)));self.end_headers();self.wfile.write(cls.storage)
  cls.server=ThreadingHTTPServer(('127.0.0.1',0),Handler);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
 def setUp(self):
  type(self).requests=[];type(self).payload={'id':'original-local-task','status':'completed','success':True,'data':{'truncated':False,'metadata':{'statusCode':200}}};type(self).storage=b'<h1>Original reference</h1>';type(self).fail=False
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.client=NstDataClient('fictional-contract-key',base_url='http://127.0.0.1:'+str(self.server.server_port));self.addCleanup(self.client.close)
 def call(self):return capture_one('https://example.test/public',Path(self.tmp.name)/'capture',self.client)
 def test_real_inline_request_and_auth(self):
  self.payload['data']['html']='<h1>Original inline</h1>';r=self.call();self.assertEqual(r['status'],'accepted-observation');self.assertEqual(self.requests[0],('POST','/api/v1/crawl/scrape',{'url':'https://example.test/public','formats':['html'],'onlyMainContent':False,'timeout':60000},'fictional-contract-key'));self.assertEqual((Path(self.tmp.name)/'capture/page.html').read_text(),'<h1>Original inline</h1>')
 def test_real_storage_reference(self):
  self.payload['data']['htmlRef']='local-ref';r=self.call();self.assertEqual(r['status'],'accepted-observation');self.assertEqual(len(self.requests),2);self.assertEqual(parse_qs(urlsplit(self.requests[1][1]).query),{'st':['local-ref']});self.assertEqual((Path(self.tmp.name)/'capture/page.html').read_bytes(),self.storage)
 def test_unknown_truncation_has_no_body(self):
  del self.payload['data']['truncated'];self.payload['data']['htmlRef']='unused';self.assertEqual(self.call()['status'],'review');self.assertEqual(len(self.requests),1)
 def test_truncated_has_no_reference_read(self):
  self.payload['data'].update(truncated=True,htmlRef='unused');self.assertEqual(self.call()['status'],'review');self.assertEqual(len(self.requests),1)
 def test_unsuccessful_target_has_no_body(self):
  self.payload['data']['metadata']['statusCode']=404;self.payload['data']['html']='missing';self.assertEqual(self.call()['status'],'review')
 def test_storage_error_does_not_resubmit(self):
  self.payload['data']['htmlRef']='local-ref';type(self).fail=True;self.assertEqual(self.call()['status'],'review');self.assertEqual([x[0] for x in self.requests],['POST','GET'])
 def test_no_overwrite_or_request(self):
  (Path(self.tmp.name)/'capture').mkdir()
  with self.assertRaises(FileExistsError):self.call()
  self.assertFalse(self.requests)
 def test_manifest_and_credential_exclusion(self):
  self.payload['data']['html']='<h1>Original page</h1>';self.call();folder=Path(self.tmp.name)/'capture';m=json.loads((folder/'manifest.json').read_text());self.assertIs(m['pages'][0]['truncated'],False);self.assertEqual(m['pages'][0]['html'],'page.html');self.assertNotIn('fictional-contract-key',(folder/'capture.json').read_text())
 def test_boolean_status_not_accepted(self):self.assertFalse(accepted_state('completed',True,True,False))
if __name__=='__main__':unittest.main()
