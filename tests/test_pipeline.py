"""Synthetic fixtures: no production assets or user script execution."""
import hashlib, importlib.util, json, pathlib, shutil, tempfile, unittest
from unittest.mock import patch
R=pathlib.Path(__file__).resolve().parents[1]
S=importlib.util.spec_from_file_location('pipeline_cli',R/'studio/tools/pipeline.py'); P=importlib.util.module_from_spec(S);S.loader.exec_module(P)
class PipelineTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name).resolve();self.b=json.loads((R/P.BASELINE).read_text());p=self.b['prologue']
  for item in self.b['scripts']:
   data=f'synthetic test input: {item["name"]}'.encode();self.write(f'{self.b["expected_scripts_dir"]}/{item["name"]}',data);item['sha256']=hashlib.sha256(data).hexdigest()
  for a in p['renderer_assets']:self.write(a,b'fixture')
  self.write(p['narration_path'],b'fixture audio');p['expected_narration_sha256']=hashlib.sha256(b'fixture audio').hexdigest();self.write(p['mix_path'],b'fixture mastered mix')
  self.env=patch.object(P,'env_status',return_value={'modules':dict.fromkeys(('cv2','numpy','PIL','torch','whisper'),True),'executables':dict.fromkeys(('ffmpeg','ffprobe','opencode'),'fixture'),'python':'3.12'});self.env.start()
 def tearDown(self):self.env.stop();self.tmp.cleanup()
 def write(self,rel,data):
  p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return p
 def plan(self,kind='sample',run='sample-1',start=4080,n=20,chunk=486,workers=1,subs=True):return P.plan(self.root,self.b,kind,run,start,n,chunk,workers,subs)
 def test_baseline_inventory(self):
  b=json.loads((R/P.BASELINE).read_text());self.assertEqual(len(b['scripts']),65);self.assertEqual(len(b['prologue']['renderer_assets']),19);self.assertEqual(b['prologue']['frames'],4860)
 def test_inspection_matches(self):
  a=P.inspect(self.root,self.b);self.assertEqual(a['script_status_counts'],{'matches_uploaded_source':65});self.assertFalse(a['sample_blockers']);self.assertFalse(a['full_preview_blockers'])
 def test_sample_exact_bounds_no_mutation(self):
  x=self.plan();self.assertFalse(x['executed']);self.assertEqual(x['jobs'][0]['expected_frames'],20);self.assertIn('136.000000',x['jobs'][0]['render_argv']);self.assertIn('136.666667',x['jobs'][0]['render_argv']);self.assertFalse((self.root/x['new_run_directory']).exists())
 def test_full_contiguous_concat(self):
  x=self.plan('full');self.assertEqual(len(x['jobs']),10);self.assertEqual(sum(j['expected_frames'] for j in x['jobs']),4860);self.assertEqual(x['jobs'][-1]['end_frame_exclusive'],4860);self.assertTrue(all(a['end_frame_exclusive']==b['start_frame_inclusive'] for a,b in zip(x['jobs'],x['jobs'][1:])));self.assertEqual(x['concat_list_text'].count('file '),10);self.assertIn('-n',x['concat_argv']);self.assertIn('-n',x['mux_argv'])
 def test_partial_last_chunk(self):
  x=self.plan('full',chunk=1000);self.assertEqual(x['jobs'][-1]['expected_frames'],860)
 def test_changed_renderer_blocks(self):
  self.write('_work/scripts/render_video.py',b'changed');self.assertEqual(self.plan()['status'],'blocked')
 def test_missing_asset_blocks(self):
  (self.root/self.b['prologue']['renderer_assets'][0]).unlink();self.assertEqual(self.plan()['status'],'blocked')
 def test_narration_drift_blocks_full_not_visual_sample(self):
  self.write(self.b['prologue']['narration_path'],b'changed');self.assertEqual(self.plan('full')['status'],'blocked');self.assertEqual(self.plan()['status'],'dry_run')
 def test_existing_run_id_blocks(self):
  (self.root/'studio/pipeline/runs/sample-1').mkdir(parents=True);self.assertRaises(P.PipelineError,self.plan)
 def test_invalid_ranges(self):
  for args in ({'start':4860},{'start':4850,'n':20},{'n':121},{'n':0},{'workers':0},{'run':'../escape'}):
   with self.subTest(args=args),self.assertRaises(P.PipelineError):self.plan(**args)
 def test_clean_flag(self):self.assertIn('--no-subs',self.plan(subs=False)['jobs'][0]['render_argv'])
if __name__=='__main__':unittest.main()
