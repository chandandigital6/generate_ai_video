<?php

use App\Http\Controllers\GroyaVideoController;
use Illuminate\Support\Facades\Route;

/** Existing Fortify web session and CSRF middleware; mobile auth is a separate integration. */
Route::middleware(['auth', 'verified', 'throttle:groya-read'])->prefix('api/groya')->name('groya.api.')->group(function (): void {
    Route::get('/health', [GroyaVideoController::class, 'health'])->name('health');
    Route::get('/capabilities', [GroyaVideoController::class, 'capabilities'])->name('capabilities');
    Route::post('/validate', [GroyaVideoController::class, 'validateInput'])->middleware('throttle:groya-validate')->name('validate');
    Route::post('/jobs', [GroyaVideoController::class, 'store'])->middleware('throttle:groya-generate')->name('store');
    Route::get('/jobs', [GroyaVideoController::class, 'index'])->name('index');
    Route::get('/jobs/by-request', [GroyaVideoController::class, 'byRequest'])->name('by-request');
    Route::get('/jobs/{id}', [GroyaVideoController::class, 'show'])->where('id', '[a-f0-9]{32}')->name('show');
    Route::get('/jobs/{id}/media', [GroyaVideoController::class, 'media'])->where('id', '[a-f0-9]{32}')->name('media');
    Route::get('/jobs/{id}/download', [GroyaVideoController::class, 'download'])->where('id', '[a-f0-9]{32}')->name('download');
});
