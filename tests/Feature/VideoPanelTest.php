<?php
use App\Models\{User,VideoGeneration,VideoWorkflow};
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\{Http,Storage};
uses(RefreshDatabase::class);
beforeEach(function () {
 $this->withoutVite();
 config(['video.admin_email'=>'admin@example.com','video.allowed_emails'=>['admin@example.com','user@example.com'],'video.bridge_url'=>'https://gpu.test','video.bridge_token'=>'secret','video.runpod_key'=>'key','video.pod_id'=>'pod']);
 Http::preventStrayRequests();
});
it('requires login',function(){ $this->get('/videos')->assertRedirect('/login'); });
it('opens the dashboard for any logged in user without email allow-list',function(){
 $this->withoutVite();
 $this->actingAs(User::factory()->create(['email'=>'ordinary@example.com']))->get('/dashboard')->assertOk()->assertSee('AI Video Studio')->assertSee('Start GPU');
});
it('keeps dashboard behind login',function(){ $this->get('/dashboard')->assertRedirect('/login'); });
it('maps multiple seed inputs without changing graph links',function(){
 $graph=['1'=>['inputs'=>['noise_seed'=>0,'model'=>['4',0]]],'2'=>['inputs'=>['noise_seed'=>0]]];
 $out=app(\App\Services\VideoEngine::class)->graph($graph,['seed'=>['1:noise_seed','2:noise_seed']],['seed'=>42]);
 expect($out['1']['inputs']['noise_seed'])->toBe(42)->and($out['2']['inputs']['noise_seed'])->toBe(42)->and($out['1']['inputs']['model'])->toBe(['4',0]);
});
it('blocks other users video downloads',function(){
 $owner=User::factory()->create();
 $wf=VideoWorkflow::create(['name'=>'Test','mode'=>'t2v','graph'=>[],'mapping'=>[]]);
 $v=VideoGeneration::create(['user_id'=>$owner->id,'video_workflow_id'=>$wf->id,'prompt'=>'Scene','seconds'=>3,'frames'=>49,'width'=>832,'height'=>480,'seed'=>1,'graph'=>[]]);
 $this->actingAs(User::factory()->create(['email'=>'user@example.com']))->get('/videos/'.$v->id.'/file')->assertForbidden();
});
it('refuses GPU stop during generation',function(){
 $owner=User::factory()->create(['email'=>'admin@example.com']);
 $wf=VideoWorkflow::create(['name'=>'Test','mode'=>'t2v','graph'=>[],'mapping'=>[]]);
 VideoGeneration::create(['user_id'=>$owner->id,'video_workflow_id'=>$wf->id,'prompt'=>'Scene','seconds'=>3,'frames'=>49,'width'=>832,'height'=>480,'seed'=>1,'graph'=>[]]);
 $this->actingAs($owner)->post('/videos/pod',['action'=>'stop'])->assertStatus(409);
 Http::assertNothingSent();
});

it('queues a mapped text workflow and refuses a second GPU job', function () {
    $user = User::factory()->create(['email' => 'user@example.com']);
    $graph = ['1' => ['class_type' => 'TestNode', 'inputs' => ['text' => '', 'length' => 1, 'width' => 1, 'height' => 1, 'seed' => 0]]];
    $wf = VideoWorkflow::create(['name' => 'Text test', 'mode' => 't2v', 'graph' => $graph, 'mapping' => ['prompt' => ['1:text'], 'frames' => ['1:length'], 'width' => ['1:width'], 'height' => ['1:height'], 'seed' => ['1:seed']], 'fps' => 16, 'max_seconds' => 5]);
    $payload = ['workflow' => $wf->id, 'prompt' => 'A sunset over hills', 'seconds' => 3, 'size' => '832x480', 'seed' => 42];
    $this->actingAs($user)->post('/videos', $payload)->assertRedirect();
    $video = VideoGeneration::firstOrFail();
    expect($video->graph['1']['inputs']['length'])->toBe(49)
        ->and($video->graph['1']['inputs']['text'])->toBe('A sunset over hills');
    $this->post('/videos', $payload)->assertStatus(409);
    expect(VideoGeneration::count())->toBe(1);
    Http::assertNothingSent();
});


