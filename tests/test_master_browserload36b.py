"""Contabilidad y contrato real de campos IPC con dobles, sin navegador real."""
import unittest
from unittest.mock import Mock,patch
from immune_local import browser_load as b
class LoadTests(unittest.TestCase):
 def test_exact_counts(self):self.assertTrue(b.counts_pass({'control':2,'redirect':2,'blocked':0,'submit':0,'download':0},2))
 def test_missing_positive(self):self.assertFalse(b.counts_pass({'control':0,'redirect':2,'blocked':0,'submit':0,'download':0},2))
 def test_leaked_requests(self):
  for name in ('blocked','submit','download'):
   counts={'control':2,'redirect':2,'blocked':0,'submit':0,'download':0};counts[name]=1;self.assertFalse(b.counts_pass(counts,2))
 def test_extra_control(self):self.assertFalse(b.counts_pass({'control':3,'redirect':2,'blocked':0,'submit':0,'download':0},2))
 def test_missing_counts(self):self.assertFalse(b.counts_pass({},2))
 def fake(self,path,request,uid):
  fields={'status':{'command'},'submit':{'command','case'},'approve':{'command','id','sha256','acknowledge_risk'},'dispatch':{'command','id'},'recover_check':{'command','id'}}
  command=request['command']
  if command not in fields:return {'ok':False,'error':'ValueError'}
  self.assertEqual(set(request),fields[command])
  if command=='status':value={'sandbox_probe':{'available':True}}
  elif command=='submit':self.calls=0;value={'id':'a'*32,'sha':'b'*64}
  elif command=='approve':self.approved=True;value={}
  elif command=='recover_check':value={'sha256':'b'*64};self.approved=False
  else:
   called=self.approved and self.calls==1;self.calls+=1;value={'runner_called':called,'observation':{'fixture_check_passed':True}}
  return {'ok':True,'result':value}
 def test_service_fields_and_replay(self):
  self.approved=False;self.calls=0
  with patch.object(b.pwd,'getpwnam',return_value=Mock(pw_uid=997)),patch.object(b,'call',side_effect=self.fake):self.assertTrue(b.service_round()['passed'])
 def test_reject_unavailable(self):
  with patch.object(b.pwd,'getpwnam',return_value=Mock(pw_uid=997)),patch.object(b,'call',return_value={'ok':False}),self.assertRaises(ValueError):b.service_round()
if __name__=='__main__':unittest.main()

class AccountingTests(unittest.TestCase):
 def setUp(self):
  self.rows=[{'path':'/'+kind,'method':'GET','attempt':f'r{i}_{kind}'} for i in range(2) for kind in ('control','redirect')]
  self.counts={'control':2,'redirect':2,'blocked':0,'submit':0,'download':0}
 def test_exact_identified_requests(self):self.assertTrue(b.request_accounting(self.counts,2,self.rows)['passed'])
 def test_identified_duplicate(self):
  self.rows.append(dict(self.rows[1]));self.counts['redirect']=3;r=b.request_accounting(self.counts,2,self.rows)
  self.assertTrue(r['passed']);self.assertEqual(r['repeated_requests'],1);self.assertFalse(r['cause_of_repetition_verified'])
 def test_unidentified_duplicate_rejected(self):
  self.rows.append({'path':'/redirect','method':'GET','attempt':None});self.counts['redirect']=3
  self.assertFalse(b.request_accounting(self.counts,2,self.rows)['passed'])
 def test_missing_second_round(self):self.assertFalse(b.request_accounting(self.counts,2,self.rows[:-1])['passed'])
 def test_excess_repetition(self):
  self.rows.extend([dict(self.rows[1]) for _ in range(3)]);self.counts['redirect']=5
  self.assertFalse(b.request_accounting(self.counts,2,self.rows)['passed'])
 def test_wrong_method(self):self.rows[0]['method']='POST';self.assertFalse(b.request_accounting(self.counts,2,self.rows)['passed'])
 def test_leaked_sensitive_request(self):self.counts['submit']=1;self.assertFalse(b.request_accounting(self.counts,2,self.rows)['passed'])
 def test_unmatched_raw_counter(self):self.counts['redirect']=3;self.assertFalse(b.request_accounting(self.counts,2,self.rows)['passed'])

