<?php
return [
    'bridge_url' => env('GROYA_BRIDGE_URL', 'http://127.0.0.1:8780'),
    'bridge_token' => env('GROYA_BRIDGE_TOKEN'),
    // Pilot only. IDs must map to users authorized for Groya beta.
    'beta_user_ids' => array_values(array_filter(array_map('trim', explode(',', (string) env('GROYA_VIDEO_BETA_USER_IDS', ''))), 'strlen')),
];
