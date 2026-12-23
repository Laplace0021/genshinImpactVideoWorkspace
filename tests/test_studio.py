import importlib.util, json, pathlib, shutil, subprocess, sys, tempfile, unittest, wave
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('studio_cli',ROOT/'studio/tools/studio.py'); cli=importlib.util.module_from_spec(spec);spec.loader.exec_module(cli)
EP='s01-a01-e01'
class StudioTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.r=pathlib.Path(self.temp.name).resolve();shutil.copytree(ROOT/'studio',self.r/'studio');shutil.copytree(ROOT/'references',self.r/'references');self.p,self.m=cli.get_manifest(self.r,EP)
 def tearDown(self):self.temp.cleanup()
 def write(self,relative,data=b'test'):
  p=self.r/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return relative
 def wav(self,relative,frames=1000):
  p=self.r/relative;p.parent.mkdir(parents=True,exist_ok=True)
  with wave.open(str(p),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(1000);w.writeframes(b'\x00\x00'*frames)
  return relative
 def ready(self):
  self.write('references/canon-rules.md',b'Fixture rulebook');self.write('references/lore-sources/test.txt',b'Fixture source');cfg={'canon_rules':{'path':'references/canon-rules.md','status':'reviewed','review_reference':'Synthetic owner fixture'},'lore_archive':{'path':'references/lore-sources/test.txt','status':'reviewed','review_reference':'Synthetic owner fixture'}};(self.r/'studio/config/sources.json').write_text(json.dumps(cfg));self.m['episode_dir']='episode';(self.r/'episode').mkdir()
  for i,ch in enumerate(self.m['chapters']):ch['narration_wav']=self.wav(f'episode/{i:02}.wav');ch['script']=self.write(f'episode/{i:02}.txt')
  for k in self.m['artifacts']:self.m['artifacts'][k]=self.write(f'episode/{k}.txt')
  for g in self.m['gates']:self.m['gates'][g]={'status':'approved','owner_reference':'synthetic approval','artifact_reference':'synthetic evidence','recorded_at':'2026-12-23','revision':self.m['revision']}
 def test_initial_blocks(self):
  report=cli.check(self.r,self.m,'research');self.assertFalse(report['record_check_passed']);self.assertIn('Source missing or review not recorded: canon_rules',report['blockers']);self.assertFalse(cli.source_status(self.r)[1]['present'])
 def test_placeholder_detection(self):
  self.assertTrue(cli.source_status(self.r)[0]['placeholder_detected'])
 def test_order_and_hash(self):
  self.ready();a=cli.inspect(self.r,self.m);self.assertTrue(a['complete']);self.assertEqual(a['total_seconds'],10);self.assertEqual(a['chapters'][1]['timeline_start_seconds'],1);self.assertEqual(len(a['chapters'][0]['sha256']),64)
 def test_missing_wav_offsets(self):
  self.ready();(self.r/self.m['chapters'][2]['narration_wav']).unlink();a=cli.inspect(self.r,self.m);self.assertFalse(a['complete']);self.assertIsNone(a['total_seconds']);self.assertIsNone(a['chapters'][3]['timeline_start_seconds'])
 def test_truncated_wav_blocks(self):
  self.ready();p=self.r/self.m['chapters'][0]['narration_wav'];p.write_bytes(p.read_bytes()[:-20]);self.assertFalse(cli.inspect(self.r,self.m)['complete'])
 def test_unreadable_wav_blocks(self):
  self.ready();p=self.r/self.m['chapters'][0]['narration_wav'];p.write_bytes(b'not a wav');self.assertFalse(cli.inspect(self.r,self.m)['complete'])
 def test_duplicate_wav_blocks(self):
  self.ready();self.m['chapters'][1]['narration_wav']=self.m['chapters'][0]['narration_wav'];self.assertFalse(cli.inspect(self.r,self.m)['complete'])
 def test_approval_and_release_gates(self):
  self.ready();self.assertTrue(cli.check(self.r,self.m,'publish_youtube')['record_check_passed']);self.assertFalse(cli.check(self.r,self.m,'publish_social')['record_check_passed']);self.m['youtube']={'publication_url':'https://youtu.be/synthetic-test','published_at':'2026-12-23','verification_reference':'synthetic local fixture only'};self.assertTrue(cli.check(self.r,self.m,'publish_social')['record_check_passed']);self.m['revision']+=1;self.assertFalse(cli.check(self.r,self.m,'render')['record_check_passed'])
 def test_bind_backup_and_no_overwrite(self):
  (self.r/'episode').mkdir();x=cli.bind(self.r,EP,'episode');self.assertTrue(x['changed']);self.assertTrue((self.r/x['backup']).is_file());_,m=cli.get_manifest(self.r,EP);self.assertEqual(m['revision'],2);self.assertEqual(m['episode_dir'],'episode');self.assertFalse(cli.bind(self.r,EP,'episode')['changed'])
 def test_new_and_duplicate(self):
  x=cli.new_episode(self.r,'s01-a01-e02','test',['Part 1']);self.assertTrue((self.r/x['created']).is_file());with_self=self.assertRaises(cli.StudioError)
  with with_self:cli.new_episode(self.r,'s01-a01-e02','other',['Part 1'])
 def test_handoff_creates_distinct_packets(self):
  a=cli.handoff(self.r,self.m);b=cli.handoff(self.r,self.m);self.assertNotEqual(a['created'],b['created']);self.assertEqual(cli.read_json(self.r/a['created'])['base_revision'],1)
 def test_paths_reject_escape(self):
  with self.assertRaises(cli.StudioError):cli.safe(self.r,'../other')
  with self.assertRaises(cli.StudioError):cli.manifest_path(self.r,'../wrong')
class InstallerTests(unittest.TestCase):
 def test_dryrun_apply_preserve(self):
  with tempfile.TemporaryDirectory() as t:
   r=pathlib.Path(t);(r/'AGENTS.md').write_text('existing');(r/'opencode.jsonc').write_text('{// my provider\n}');(r/'references').mkdir();(r/'references/canon-rules.md').write_text('existing canon')
   cmd=[sys.executable,str(ROOT/'install.py'),'--target',t];a=subprocess.run(cmd,capture_output=True,text=True,check=True);self.assertFalse((r/'studio').exists());self.assertIn('DRY RUN',a.stdout)
   b=subprocess.run(cmd+['--apply'],capture_output=True,text=True,check=True);self.assertTrue((r/'studio/tools/studio.py').is_file());self.assertEqual((r/'AGENTS.md').read_text(),'existing');self.assertFalse((r/'opencode.json').exists());self.assertEqual((r/'references/canon-rules.md').read_text(),'existing canon')
   c=subprocess.run(cmd,capture_output=True,text=True,check=True);self.assertIn('0 new',c.stdout)
if __name__=='__main__':unittest.main()
