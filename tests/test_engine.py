"""Actual FFmpeg smoke test with original synthetic shapes/audio, never user media.
Synthetic review records are test-only and do not confer any real approvals.
"""
import importlib.util, datetime as dt, json, math, pathlib, shutil, struct, subprocess, tempfile, unittest, wave
R=pathlib.Path(__file__).resolve().parents[1];spec=importlib.util.spec_from_file_location('engine_cli',R/'studio/tools/engine.py');E=importlib.util.module_from_spec(spec);spec.loader.exec_module(E)
try:from PIL import Image,ImageDraw;HAS_PIL=True
except ImportError:HAS_PIL=False
@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe') and HAS_PIL,'ffmpeg/ffprobe and Pillow required for real media smoke test')
class EngineTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name).resolve();self.ep='s01-a01-e01';self.video={'width':320,'height':180,'fps':30,'preset':'ultrafast','crf':20};self.make_wav('narr.wav',1.8,440);self.make_wav('music.wav',.4,160)
  im=Image.new('RGB',(640,360),'#203467');ImageDraw.Draw(im).ellipse((100,45,220,160),fill='#dfb761');im.save(self.root/'a.png');ov=Image.new('RGBA',(100,100),(0,0,0,0));ImageDraw.Draw(ov).ellipse((10,10,90,90),fill=(230,120,240,180));ov.save(self.root/'ov.png')
  self.ff(['-f','lavfi','-i','testsrc2=size=320x180:rate=30:duration=1','-c:v','libx264','-pix_fmt','yuv420p','clip.mp4'])
  self.ff(['-f','lavfi','-i','color=c=darkblue:size=320x180:rate=30:duration=2','-f','lavfi','-i','sine=frequency=300:sample_rate=48000:duration=2','-c:v','libx264','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-ac','2','legacy_prologue.mp4'])
  self.write('refs/full-rules.md','Synthetic test rulebook');self.write('refs/source.txt','Synthetic source input only');self.write('claims.csv','synthetic fixture');self.write('script.md','synthetic fixture')
  self.j('studio/config/project.json',{'canon_cutoff':'7.1'});self.j('studio/config/sources.json',{'canon_rules':{'path':'refs/full-rules.md','status':'reviewed','review_reference':'fixture only'},'lore_archive':{'path':'refs/source.txt','status':'reviewed','review_reference':'fixture only'}})
  self.gates={g:{'status':'approved','revision':1,'owner_reference':'fixture','artifact_reference':'fixture','recorded_at':'fixture'} for g in ('research','script','assets','preview','render','qc','publish_youtube','publish_social')}
  self.studio={'id':self.ep,'revision':1,'chapters':[{'id':'p00','title':'Protected legacy fixture'},{'id':'p01','title':'Synthetic chapter'}],'gates':self.gates,'artifacts':{'claim_ledger':'claims.csv','production_script':'script.md'},'youtube':{}};self.epfile=self.j(f'studio/episodes/{self.ep}.json',self.studio)
  a=lambda name,k:dict(path=name,kind=k,source='synthetic test fixture',rights_status='approved')
  self.chapter={'schema_version':1,'kind':'chapter','episode_id':self.ep,'chapter_id':'p01','title':'Synthetic chapter','revision':1,'canon_cutoff':'7.1','editorial_review':{'script_reference':'fixture','timeline_reference':'fixture','asset_reference':'fixture'},'video':self.video,'duration_frames':60,'tail_frames':6,'assets':{'plate':a('a.png','image'),'voice':a('narr.wav','audio'),'music':a('music.wav','audio'),'ov':a('ov.png','image'),'clip':a('clip.mp4','video')},'narration':{'asset_id':'voice'},'scenes':[{'id':'sc1','kind':'image','asset_id':'plate','start_frame':0,'end_frame':24,'motion':{'zoom_start':1,'zoom_end':1.1},'overlays':[{'asset_id':'ov','x':.5,'y':.2,'width':.22,'opacity':.6,'start_frame':4,'end_frame':22}]},{'id':'sc2','kind':'video','asset_id':'clip','start_frame':21,'end_frame':42,'source_start_seconds':.1},{'id':'sc3','kind':'card','text':'Synthetic title card','start_frame':42,'end_frame':60}],'audio_tracks':[{'asset_id':'music','start_frame':0,'end_frame':60,'gain_db':-18,'loop':True}],'captions':[{'start_frame':1,'end_frame':27,'text':'Synthetic first caption.'},{'start_frame':30,'end_frame':52,'text':'Synthetic second caption.'}],'burn_captions':True}
 def tearDown(self):self.tmp.cleanup()
 def ff(self,args):subprocess.run(['ffmpeg','-n','-v','error','-threads','1']+args,cwd=self.root,capture_output=True,check=True)
 def write(self,rel,s):p=self.root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s,encoding='utf-8');return p
 def j(self,rel,obj):return self.write(rel,json.dumps(obj,indent=2))
 def make_wav(self,rel,length,fq):
  with wave.open(str(self.root/rel),'wb') as w:
   w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(b''.join(struct.pack('<h',round(4000*math.sin(2*math.pi*fq*i/24000))) for i in range(round(24000*length))))
 def ctx(self,m=None,name='chapter.json'):
  p=self.j(name,m or self.chapter);return p,E.validate(self.root,p)
 def approval(self,ctx,scope='final',name='approval.json'):
  return self.j(name,{'approved':True,'fingerprint':ctx['fingerprint'],'kind':ctx['manifest']['kind'],'scope':scope,'owner_reference':'test fixture only','recorded_at':'test fixture only'})
 def test_end_to_end_and_prologue_preservation(self):
  legacy=self.root/'legacy_prologue.mp4';before=E.hash_file(legacy);narr=E.hash_file(self.root/'narr.wav');p,c=self.ctx();self.assertEqual(c['report']['final_gate_blockers'],[]);self.assertEqual(c['report']['dissolve_count'],1);ap=self.approval(c);self.assertFalse((self.root/'studio/engine/runs').exists())
  result=E.execute(self.root,p,c,ap,'chapter01',2);r=result['result'];self.assertEqual(r['master']['frames'],60);self.assertEqual(r['captioned']['frames'],60);self.assertEqual(r['master']['audio_codec'],'aac');self.assertEqual(E.hash_file(self.root/'narr.wav'),narr)
  chapter_run=result['run_directory'];assembly={'schema_version':1,'kind':'episode','episode_id':self.ep,'title':'Synthetic episode','revision':1,'canon_cutoff':'7.1','video':self.video,'parts':[{'chapter_id':'p00','path':'legacy_prologue.mp4','owner_review_reference':'test only','expected_sha256':before},{'chapter_id':'p01','path':chapter_run+'/master.mp4','caption_path':chapter_run+'/captions.srt','owner_review_reference':'test only'}]}
  p,c=self.ctx(assembly,'episode.json');ap=self.approval(c,name='episode_approval.json');ar=E.execute(self.root,p,c,ap,'episode01',1);self.assertEqual(ar['result']['master']['frames'],120);self.assertEqual(ar['result']['chapter_offsets'][1]['start_frame'],60);self.assertEqual(ar['result']['caption_coverage'],'partial');self.assertEqual(E.hash_file(legacy),before)
  vertical={'schema_version':1,'kind':'vertical','episode_id':self.ep,'chapter_id':'p01','title':'Synthetic promotion','revision':1,'video':{'width':180,'height':320,'fps':30,'preset':'ultrafast','crf':20},'source_path':ar['run_directory']+'/episode_master.mp4','owner_review_reference':'test only','source_kind':'episode_master','assembly_report_path':ar['run_directory']+'/report.json','start_seconds':2,'duration_frames':30,'framing':'crop','captions':[{'start_frame':1,'end_frame':24,'text':'Synthetic caption.'}],'burn_captions':True}
  with self.assertRaisesRegex(E.EngineError,'YouTube'):self.ctx(vertical,'vertical.json')
  self.studio['youtube']={'publication_url':'https://youtu.be/synthetic-only','published_at':'fixture','verification_reference':'test only (not a live URL)'};self.epfile.write_text(json.dumps(self.studio));p,c=self.ctx(vertical,'vertical.json');ap=self.approval(c,'promotion','vertical_approval.json');vr=E.execute(self.root,p,c,ap,'vertical01',1)['result']['master'];self.assertEqual((vr['width'],vr['height'],vr['frames']),(180,320,30));self.assertEqual(E.hash_file(legacy),before)
  with self.assertRaisesRegex(E.EngineError,'already exists'):E.execute(self.root,p,c,ap,'vertical01',1)
 def test_protected_prologue_and_partial_episode(self):
  self.chapter['chapter_id']='p00'
  with self.assertRaisesRegex(E.EngineError,'protected'):self.ctx()
  ass={'schema_version':1,'kind':'episode','episode_id':self.ep,'title':'partial','revision':1,'canon_cutoff':'7.1','video':self.video,'parts':[{'chapter_id':'p00','path':'legacy_prologue.mp4','owner_review_reference':'test'}]}
  with self.assertRaisesRegex(E.EngineError,'all Studio'):self.ctx(ass)
 def test_invalid_gaps_and_overlong_narration(self):
  self.chapter['scenes'][1]['start_frame']=25
  with self.assertRaisesRegex(E.EngineError,'Scene gap'):self.ctx()
  self.chapter['scenes'][1]['start_frame']=21;self.chapter['duration_frames']=50
  with self.assertRaisesRegex(E.EngineError,'narration mismatch'):self.ctx()
 def test_approval_stale_and_source_gate(self):
  p,c=self.ctx();ap=self.approval(c);self.chapter['title']='Revised'
  p,changed=self.ctx()
  with self.assertRaisesRegex(E.EngineError,'stale'):E.execute(self.root,p,changed,ap,'blocked',1)
  self.j('studio/config/sources.json',{'canon_rules':{'status':'missing'},'lore_archive':{'status':'missing'}});p,c=self.ctx();self.assertTrue(c['report']['final_gate_blockers']);a=self.approval(c)
  with self.assertRaisesRegex(E.EngineError,'editorial prerequisites'):E.execute(self.root,p,c,a,'blocked',1)
 def test_nonintegral_scene_boundaries(self):
  self.chapter['burn_captions']=False;self.chapter['scenes'][0]['end_frame']=17;self.chapter['scenes'][0]['overlays'][0]['end_frame']=17;self.chapter['scenes'][1]['start_frame']=17;self.chapter['scenes'][1]['end_frame']=43;self.chapter['scenes'][2]['start_frame']=43;self.chapter['scenes'][1]['source_start_seconds']=0
  p,c=self.ctx();a=self.approval(c,'preview');check=E.execute(self.root,p,c,a,'cuts',1)['result']['master'];self.assertEqual(check['frames'],60)
 def test_1080p_actual_scene_sample(self):
  self.chapter['video']={'width':1920,'height':1080,'fps':30,'preset':'ultrafast','crf':22}
  p,c=self.ctx();base=c['fingerprint'];E.with_sample(c,'sc1',6);self.assertNotEqual(c['fingerprint'],base);a=self.approval(c,'preview');vr=E.execute(self.root,p,c,a,'sample1080',1)['result']['sample'];self.assertEqual((vr['width'],vr['height'],vr['frames']),(1920,1080,6));self.assertIsNone(vr['audio_codec'])
 def prepare_preview_grant(self):
  # Test-only owner authorization fixture; never an actual permission claim.
  self.chapter['scenes'][1]['end_frame']=60
  self.chapter['scenes'][1]['source_start_seconds']=0
  self.chapter['scenes'][1]['start_frame']=30
  self.chapter['scenes'][0]['end_frame']=33
  self.chapter['scenes'][0]['overlays'][0]['end_frame']=22
  # One 30-frame video from start_frame=30; no placeholder cards.
  self.chapter['scenes']=self.chapter['scenes'][:2]
  self.chapter['audio_tracks']=[]
  self.chapter['assets'].pop('music')
  self.chapter['assets']['plate']['rights_status']='review_needed'
  self.write('approved-narration.txt','Synthetic first caption. Synthetic second caption.')
  now=dt.datetime.now(dt.timezone.utc)
  g={'schema_version':1,'grant_type':'chapter_preview_v1','approved':True,'kind':'chapter','scope':'preview',
     'episode_id':self.ep,'chapter_id':'p01','owner_reference':'synthetic owner fixture only',
     'recorded_at':(now-dt.timedelta(minutes=1)).isoformat(),'expires_at':(now+dt.timedelta(days=1)).isoformat(),
     'canon_cutoff':'7.1','duration_frames':60,'tail_frames':6,'narration_start_frame':0,'narration_gain_db':0,
     'video':self.video,'max_workers':1,'allow_samples':False,'authentic_visuals_only':True,'narration_only':True,
     'script_path':'approved-narration.txt','script_sha256':E.hash_file(self.root/'approved-narration.txt'),
     'narration_sha256':E.hash_file(self.root/'narr.wav'),'assets':[]}
  for aid,a in self.chapter['assets'].items():
   if aid=='voice':continue
   g['assets'].append({'sha256':E.hash_file(self.root/a['path']),'kind':a['kind'],'scope':'private_preview',
      'review_status':'eligible','source':'synthetic test data','rights_basis':'synthetic test only',
      'review_reference':'fixture only','authentic_game_material':True,'crop_allowed':True})
  gp=self.j(f'studio/engine/specs/{self.ep}/p01-owner-preview-grant.local.json',g)
  return gp,g
 def test_standing_preview_grant_render_and_replan(self):
  gp,g=self.prepare_preview_grant();p,c=self.ctx();first=c['fingerprint']
  before=E.hash_file(gp);voice=E.hash_file(self.root/'narr.wav')
  run=E.execute(self.root,p,c,gp,'grant_preview',1)
  self.assertEqual(run['scope'],'preview');self.assertEqual(run['result']['master']['frames'],60)
  rd=self.root/run['run_directory'];self.assertEqual((rd/'grant.snapshot.json').read_bytes(),gp.read_bytes())
  self.assertEqual(json.loads((rd/'approval.snapshot.json').read_text())['fingerprint'],first)
  self.assertEqual(E.hash_file(gp),before);self.assertEqual(E.hash_file(self.root/'narr.wav'),voice)
  self.chapter['revision']=2;self.chapter['scenes'][0]['motion']['zoom_end']=1.2
  self.studio['revision']=2;self.epfile.write_text(json.dumps(self.studio))
  p,c=self.ctx();self.assertNotEqual(c['fingerprint'],first)
  self.assertEqual(E.approval_check(self.root,c,gp)['fingerprint'],c['fingerprint'])
  final=self.approval(c,'final','final.json')
  with self.assertRaisesRegex(E.EngineError,'rights block'):E.approval_check(self.root,c,final)
 def test_standing_preview_grant_rejects_scope_drift(self):
  gp,g=self.prepare_preview_grant();p,c=self.ctx()
  with self.assertRaisesRegex(E.EngineError,'worker limit'):E.approval_check(self.root,c,gp,2)
  E.with_sample(c,'sc1',6)
  with self.assertRaisesRegex(E.EngineError,'separate samples'):E.approval_check(self.root,c,gp)
  p,c=self.ctx()
  wrong=self.j('untrusted-grant.json',g)
  with self.assertRaisesRegex(E.EngineError,'designated'):E.approval_check(self.root,c,wrong)
  self.chapter['captions'][0]['text']='Altered words.';p,c=self.ctx()
  with self.assertRaisesRegex(E.EngineError,'Caption wording'):E.approval_check(self.root,c,gp)
  self.chapter['captions'][0]['text']='Synthetic first caption.';self.chapter['assets']['plate']['scope']='reference_only';p,c=self.ctx()
  with self.assertRaisesRegex(E.EngineError,'Reference-only'):E.approval_check(self.root,c,gp)
  self.chapter['assets']['plate'].pop('scope');self.chapter['assets']['plate']['reconstruction']=True;p,c=self.ctx()
  with self.assertRaisesRegex(E.EngineError,'reconstruction'):E.approval_check(self.root,c,gp)
  self.chapter['assets']['plate']['reconstruction']=False;p,c=self.ctx()
  self.write('approved-narration.txt','Changed approved script.')
  with self.assertRaisesRegex(E.EngineError,'script SHA'):E.approval_check(self.root,c,gp)
  self.write('approved-narration.txt','Synthetic first caption. Synthetic second caption.')
  g['approved']=False;gp.write_text(json.dumps(g))
  with self.assertRaisesRegex(E.EngineError,'inactive'):E.approval_check(self.root,c,gp)
  g['approved']=True;g['assets'][0]['review_status']='pending';gp.write_text(json.dumps(g))
  with self.assertRaisesRegex(E.EngineError,'eligible'):E.approval_check(self.root,c,gp)
  g['assets'][0]['review_status']='eligible';g['assets'].pop(0);gp.write_text(json.dumps(g))
  with self.assertRaisesRegex(E.EngineError,'allowlist'):E.approval_check(self.root,c,gp)
  g['expires_at']=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(seconds=1)).isoformat();gp.write_text(json.dumps(g))
  with self.assertRaisesRegex(E.EngineError,'expired'):E.approval_check(self.root,c,gp)
if __name__=='__main__':unittest.main()
