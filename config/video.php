<?php
return [
 'bridge_url' => env('VIDEO_BRIDGE_URL', ''),
 'bridge_token' => env('VIDEO_BRIDGE_TOKEN', ''),
 'runpod_key' => env('RUNPOD_API_KEY', ''),
 'pod_id' => env('RUNPOD_POD_ID', ''),
 'auto_stop' => (bool) env('VIDEO_AUTO_STOP', false),
];
