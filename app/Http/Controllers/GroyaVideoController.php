<?php

namespace App\Http\Controllers;

use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Request;
use Illuminate\Http\Response;
use Illuminate\Support\Facades\Gate;
use Illuminate\Support\Facades\Http;

class GroyaVideoController extends Controller
{
    private function bridge(Request $request, string $path, string $method = 'GET'): Response
    {
        Gate::authorize('use-groya-video-beta');
        $base = rtrim((string) config('groya_video.bridge_url'), '/');
        $token = (string) config('groya_video.bridge_token');
        abort_unless($base === 'http://127.0.0.1:8780' && strlen($token) >= 32 && ! str_starts_with($token, 'REPLACE_'), 503, 'Video service is not configured.');

        $owner = (string) $request->user()->getAuthIdentifier();
        abort_unless(preg_match('/^[A-Za-z0-9_.:-]{1,100}$/D', $owner), 403);

        $client = Http::withToken($token)
            ->acceptJson()
            ->withHeaders(['X-Groya-User' => $owner])
            ->withOptions(['allow_redirects' => false])
            ->connectTimeout(3)->timeout(25);

        if (($path === '/jobs' && $method === 'POST') || $path === '/jobs/by-request') {
            $key = (string) $request->header('Idempotency-Key', '');
            abort_unless(preg_match('/^[A-Za-z0-9_-]{16,100}$/D', $key), 400, 'An Idempotency-Key is required.');
            $client = $client->withHeaders(['Idempotency-Key' => $key]);
        }

        try {
            if ($method === 'POST') {
                abort_if(strlen($request->getContent()) > 3500000, 413);
                abort_unless($request->isJson(), 415);
                /** The private bridge validates the exact JSON body and media before any paid job. */
                $result = $client->withBody($request->getContent(), 'application/json')->post($base.$path);
            } else {
                $range = $request->header('Range');
                if ($range && preg_match('/^bytes=\d*-\d*$/D', $range)) {
                    $client = $client->withHeaders(['Range' => $range]);
                }
                $result = $client->get($base.$path);
            }
        } catch (ConnectionException) {
            $message = $method === 'POST' && $path === '/jobs'
                ? 'Submission not confirmed. Recover using the same request key and body.'
                : 'Video service temporarily unavailable.';

            return response(json_encode(['detail' => $message]), 503, ['Content-Type' => 'application/json', 'Cache-Control' => 'private, no-store']);
        }

        if ($result->status() >= 500 || $result->status() >= 300 && $result->status() < 400) {
            return response(json_encode(['detail' => 'Video service unavailable or paid generation disabled.']), 503, ['Content-Type' => 'application/json', 'Cache-Control' => 'private, no-store']);
        }

        $headers = [
            'Content-Type' => $result->header('Content-Type') ?: 'application/json',
            'Cache-Control' => 'private, no-store',
            'X-Content-Type-Options' => 'nosniff',
        ];
        foreach (['Content-Range', 'Accept-Ranges', 'Content-Disposition'] as $name) {
            if ($result->header($name)) {
                $headers[$name] = $result->header($name);
            }
        }

        return response($result->body(), $result->status(), $headers);
    }

    public function health(Request $request): Response
    {
        return $this->bridge($request, '/health');
    }

    public function capabilities(Request $request): Response
    {
        return $this->bridge($request, '/capabilities');
    }

    public function validateInput(Request $request): Response
    {
        return $this->bridge($request, '/validate', 'POST');
    }

    public function index(Request $request): Response
    {
        return $this->bridge($request, '/jobs');
    }

    public function store(Request $request): Response
    {
        return $this->bridge($request, '/jobs', 'POST');
    }

    public function byRequest(Request $request): Response
    {
        return $this->bridge($request, '/jobs/by-request');
    }

    public function show(Request $request, string $id): Response
    {
        return $this->bridge($request, '/jobs/'.$id);
    }

    public function media(Request $request, string $id): Response
    {
        return $this->bridge($request, '/jobs/'.$id.'/media');
    }

    public function download(Request $request, string $id): Response
    {
        return $this->bridge($request, '/jobs/'.$id.'/download');
    }
}
