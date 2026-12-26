<?php
namespace App\Services;
use Illuminate\Support\Facades\Http;
use Illuminate\Http\Client\PendingRequest;
use RuntimeException;
class VideoEngine {
 public function client(): PendingRequest {
  if (!config('video.bridge_url') || !config('video.bridge_token')) { throw new RuntimeException('Configure VIDEO_BRIDGE_URL and VIDEO_BRIDGE_TOKEN first.'); }
  return Http::baseUrl(rtrim(config('video.bridge_url'),'/'))->withToken(config('video.bridge_token'))->connectTimeout(10)->timeout(45);
 }
 public function pod(string $action = ''): array {
  if (!config('video.runpod_key') || !config('video.pod_id')) { throw new RuntimeException('Configure Runpod key and Pod ID first.'); }
  $url = 'https://api.runpod.io/v2/pods/'.rawurlencode(config('video.pod_id'));
  $http = Http::withToken(config('video.runpod_key'))->connectTimeout(10)->timeout(30);
  return ($action ? $http->post($url.'/action',['action'=>$action]) : $http->get($url))->throw()->json() ?? [];
 }
 public function graph(array $graph, array $mapping, array $values): array {
  foreach ($values as $key=>$value) {
   foreach (($mapping[$key] ?? []) as $target) {
    $separator = strrpos($target, ':');
    if ($separator === false) { throw new RuntimeException('Invalid mapping target.'); }
    $node = substr($target, 0, $separator);
    $input = substr($target, $separator + 1);
    if (!isset($graph[$node]['inputs']) || !array_key_exists($input,$graph[$node]['inputs'])) { throw new RuntimeException('Invalid workflow mapping: '.$target); }
    $graph[$node]['inputs'][$input] = $value;
   }
  }
  return $graph;
 }
}
