<?php

use App\Models\User;
use Illuminate\Http\Client\Request as ClientRequest;
use Illuminate\Support\Facades\Http;

beforeEach(function () {
    config([
        'groya_video.bridge_url' => 'http://127.0.0.1:8780',
        'groya_video.bridge_token' => str_repeat('t', 64),
        'groya_video.beta_user_ids' => [],
    ]);
});

test('returns 401 to unauthenticated API callers', function () {
    Http::preventStrayRequests();

    $this->getJson(route('groya.api.health'))->assertUnauthorized();
    Http::assertNothingSent();
});

test('returns 403 to a signed in user outside the beta allowlist', function () {
    $user = User::factory()->create();
    Http::preventStrayRequests();

    $this->actingAs($user)->getJson(route('groya.api.capabilities'))->assertForbidden();
    Http::assertNothingSent();
});

test('returns capabilities using authenticated user identity and not the caller header', function () {
    $user = User::factory()->create();
    config(['groya_video.beta_user_ids' => [(string) $user->id]]);
    Http::preventStrayRequests();
    Http::fake(['http://127.0.0.1:8780/capabilities' => Http::response(['engine' => 'v22-a', 'paid_enabled' => false])]);

    $this->actingAs($user)->withHeader('X-Groya-User', 'spoofed')->getJson(route('groya.api.capabilities'))
        ->assertOk()->assertJson(['engine' => 'v22-a', 'paid_enabled' => false]);

    Http::assertSent(fn (ClientRequest $request): bool => $request->hasHeader('X-Groya-User', (string) $user->id)
        && $request->hasHeader('Authorization', 'Bearer '.str_repeat('t', 64)));
});

test('returns 400 and does not dispatch if the idempotency key is missing', function () {
    $user = User::factory()->create();
    config(['groya_video.beta_user_ids' => [(string) $user->id]]);
    Http::preventStrayRequests();

    $this->actingAs($user)->postJson(route('groya.api.store'), ['kind' => 'text'])->assertBadRequest();
    Http::assertNothingSent();
});

test('forwards a stable request key once and returns accepted bridge response', function () {
    $user = User::factory()->create();
    config(['groya_video.beta_user_ids' => [(string) $user->id]]);
    Http::preventStrayRequests();
    Http::fake(['http://127.0.0.1:8780/jobs' => Http::response(['id' => str_repeat('a', 32), 'status' => 'PENDING'], 202)]);

    $this->actingAs($user)->withHeader('Idempotency-Key', 'test-unique-123456789')->postJson(route('groya.api.store'), ['kind' => 'text'])
        ->assertAccepted()->assertJson(['status' => 'PENDING']);

    Http::assertSentCount(1);
    Http::assertSent(fn (ClientRequest $request): bool => $request->hasHeader('Idempotency-Key', 'test-unique-123456789'));
});

test('returns 503 when bridge is not configured without forwarding a request', function () {
    $user = User::factory()->create();
    config(['groya_video.beta_user_ids' => [(string) $user->id], 'groya_video.bridge_token' => '']);
    Http::preventStrayRequests();

    $this->actingAs($user)->getJson(route('groya.api.health'))->assertStatus(503);
    Http::assertNothingSent();
});

test('returns not found for an unowned or absent video from the private bridge', function () {
    $user = User::factory()->create();
    config(['groya_video.beta_user_ids' => [(string) $user->id]]);
    $id = str_repeat('b', 32);
    Http::preventStrayRequests();
    Http::fake(['http://127.0.0.1:8780/jobs/'.$id.'/media' => Http::response(['detail' => 'Not found'], 404)]);

    $this->actingAs($user)->getJson(route('groya.api.media', ['id' => $id]))->assertNotFound();
    Http::assertSentCount(1);
});
