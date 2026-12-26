<?php
namespace App\Http\Controllers;
use App\Models\{VideoGeneration,VideoWorkflow};
use App\Services\VideoEngine;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\{Cache,Storage};
use Illuminate\Validation\Rule;
class VideoController extends Controller {
 private function admin(Request $r): void { abort_unless($r->user(),403); }
 public function index(Request $r) {
  return view('videos.index',['workflows'=>VideoWorkflow::all(),'videos'=>VideoGeneration::where('user_id',$r->user()->id)->latest()->paginate(12),'admin'=>true]);
 }
 public function store(Request $r, VideoEngine $engine) {
  $v=$r->validate(['workflow'=>'required|exists:video_workflows,id','prompt'=>'required|string|max:4000','negative'=>'nullable|string|max:2000','seconds'=>'required|integer|min:1|max:10','size'=>['required',Rule::in(['832x480','480x832','640x640'])],'seed'=>'nullable|integer|min:0|max:2147483647','image'=>'nullable|image|mimes:png,jpg,jpeg,webp|max:10240']);
  $wf=VideoWorkflow::findOrFail($v['workflow']);
  abort_if($v['seconds']>$wf->max_seconds,422,'Duration exceeds workflow limit.');
  if ($wf->mode==='i2v') { $r->validate(['image'=>'required|image|mimes:png,jpg,jpeg,webp|max:10240']); }
  [$width,$height]=array_map('intval',explode('x',$v['size']));
  $frames=(int)(round(($v['seconds']*$wf->fps-1)/4)*4+1);
  $seed=$v['seed'] ?? random_int(0,2147483647);
  $graph=$engine->graph($wf->graph,$wf->mapping,['prompt'=>$v['prompt'],'negative'=>$v['negative'] ?? '', 'frames'=>$frames,'width'=>$width,'height'=>$height,'seed'=>$seed,'fps'=>$wf->fps]);
  Cache::lock('video-control',15)->block(5,function() use($r,$v,$wf,$frames,$width,$height,$seed,$graph) {
   abort_if(VideoGeneration::whereIn('status',['pending','submitting','processing','saving','uncertain'])->exists(),409,'GPU busy. Wait for the current generation or ask admin to cancel it.');
   VideoGeneration::create(['user_id'=>$r->user()->id,'video_workflow_id'=>$wf->id,'prompt'=>$v['prompt'],'negative'=>$v['negative'] ?? '', 'seconds'=>$v['seconds'],'frames'=>$frames,'width'=>$width,'height'=>$height,'seed'=>$seed,'graph'=>$graph,'image_path'=>$r->hasFile('image')?$r->file('image')->store('video-inputs','local'):null]);
  });
  return back()->with('message','Video queued. Keep the video worker running.');
 }
 public function workflow(Request $r) {
  $this->admin($r);
  $v=$r->validate(['name'=>'required|string|max:100','mode'=>'required|in:i2v,t2v','fps'=>'required|integer|min:8|max:30','max_seconds'=>'required|integer|min:1|max:10','workflow'=>'required|file|max:2048','mapping'=>'required|json']);
  $graph=json_decode(file_get_contents($r->file('workflow')->path()),true);
  abort_unless(is_array($graph) && !isset($graph['nodes']) && count($graph)>0,422,'Export API format JSON, not normal workflow JSON.');
  foreach($graph as $node) { abort_unless(is_array($node) && isset($node['class_type'],$node['inputs']),422,'Invalid API graph.'); }
  $mapping=json_decode($v['mapping'],true);
  $required=['prompt','frames','width','height','seed'];
  if($v['mode']==='i2v') { $required[]='image'; }
  foreach($required as $key) { abort_unless(!empty($mapping[$key]) && is_array($mapping[$key]),422,'Mapping required: '.$key); }
  foreach($mapping as $targets) {
   abort_unless(is_array($targets),422,'Mapping values must be arrays.');
   foreach($targets as $target) {
    abort_unless(is_string($target) && preg_match('/^[0-9]+(?::[0-9]+)*:[A-Za-z0-9_.]+$/',$target),422,'Invalid mapping target.');
    $separator = strrpos($target, ':');
    $id = substr($target, 0, $separator);
    $input = substr($target, $separator + 1);
    abort_unless(isset($graph[$id]['inputs']) && array_key_exists($input,$graph[$id]['inputs']) && !is_array($graph[$id]['inputs'][$input]),422,'Target must point to an existing scalar input.');
   }
  }
  VideoWorkflow::create(['name'=>$v['name'],'mode'=>$v['mode'],'graph'=>$graph,'mapping'=>$mapping,'fps'=>$v['fps'],'max_seconds'=>$v['max_seconds']]);
  return back()->with('message','Workflow imported. Ensure its models are installed on this Pod.');
 }
 public function status(Request $r, VideoGeneration $video, VideoEngine $engine) {
  abort_unless($video->user_id===$r->user()->id,403);
  $progress=null;
  if($video->status==='processing' && $video->prompt_id) {
   try { $progress=$engine->client()->get('/progress',['id'=>$video->prompt_id])->throw()->json(); } catch(\Throwable $e) { $progress=['message'=>'GPU connection unavailable; worker will retry.']; }
  }
  return response()->json(['status'=>$video->status,'progress'=>$progress,'error'=>$video->error]);
 }
 public function file(Request $r, VideoGeneration $video) {
  abort_unless($video->user_id===$r->user()->id,403);
  abort_unless($video->video_path && Storage::disk('local')->exists($video->video_path),404);
  return $r->boolean('preview') ? response()->file(Storage::disk('local')->path($video->video_path),['Content-Type'=>'video/mp4']) : Storage::disk('local')->download($video->video_path,'video-'.$video->id.'.mp4');
 }
 public function pod(Request $r, VideoEngine $engine) {
  $this->admin($r);
  if($r->isMethod('get')) { return response()->json($engine->pod()); }
  $v=$r->validate(['action'=>'required|in:start,stop']);
  return Cache::lock('video-control',60)->block(5,function() use($v,$engine) {
   abort_if($v['action']==='stop' && VideoGeneration::whereIn('status',['pending','submitting','processing','saving','uncertain'])->exists(),409,'Cancel/finish the active job before stopping.');
   $engine->pod($v['action']);
   return back()->with('message','Pod '.$v['action'].' requested. Start incurs compute charges; wait until ComfyUI is ready.');
  });
 }
 public function cancel(Request $r, VideoGeneration $video, VideoEngine $engine) {
  $this->admin($r);
  abort_unless($video->user_id === $r->user()->id, 403);
  return Cache::lock('video-control',60)->block(5,function() use($video,$engine) {
   $video->refresh();
   if(in_array($video->status,['processing','uncertain','submitting','saving'])) {
    $engine->client()->post('/queue',['delete'=>[$video->prompt_id]])->throw();
    $engine->client()->post('/interrupt',[])->throw();
   }
   $video->update(['status'=>'cancelled']);
   return back()->with('message','Cancellation requested. Wait for GPU activity to settle before starting another job.');
  });
 }
}
