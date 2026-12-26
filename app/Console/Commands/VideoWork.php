<?php
namespace App\Console\Commands;
use App\Models\{VideoGeneration,VideoWorkflow};
use App\Services\VideoEngine;
use Illuminate\Console\Command;
use Illuminate\Support\Facades\{Cache,Storage};
use Illuminate\Support\Str;
class VideoWork extends Command {
 protected $signature='video:work {--once}';
 protected $description='Submit and reconcile video jobs; one GPU job at a time';
 public function handle(VideoEngine $engine): int {
  do {
   $lock=Cache::lock('video-worker',180);
   if($lock->get()) {
    try { $this->tick($engine); } catch(\Throwable $e) { report($e); $this->error('GPU unavailable or job needs attention. See application logs.'); } finally { $lock->release(); }
   }
   if(!$this->option('once')) { sleep(3); }
  } while(!$this->option('once'));
  return self::SUCCESS;
 }
 private function tick(VideoEngine $engine): void {
  $video=VideoGeneration::whereIn('status',['pending','processing','saving'])->oldest()->first();
  if(!$video) { return; }
  if($video->status==='pending') {
   // Reachability must succeed before changing state. No automatic POST retries.
   $engine->client()->get('/queue')->throw();
   Cache::lock('video-control',60)->block(5,function() use($video,$engine) {
    $video->refresh(); if($video->status!=='pending') { return; }
    $video->update(['status'=>'submitting']);
    try {
     $graph=$video->graph;
     if($video->image_path) {
      $response=$engine->client()->attach('image',Storage::disk('local')->get($video->image_path),Str::uuid().'.'.pathinfo($video->image_path,PATHINFO_EXTENSION))->post('/upload/image',['type'=>'input','overwrite'=>'false'])->throw()->json();
      $image=($response['subfolder']??'') ? $response['subfolder'].'/'.$response['name'] : $response['name'];
      $wf=VideoWorkflow::findOrFail($video->video_workflow_id);
      $graph=$engine->graph($graph,$wf->mapping,['image'=>$image]);
     }
     $result=$engine->client()->post('/prompt',['prompt'=>$graph,'client_id'=>'rvg-panel'])->throw()->json();
     if(empty($result['prompt_id'])) { throw new \RuntimeException('No prompt ID returned.'); }
     $video->update(['prompt_id'=>$result['prompt_id'],'status'=>'processing']);
    } catch(\Throwable $e) {
     $video->update(['status'=>'uncertain','error'=>'Submission could not be confirmed. Admin: inspect ComfyUI queue, cancel this job, then retry.']);
     throw $e;
    }
   });
   return;
  }
  $history=$engine->client()->get('/history/'.rawurlencode($video->prompt_id))->throw()->json();
  $entry=$history[$video->prompt_id]??null;
  if(!$entry) { return; }
  if(($entry['status']['status_str']??'')==='error') { $video->update(['status'=>'failed','error'=>'ComfyUI execution failed. Check Pod logs for model, node or VRAM errors.']); return; }
  if(!($entry['status']['completed']??false)) { return; }
  $output=null;
  foreach(($entry['outputs']??[]) as $node) {
   foreach(['videos','gifs','images'] as $kind) {
    foreach(($node[$kind]??[]) as $item) {
     if(strtolower(pathinfo($item['filename']??'',PATHINFO_EXTENSION))==='mp4' && ($item['type']??'output')==='output') { $output=$item; break 3; }
    }
   }
  }
  if(!$output) { $video->update(['status'=>'failed','error'=>'Workflow completed without MP4 output. Add SaveVideo or VideoCombine MP4 output.']); return; }
  Cache::lock('video-control',120)->block(5,function() use($video,$engine,$output) {
   $video->refresh(); if(!in_array($video->status,['processing','saving'])) { return; }
   $video->update(['status'=>'saving']);
   $path='videos/'.$video->id.'.mp4'; $disk=Storage::disk('local'); $disk->makeDirectory('videos');
   $temp=$disk->path($path.'.part');
   try { $engine->client()->timeout(90)->withOptions(['sink'=>$temp])->get('/view',array_intersect_key($output,array_flip(['filename','subfolder','type'])))->throw();
    if(!is_file($temp) || filesize($temp)===0) { throw new \RuntimeException('Empty output file.'); }
    rename($temp,$disk->path($path)); $video->update(['status'=>'completed','video_path'=>$path,'error'=>null]);
   } finally { if(is_file($temp)) { unlink($temp); } }
   if(config('video.auto_stop') && !VideoGeneration::whereIn('status',['pending','processing','saving','submitting','uncertain'])->exists()) { $engine->pod('stop'); }
  });
 }
}
