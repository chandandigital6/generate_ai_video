<!doctype html>
<html lang="{{ str_replace('_', '-', app()->getLocale()) }}">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Groya — AI Video Studio</title>
    <link rel="stylesheet" href="{{ asset('groya-studio.css') }}">
</head>
<body class="groya-landing">
    <header class="landing-header">
        <a class="brand landing-brand" href="{{ route('home') }}"><span class="brand-symbol">✦</span><span>groya<span class="brand-dot">.</span></span></a>
        <div class="landing-actions">
            @auth
                <a class="primary" href="{{ route('dashboard') }}">Open Studio →</a>
            @else
                <a class="secondary" href="{{ route('login') }}">Log in</a>
                @if (Route::has('register'))
                    <a class="primary" href="{{ route('register') }}">Create account</a>
                @endif
            @endauth
        </div>
    </header>
    <main class="landing-main">
        <div class="landing-copy"><span class="eyebrow">AI video studio</span><h1>Make your business move.</h1><p>Create a short video from your idea or product photo. Prepare each scene, upload narration, and preview the result from your Groya workspace.</p><div class="landing-actions">@auth<a class="primary" href="{{ route('dashboard') }}">Open Studio →</a>@else<a class="primary" href="{{ route('login') }}">Get started →</a>@endauth</div><small>Internal beta · access is enabled by the Groya team.</small></div>
        <div class="landing-visual"><div class="landing-preview"><span class="assistant-icon">✦</span><strong>From concept to campaign</strong><div class="landing-track"><div>01<br><small>Opening</small></div><div>02<br><small>Product</small></div><div>03<br><small>Closing</small></div></div><div class="landing-spec"><span>15 SEC</span><span>9:16</span><span>720P</span></div></div><div class="landing-shadow"></div></div>
    </main>
    <footer class="landing-footer">A Product of Real Victory Groups</footer>
</body>
</html>
