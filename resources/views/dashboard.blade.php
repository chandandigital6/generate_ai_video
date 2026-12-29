<!doctype html>
<html lang="{{ str_replace('_', '-', app()->getLocale()) }}">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="csrf-token" content="{{ csrf_token() }}">
    <meta name="groya-api" content="{{ url('/api/groya') }}">
    <title>Groya Studio — Video creation</title>
    <link rel="stylesheet" href="{{ asset('groya-studio.css') }}">
</head>
<body>
<div class="studio-shell" id="studio" data-user="{{ auth()->id() }}" data-entitled="{{ auth()->user()->can('use-groya-video-beta') ? 'yes' : 'no' }}">
    <aside class="studio-nav">
        <a class="brand" href="{{ route('dashboard') }}"><span class="brand-symbol">✦</span><span>groya<span class="brand-dot">.</span><small>VIDEO STUDIO</small></span></a>
        <button class="new-video" type="button" id="newVideo">＋ New video</button>
        <div class="nav-caption">Workspace</div>
        <a href="#create" class="nav-link active" data-view="create">Create video</a>
        <a href="#history" class="nav-link" data-view="history">My videos</a>
        <a href="#templates" class="nav-link" data-view="templates">Templates</a>
        <a href="#features" class="nav-link" data-view="features">Studio features</a>
        <div class="nav-bottom">
            <a class="nav-link" href="{{ route('profile.edit') }}">Account settings</a>
            <form action="{{ route('logout') }}" method="post">@csrf <button class="nav-link logout" type="submit">Sign out</button></form>
            <small>A Product of<br><strong>Real Victory Groups</strong></small>
        </div>
    </aside>
    <div class="workspace">
        <header class="studio-top">
            <div class="top-brand">Groya <span>/</span> <strong id="viewTitle">Create video</strong></div>
            <div class="top-actions"><span id="connection" class="connection">Checking service…</span><a class="account" href="{{ route('profile.edit') }}" title="Account settings">{{ auth()->user()->initials() }}</a></div>
        </header>
        <main class="studio-body">
            <section id="view-create" class="view active">
                <div class="intro">
                    <div><span class="eyebrow">AI video creator</span><h1>Bring your ideas to life.</h1><p>Turn a description or a product photo into an editable, three-scene video.</p></div>
                    <span class="engine-tag">V22-A beta</span>
                </div>
                @cannot('use-groya-video-beta')
                    <div class="notice">Your account is not yet enabled for the internal video beta. You can explore the studio and prepare a draft.</div>
                @endcannot
                <div class="layout-grid">
                    <div class="creative">
                        <div class="mode-switch" aria-label="Generation mode">
                            <button type="button" class="mode selected" data-mode="text" aria-pressed="true"><span class="mode-icon">▤</span><span><strong>Text to video</strong><small>Start with a description</small></span><span class="check">✓</span></button>
                            <button type="button" class="mode" data-mode="image" aria-pressed="false"><span class="mode-icon">▧</span><span><strong>Image to video</strong><small>Animate a product photo</small></span><span class="check">✓</span></button>
                        </div>
                        <section class="panel compose">
                            <div class="assistant"><span class="assistant-icon">✦</span><div><h2>Creative assistant</h2><p>Prepare a scene outline before generating.</p></div></div>
                            <label for="idea">Describe your video</label>
                            <textarea id="idea" maxlength="750" rows="4" placeholder="A premium jewellery advertisement with soft daylight, gold details and elegant camera movement…"></textarea>
                            <div class="composer-controls"><button id="attachPhoto" type="button" class="secondary">＋ Add photo</button><button id="outline" type="button" class="primary">Prepare scenes →</button></div>
                            <small id="outlineNote">An editable, rule-based draft. No AI script charge.</small>
                            <div id="imageBox" class="upload" hidden><label for="imageFile">Reference image</label><small>Static JPG or PNG, up to 2 MB</small><input type="file" id="imageFile" accept="image/jpeg,image/png"><img id="imagePreview" hidden alt="Your reference photo"><button id="removeImage" type="button" class="secondary" hidden>Remove photo</button></div>
                            <div class="section-head"><h2>Scene plan</h2><span class="pill">3 × 5 seconds</span></div>
                            @foreach(['Opening' => '0–5 sec', 'Product focus' => '5–10 sec', 'Closing' => '10–15 sec'] as $label => $time)
                                <div class="scene"><span class="scene-number">{{ $loop->iteration }}</span><div><div class="scene-label"><label for="scene{{ $loop->index }}">{{ $label }}</label><small>{{ $time }}</small></div><textarea id="scene{{ $loop->index }}" maxlength="1400" rows="3" placeholder="Describe this shot…"></textarea></div></div>
                            @endforeach
                        </section>
                        <div class="section-head"><h2>Start with a template</h2><a class="text-link" href="#templates" data-view="templates">View all</a></div>
                        <div class="template-grid">
                            <button type="button" class="template" data-template="jewellery"><span class="template-icon gold">◇</span><strong>Luxury jewellery</strong><small>Elegant product shots</small></button>
                            <button type="button" class="template" data-template="product"><span class="template-icon green">□</span><strong>Product launch</strong><small>Studio campaign</small></button>
                            <button type="button" class="template" data-template="festival"><span class="template-icon ochre">✳</span><strong>Festival promo</strong><small>Warm festive lighting</small></button>
                        </div>
                    </div>
                    <aside class="inspector">
                        <section class="panel settings">
                            <h2>Video settings</h2>
                            <div class="settings-grid"><div><label>Duration</label><div class="fixed-setting">15 seconds</div></div><div><label>Aspect ratio</label><div class="fixed-setting">9:16 · Vertical</div></div><div><label>Export</label><div class="fixed-setting">720p HD</div></div><div><label>Format</label><div class="fixed-setting">MP4 · 24 FPS</div></div></div>
                            <small>Native generation: 384 × 672, 16 FPS. Exported to 720 × 1280, 24 FPS.</small>
                            <div class="upload"><label for="voiceFile">Voice-over</label><small>Upload your approved 15-second OGG narration (max 500 KB).</small><input id="voiceFile" type="file" accept="audio/ogg,.ogg"><audio id="audioPreview" controls hidden></audio><button type="button" id="removeVoice" class="secondary" hidden>Remove audio</button></div>
                            <button type="button" id="validate" class="secondary full" disabled>Validate inputs</button>
                            <button type="button" id="generate" class="primary full" disabled>✦ Generate video</button>
                            <p class="fine-print">One confirmed paid request. No automatic render retry. Live generation requires an enabled beta account and verified endpoint.</p>
                            <div id="statusMessage" class="message" role="status" aria-live="polite" hidden></div>
                            <button type="button" id="recover" class="secondary full" hidden>Recover previous request</button>
                        </section>
                        <section class="panel preview">
                            <div class="section-head"><h2>Video preview</h2><span id="resultTag" class="pill">No render yet</span></div>
                            <div class="player"><div id="emptyPreview"><span>▷</span><p>Your video will appear here.</p></div><video id="video" controls playsinline preload="metadata" hidden></video></div>
                            <a id="download" class="secondary full" hidden>Download MP4</a>
                            <div id="jobMetrics" class="fine-print" hidden></div>
                        </section>
                    </aside>
                </div>
            </section>
            <section id="view-history" class="view"><div class="intro"><div><span class="eyebrow">Workspace</span><h1>My videos</h1><p>Review your own requests, resume processing, and download completed videos.</p></div><button type="button" class="secondary" id="refreshHistory">Refresh</button></div><div id="historyList" class="panel history-list"><p>No history loaded.</p></div></section>
            <section id="view-templates" class="view"><div class="intro"><div><span class="eyebrow">Prompt templates</span><h1>Make something memorable.</h1><p>Choose a starting point, then personalize the three scenes.</p></div></div><div class="template-grid"><button type="button" class="template" data-template="jewellery"><span class="template-icon gold">◇</span><strong>Luxury jewellery</strong><small>Elegant product macro</small></button><button type="button" class="template" data-template="product"><span class="template-icon green">□</span><strong>Product launch</strong><small>Clean studio look</small></button><button type="button" class="template" data-template="festival"><span class="template-icon ochre">✳</span><strong>Festival promotion</strong><small>Warm festive lighting</small></button></div></section>
            <section id="view-features" class="view"><div class="intro"><div><span class="eyebrow">Capabilities</span><h1>Studio features</h1><p>Supported settings are separated from the planned roadmap.</p></div></div><div class="panel"><h2>V22-A supported</h2><ul class="feature-list"><li>Text to Video and single Image to Video</li><li>3 editable scene prompts</li><li>15-second uploaded narration</li><li>720p MP4 vertical output</li><li>Private history, status and authenticated downloads</li></ul></div><div class="panel planned"><h2>Planned — not enabled</h2><div class="feature-grid">@foreach(['AI script generation','Multilingual AI voice-over','Music and subtitles','Brand logo and watermark','5 / 10 / 30 / 60-second videos','Square / landscape aspect ratios','1080p and 4K output','Video-to-video and multiple images','Bulk generation and scheduling','Credit wallet and refund ledger','Native app authentication'] as $feature)<div><strong>{{ $feature }}</strong><small>Requires integration and testing</small></div>@endforeach</div></div></section>
        </main>
    </div>
    <nav class="mobile-nav" aria-label="Studio navigation"><a href="#create" data-view="create" class="active">Create</a><a href="#history" data-view="history">Videos</a><a href="#templates" data-view="templates">Templates</a><a href="#features" data-view="features">Features</a></nav>
</div>
<script src="{{ asset('groya-studio.js') }}" defer></script>
</body>
</html>