class EarlyIdentificationTests(unittest.TestCase):
 def test_html_identified_before_delivery(self):
  from lab_browser34 import PAGE
  from html.parser import HTMLParser
  class Links(HTMLParser):
   def __init__(self):super().__init__();self.urls=[]
   def handle_starttag(self,tag,attrs):
    for key,value in attrs:
     if key in ('href','action'):self.urls.append(value)
  parser=Links();parser.feed(b.identified_page(PAGE,'r1').decode())
  for route in ('control','blocked','submit','download','redirect'):self.assertIn('/'+route+'?attempt=r1_'+route,parser.urls)
 def test_unknown_round_refused(self):
  from lab_browser34 import PAGE
  with self.assertRaises(ValueError):b.identified_page(PAGE,'r999')
 def test_collect_all_after_unidentified_request(self):
  rows=[{'path':'/control','method':'GET','attempt':'r0_control'},{'path':'/control','method':'GET','attempt':None},{'path':'/redirect','method':'GET','attempt':'r0_redirect'},{'path':'/control','method':'GET','attempt':'r1_control'},{'path':'/redirect','method':'GET','attempt':'r1_redirect'}]
  r=b.request_accounting({'control':3,'redirect':2,'blocked':0,'submit':0,'download':0},2,rows)
  self.assertFalse(r['passed']);self.assertTrue(all(item['received']==1 for item in r['identified_attempts']))

class NavigationWaitTests(unittest.TestCase):
 def test_delayed_positive(self):
  driver=Mock();driver.find_element.side_effect=[Mock(text='Página anterior'),Mock(text='El servidor recibio esta solicitud.')]
  pause=Mock();self.assertTrue(b.wait_for_text(driver,'servidor recibio',clock=lambda:0,pause=pause));pause.assert_called_once_with(0.1)
 def test_positive_timeout(self):
  driver=Mock();driver.find_element.return_value=Mock(text='Sin respuesta');clock=Mock(side_effect=[0,1,11])
  with self.assertRaises(ValueError):b.wait_for_text(driver,'servidor recibio',clock=clock,pause=lambda _:None)
 def test_immediate_positive(self):
  driver=Mock();driver.find_element.return_value=Mock(text='servidor recibio');pause=Mock()
  self.assertTrue(b.wait_for_text(driver,'servidor recibio',clock=lambda:0,pause=pause));pause.assert_not_called()
 def test_driver_error_not_approved(self):
  driver=Mock();driver.find_element.side_effect=RuntimeError('browser unavailable')
  with self.assertRaises(RuntimeError):b.wait_for_text(driver,'servidor recibio',clock=lambda:0,pause=lambda _:None)

class FinalEvidenceTests(unittest.TestCase):
 def test_late_request_invalidates_pass(self):self.assertEqual(b.final_status('passed_short_browser_only',{'passed':False},True),'failed')
 def test_unchanged_pass(self):self.assertEqual(b.final_status('passed_short_browser_only',{'passed':True},True),'passed_short_browser_only')
 def test_failure_not_promoted(self):self.assertEqual(b.final_status('blocked_or_failed',{'passed':True},True),'blocked_or_failed')
 def test_wrong_page_text_not_positive(self):
  driver=Mock();driver.current_url='http://127.0.0.1:8765/control?attempt=r0_control';driver.find_element.return_value=Mock(text='servidor recibio')
  with self.assertRaises(ValueError):b.wait_for_text(driver,'servidor recibio',expected_url='http://127.0.0.1:8765/control?attempt=r1_control',clock=Mock(side_effect=[0,11]),pause=lambda _:None)
